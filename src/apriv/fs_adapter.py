"""Read-only Windows workspace observation using no content shortcuts."""

from __future__ import annotations

import ctypes
import hashlib
import os
import re
import stat
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from .manifest import build_manifest
from .models import CaptureError, CaptureResult, CollectionIssue

_OUT_OF_SCOPE_METADATA = (
    "mode bits", "ownership", "group", "ACLs", "extended attributes",
    "hard-link identity", "birth time", "extended-length metadata",
    "file flags", "alternate data stream contents",
)
_REPARSE_POINT = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def _detail(exc: BaseException) -> str:
    winerror = getattr(exc, "winerror", None)
    suffix = f" (winerror={winerror})" if winerror is not None else ""
    return f"{type(exc).__name__}: {exc}{suffix}"


def _path_bytes(value: str) -> bytes:
    try:
        return value.encode("utf-8", errors="strict")
    except UnicodeEncodeError as exc:
        raise CaptureError(f"path is not representable as UTF-8: {value!r}") from exc


def _manifest_path(parts: tuple[str, ...], normalize: str) -> str:
    value = "/".join(parts)
    if normalize == "nfc":
        value = unicodedata.normalize("NFC", value)
    _path_bytes(value)
    if not value or value.startswith(("/", "./")) or value.endswith("/") or "//" in value:
        raise CaptureError(f"path cannot be represented safely: {value!r}")
    if any(segment in {"", ".", ".."} for segment in value.split("/")):
        raise CaptureError(f"path escapes the declared root: {value!r}")
    return value


def _glob_fragment(pattern: str) -> str:
    pieces: list[str] = []
    index = 0
    while index < len(pattern):
        character = pattern[index]
        if character == "*":
            if index + 1 < len(pattern) and pattern[index + 1] == "*":
                index += 2
                if index < len(pattern) and pattern[index] == "/":
                    pieces.append("(?:.*/)?")
                    index += 1
                else:
                    pieces.append(".*")
                continue
            pieces.append("[^/]*")
        elif character == "?":
            pieces.append("[^/]")
        elif character == "[":
            end = index + 1
            if end < len(pattern) and pattern[end] in "!^":
                end += 1
            if end < len(pattern) and pattern[end] == "]":
                end += 1
            while end < len(pattern) and pattern[end] != "]":
                end += 1
            if end >= len(pattern):
                raise CaptureError(f"invalid ignore character class: {pattern!r}")
            content = pattern[index + 1:end]
            if content.startswith("!"):
                content = "^" + content[1:]
            content = content.replace("\\", "\\\\").replace("[", "\\[")
            pieces.append("[" + content + "]")
            index = end
        else:
            pieces.append(re.escape(character))
        index += 1
    return "".join(pieces)


@dataclass(frozen=True)
class _IgnoreRule:
    expression: re.Pattern[str]
    direct_expression: re.Pattern[str]
    basename: bool
    subtree: bool


class _IgnoreMatcher:
    def __init__(self, patterns: list[str], case: str) -> None:
        flags = re.IGNORECASE if case == "insensitive-preserving" else 0
        self._rules: list[_IgnoreRule] = []
        for pattern in patterns:
            if not pattern:
                raise CaptureError("ignore patterns must not be empty")
            subtree = pattern.endswith("/")
            base = pattern[:-1] if subtree else pattern
            if not base:
                raise CaptureError("ignore pattern must name a path")
            basename = "/" not in base
            expression = _glob_fragment(base)
            self._rules.append(_IgnoreRule(
                expression=re.compile(expression + (r"(?:/.*)?" if subtree else "") + r"\Z", flags),
                direct_expression=re.compile(expression + r"\Z", flags),
                basename=basename,
                subtree=subtree,
            ))

    @staticmethod
    def _target(path: str, rule: _IgnoreRule) -> str:
        return path.rsplit("/", 1)[-1] if rule.basename else path

    def matches(self, path: str) -> bool:
        return any(rule.expression.fullmatch(self._target(path, rule)) for rule in self._rules)

    def prunes(self, path: str, is_directory: bool) -> bool:
        return is_directory and any(
            rule.subtree and rule.direct_expression.fullmatch(self._target(path, rule))
            for rule in self._rules
        )


class _UnstableFile(Exception):
    """The content of a verified object could not be shown to be one stable state."""


# The scan machinery lives further down, after the handle helpers it depends on.



def _check_collisions(entries: list[dict[str, Any]], case: str) -> None:
    seen: dict[str, str] = {}
    for entry in entries:
        path = entry["p"]
        key = path.casefold() if case == "insensitive-preserving" else path
        if key in seen:
            raise CaptureError(f"ambiguous path collision: {seen[key]!r} and {path!r}")
        seen[key] = path


_INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
_FILE_ATTRIBUTE_DIRECTORY = 0x10
_FILE_LIST_DIRECTORY = 0x00000001
_FILE_SHARE_READ = 0x00000001
_FILE_SHARE_WRITE = 0x00000002
_OPEN_EXISTING = 3
_FILE_FLAG_BACKUP_SEMANTICS = 0x02000000
_FILE_FLAG_OPEN_REPARSE_POINT = 0x00200000
_FILE_ID_INFO_CLASS = 18
_FILE_ATTRIBUTE_TAG_INFO_CLASS = 9
_VOLUME_NAME_DOS = 0
_FILE_NAME_NORMALIZED = 0
_FINAL_PATH_BUFFER = 32768
_DRIVE_REMOTE = 4

# Pinning uses FILE_LIST_DIRECTORY alone and a share mode that omits
# FILE_SHARE_DELETE: that combination is what refuses concurrent renames of the
# opened directory (see the P0-1 design record). FILE_READ_ATTRIBUTES-only
# handles do not refuse renames, so they are deliberately not used.
_PIN_ACCESS = _FILE_LIST_DIRECTORY
_PIN_SHARE = _FILE_SHARE_READ | _FILE_SHARE_WRITE

_FILE_ID_BYTES = 16
_ZERO_FILE_ID = bytes(_FILE_ID_BYTES)


class _FileIdInfo(ctypes.Structure):
    _fields_ = [
        ("volume_serial_number", ctypes.c_uint64),
        ("file_id", ctypes.c_ubyte * _FILE_ID_BYTES),
    ]


class _FileAttributeTagInfo(ctypes.Structure):
    _fields_ = [
        ("file_attributes", ctypes.c_uint32),
        ("reparse_tag", ctypes.c_uint32),
    ]


_kernel32: Any = None


def _kernel() -> Any:
    global _kernel32
    if _kernel32 is None:
        if os.name != "nt":
            raise CaptureError("workspace capture requires Windows file identity")
        library = ctypes.WinDLL("kernel32", use_last_error=True)
        library.CreateFileW.argtypes = [
            ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p,
            ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p,
        ]
        library.CreateFileW.restype = ctypes.c_void_p
        library.GetFinalPathNameByHandleW.argtypes = [
            ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32,
        ]
        library.GetFinalPathNameByHandleW.restype = ctypes.c_uint32
        library.GetFileInformationByHandleEx.argtypes = [
            ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32,
        ]
        library.GetFileInformationByHandleEx.restype = ctypes.c_int
        library.CloseHandle.argtypes = [ctypes.c_void_p]
        library.CloseHandle.restype = ctypes.c_int
        library.GetDriveTypeW.argtypes = [ctypes.c_wchar_p]
        library.GetDriveTypeW.restype = ctypes.c_uint32
        library.GetVolumeInformationByHandleW.argtypes = [
            ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint32,
            ctypes.POINTER(ctypes.c_uint32), ctypes.POINTER(ctypes.c_uint32),
            ctypes.POINTER(ctypes.c_uint32), ctypes.c_wchar_p, ctypes.c_uint32,
        ]
        library.GetVolumeInformationByHandleW.restype = ctypes.c_int
        library.DeviceIoControl.argtypes = [
            ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32,
            ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(ctypes.c_uint32), ctypes.c_void_p,
        ]
        library.DeviceIoControl.restype = ctypes.c_int
        library.ReadFile.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32,
            ctypes.POINTER(ctypes.c_uint32), ctypes.c_void_p,
        ]
        library.ReadFile.restype = ctypes.c_int
        library.WriteFile.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32,
            ctypes.POINTER(ctypes.c_uint32), ctypes.c_void_p,
        ]
        library.WriteFile.restype = ctypes.c_int
        library.FlushFileBuffers.argtypes = [ctypes.c_void_p]
        library.FlushFileBuffers.restype = ctypes.c_int
        _kernel32 = library
    return _kernel32


def _drive_type(drive: str) -> int:
    """Return the Win32 drive type for a root-relative drive such as ``D:``."""
    return _kernel().GetDriveTypeW(drive + "\\")


def _open_directory_handle(path: str, label: str, *, missing_ok: bool = False) -> int | None:
    handle = _kernel().CreateFileW(
        path,
        _PIN_ACCESS,
        _PIN_SHARE,
        None,
        _OPEN_EXISTING,
        _FILE_FLAG_BACKUP_SEMANTICS | _FILE_FLAG_OPEN_REPARSE_POINT,
        None,
    )
    # CreateFileW reports failure as INVALID_HANDLE_VALUE (or NULL under ctypes);
    # both must be rejected explicitly, never treated as a valid handle.
    if handle is None or handle == _INVALID_HANDLE_VALUE:
        error = ctypes.get_last_error()
        if missing_ok and error in {_ERROR_FILE_NOT_FOUND, _ERROR_PATH_NOT_FOUND}:
            return None
        raise CaptureError(
            f"{label} is unavailable or cannot be pinned: {path} "
            f"(winerror={error})"
        )
    return handle


def _close_handle(handle: int) -> None:
    _kernel().CloseHandle(ctypes.c_void_p(handle))


def _final_path(handle: int, label: str = "workspace root") -> str:
    buffer = ctypes.create_unicode_buffer(_FINAL_PATH_BUFFER)
    length = _kernel().GetFinalPathNameByHandleW(
        handle, buffer, _FINAL_PATH_BUFFER, _VOLUME_NAME_DOS | _FILE_NAME_NORMALIZED,
    )
    if length == 0 or length >= _FINAL_PATH_BUFFER:
        raise CaptureError(
            f"{label} has no usable final path (winerror={ctypes.get_last_error()})"
        )
    return buffer.value


def _attribute_tag(handle: int, path: str) -> tuple[int, int]:
    info = _FileAttributeTagInfo()
    if not _kernel().GetFileInformationByHandleEx(
        ctypes.c_void_p(handle), _FILE_ATTRIBUTE_TAG_INFO_CLASS, ctypes.byref(info), ctypes.sizeof(info),
    ):
        raise CaptureError(
            f"cannot read file attributes for {path} "
            f"(winerror={ctypes.get_last_error()})"
        )
    return info.file_attributes, info.reparse_tag


def _file_id(handle: int, path: str) -> tuple[int, bytes]:
    """Return (volume serial, 128-bit file id); the serial is only compared, never validated."""
    info = _FileIdInfo()
    if not _kernel().GetFileInformationByHandleEx(
        ctypes.c_void_p(handle), _FILE_ID_INFO_CLASS, ctypes.byref(info), ctypes.sizeof(info),
    ):
        raise CaptureError(
            f"{path} does not expose a 128-bit file identity (FileIdInfo failed); "
            "capture requires a file system that reports one, such as NTFS "
            f"(winerror={ctypes.get_last_error()})"
        )
    identity = (info.volume_serial_number, bytes(info.file_id))
    if identity[1] == _ZERO_FILE_ID:
        raise CaptureError(
            f"{path} reports an all-zero 128-bit file identity, which cannot be verified "
            "as a stable object identity"
        )
    return identity


def _open_component(
    component: str, label: str, *, missing_ok: bool = False,
) -> tuple[int, tuple[int, bytes]] | None:
    """Open one path component without following reparse points and pin it."""
    handle = _open_directory_handle(component, label, missing_ok=missing_ok)
    if handle is None:
        return None
    try:
        attributes, tag = _attribute_tag(handle, component)
        if attributes & _REPARSE_POINT:
            raise CaptureError(
                f"{label} must not be a reparse point: {component} (tag=0x{tag:08X})"
            )
        if not attributes & _FILE_ATTRIBUTE_DIRECTORY:
            raise CaptureError(f"{label} must be a real directory: {component}")
        identity = _file_id(handle, component)
    except BaseException:
        _close_handle(handle)
        raise
    return handle, identity


@dataclass(frozen=True)
class _RootPath:
    drive: str
    parts: tuple[str, ...]
    path: str


def _normalize_root_input(
    root: str | os.PathLike[str], *, label: str = "workspace root",
) -> _RootPath:
    """Validate a user-supplied root without resolving any alias for it.

    abspath is deliberately not used: it silently strips trailing dots/spaces and
    leans on the process cwd or per-drive cwd. Aliases that would make the
    normalised string differ from the object actually verified are rejected here;
    the remaining differences (case, 8.3 names, subst) are absorbed by scanning
    through the root handle's own final path.
    """
    try:
        raw = os.fspath(root)
    except TypeError as exc:
        raise CaptureError(f"{label} is not a path: {root!r}") from exc
    if isinstance(raw, bytes):
        raise CaptureError(f"{label} must be a text path: {raw!r}")
    value = raw.replace("/", "\\")
    if value.upper().startswith(("GLOBALROOT", "\\GLOBALROOT")):
        raise CaptureError(f"{label} must not use a GLOBALROOT path: {raw!r}")
    if value.startswith("\\\\"):
        raise CaptureError(
            f"{label} must not be a UNC, device, or verbatim path: {raw!r}"
        )
    if value.startswith("\\??\\"):
        raise CaptureError(f"{label} must not use a \\??\\ device path: {raw!r}")
    drive, tail = os.path.splitdrive(value)
    if (
        len(drive) != 2
        or drive[1] != ":"
        or not drive[0].isalpha()
        or not tail.startswith("\\")
    ):
        raise CaptureError(
            f"{label} must be an absolute drive-letter path (for example D:\\workspace): {raw!r}"
        )
    value = re.sub(r"\\{2,}", "\\\\", value)
    drive, tail = os.path.splitdrive(value)
    parts = tuple(part for part in tail.split("\\") if part)
    for part in parts:
        if part in {".", ".."}:
            raise CaptureError(
                f"{label} must not contain '.' or '..' components: {raw!r}"
            )
        if part.endswith(".") or part.endswith(" "):
            raise CaptureError(
                f"{label} must not contain components ending in '.' or a space: {raw!r}"
            )
        if ":" in part:
            raise CaptureError(
                f"{label} must not select an alternate data stream: {raw!r}"
            )
    return _RootPath(drive=drive, parts=parts, path=os.path.normpath(value))


@dataclass
class RootContext:
    """A pinned workspace root: verified identity plus the handles that hold it."""

    requested_path: str
    scan_path: str
    dos_path: str
    identity: tuple[int, bytes]
    _handles: list[int]
    _closed: bool = False

    def __enter__(self) -> "RootContext":
        _require_open_context(self)
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        _close_context(self)


def _close_context(context: RootContext) -> None:
    if context._closed:
        return
    context._closed = True
    handles, context._handles = context._handles, []
    for handle in reversed(handles):
        try:
            _close_handle(handle)
        except OSError:
            pass


def _require_open_context(context: RootContext) -> None:
    """Reject a context that was closed or that holds no usable pin."""
    if context._closed:
        raise CaptureError(
            "root context is already closed: reopen the workspace root before capturing again"
        )
    handles = context._handles
    if not handles:
        raise CaptureError(
            "root context holds no pinned handle: the workspace root is not pinned"
        )
    for handle in handles:
        if handle is None or handle == _INVALID_HANDLE_VALUE:
            raise CaptureError(
                "root context holds an invalid handle: the workspace root is not pinned"
            )


def open_root_context(root: str | os.PathLike[str]) -> RootContext:
    """Open the root and each ancestor, pin them, and verify their identities."""
    parsed = _normalize_root_input(root)
    if _drive_type(parsed.drive) == _DRIVE_REMOTE:
        raise CaptureError(
            f"workspace root is on a network drive, whose sharing semantics are not supported: {parsed.drive}"
        )
    handles: list[int] = []
    identity: tuple[int, bytes] | None = None
    try:
        for index in range(len(parsed.parts) + 1):
            if index == 0:
                component = parsed.drive + "\\"
            else:
                component = parsed.drive + "\\" + "\\".join(parsed.parts[:index])
            label = "workspace root" if index == len(parsed.parts) else "workspace path component"
            handle, identity = _open_component(component, label)
            handles.append(handle)
        # The gate is read from the pinned root handle, so the answer belongs to
        # the volume that actually hosts the verified root rather than to a
        # drive-letter guess.
        _require_ntfs(handles[-1], "workspace root")
        scan_path = _final_path(handles[-1])
        if not scan_path.startswith("\\\\?\\"):
            raise CaptureError(
                f"workspace root has an unexpected final path form: {scan_path}"
            )
        if scan_path.startswith("\\\\?\\UNC\\"):
            raise CaptureError(
                f"workspace root resolves to a network path, which is not supported: {scan_path}"
            )
        return RootContext(
            requested_path=str(parsed.path),
            scan_path=scan_path,
            dos_path=scan_path[len("\\\\?\\"):],
            identity=identity,
            _handles=handles,
        )
    except BaseException:
        for handle in reversed(handles):
            _close_handle(handle)
        raise


def _assert_root_identity(context: RootContext) -> None:
    """Assert that the scanned name still resolves to the pinned object, and is still it."""
    try:
        handle = _open_directory_handle(context.scan_path, "workspace root")
        try:
            # Both readings come from the same handle, opened with
            # FILE_FLAG_OPEN_REPARSE_POINT, so the attributes describe the pinned
            # object itself and not whatever a reparse point would resolve to.
            attributes, tag = _attribute_tag(handle, context.scan_path)
            identity = _file_id(handle, context.scan_path)
        finally:
            _close_handle(handle)
    except CaptureError as exc:
        raise CaptureError(
            f"root identity mismatch: workspace root could not be re-opened after capture: {exc}"
        ) from exc
    if attributes & _REPARSE_POINT:
        raise CaptureError(
            "workspace root became a reparse point during capture "
            f"(tag=0x{tag:08X}); the scanned name may resolve outside the workspace"
        )
    if identity != context.identity:
        raise CaptureError(
            "root identity mismatch: workspace root was replaced during capture"
        )


# --- P0-2 slice 1: handle-bound enumeration, identity, reparse classification --

_FILE_ID_EXTD_DIRECTORY_INFO_CLASS = 0x13
_FILE_ID_EXTD_DIRECTORY_RESTART_INFO_CLASS = 0x14
_FILE_BASIC_INFO_CLASS = 0
_FILE_STANDARD_INFO_CLASS = 1
_ENUM_BUFFER_SIZE = 64 * 1024
_REPARSE_BUFFER_SIZE = 16 * 1024
_ERROR_NO_MORE_FILES = 18
_ERROR_ACCESS_DENIED = 5
_ERROR_SHARING_VIOLATION = 32
_ERROR_FILE_NOT_FOUND = 2
_ERROR_PATH_NOT_FOUND = 3
_ERROR_HANDLE_EOF = 38
_READ_CHUNK = 1024 * 1024
_IO_REPARSE_TAG_MOUNT_POINT = 0xA0000003
_IO_REPARSE_TAG_SYMLINK = 0xA000000C
_FSCTL_GET_REPARSE_POINT = 0x000900A8

# Bit 0 is FILE_LIST_DIRECTORY for a directory and FILE_READ_DATA for a file.
# The names are kept apart so every call site states which object it addresses.
_DIRECTORY_LIST_ACCESS = 0x00000001
_FILE_READ_ACCESS = 0x00000001
_ATTRIBUTE_ACCESS = 0x00000080

# Every opened child shares read and write but never delete, so a verified
# object cannot be renamed or deleted while its identity is checked and its
# content is read.
_CHILD_SHARE = _FILE_SHARE_READ | _FILE_SHARE_WRITE


class _FileIdExtdDirInfo(ctypes.Structure):
    """FILE_ID_EXTD_DIR_INFO, including EaSize.

    The parser takes its offsets from these fields; tests pin the numeric
    values against bytes the API actually returns. Parsing stops at FileName,
    so the header size is that field's offset and not ``ctypes.sizeof``, which
    includes tail padding.
    """

    _fields_ = [
        ("NextEntryOffset", ctypes.c_uint32),
        ("FileIndex", ctypes.c_uint32),
        ("CreationTime", ctypes.c_int64),
        ("LastAccessTime", ctypes.c_int64),
        ("LastWriteTime", ctypes.c_int64),
        ("ChangeTime", ctypes.c_int64),
        ("EndOfFile", ctypes.c_int64),
        ("AllocationSize", ctypes.c_int64),
        ("FileAttributes", ctypes.c_uint32),
        ("FileNameLength", ctypes.c_uint32),
        ("EaSize", ctypes.c_uint32),
        ("ReparsePointTag", ctypes.c_uint32),
        ("FileId", ctypes.c_ubyte * _FILE_ID_BYTES),
        ("FileName", ctypes.c_ubyte * 1),
    ]


class _FileBasicInfo(ctypes.Structure):
    _fields_ = [
        ("CreationTime", ctypes.c_int64),
        ("LastAccessTime", ctypes.c_int64),
        ("LastWriteTime", ctypes.c_int64),
        ("ChangeTime", ctypes.c_int64),
        ("FileAttributes", ctypes.c_uint32),
    ]


class _FileStandardInfo(ctypes.Structure):
    """FILE_STANDARD_INFO: the end of file is read from the handle that is read.

    EndOfFile is the only size this slice trusts: it is reported by the same
    opened object whose 128-bit identity was compared with the enumeration.
    """

    _fields_ = [
        ("AllocationSize", ctypes.c_int64),
        ("EndOfFile", ctypes.c_int64),
        ("NumberOfLinks", ctypes.c_uint32),
        ("DeletePending", ctypes.c_ubyte),
        ("Directory", ctypes.c_ubyte),
    ]


_ENUM_NAME_OFFSET = _FileIdExtdDirInfo.FileName.offset
_ENUM_FILE_ID_OFFSET = _FileIdExtdDirInfo.FileId.offset
_ENUM_REPARSE_TAG_OFFSET = _FileIdExtdDirInfo.ReparsePointTag.offset
_ENUM_FILE_ATTRIBUTES_OFFSET = _FileIdExtdDirInfo.FileAttributes.offset
_ENUM_NAME_LENGTH_OFFSET = _FileIdExtdDirInfo.FileNameLength.offset


@dataclass(frozen=True)
class _Enumerated:
    """One entry as a directory handle reported it, before the object is opened."""

    name: str
    file_attributes: int
    reparse_tag: int
    file_id: bytes
    size: int


@dataclass(frozen=True)
class _DirectoryState:
    """Handle-derived state used to re-check a directory around enumeration."""

    attributes: int
    reparse_tag: int
    change_time: int
    last_write_time: int
    identity: tuple[int, bytes]

    def stable_signature(self) -> tuple[int, int, int]:
        return (self.attributes, self.change_time, self.last_write_time)


class _Unreadable(Exception):
    """An object that exists but this capture cannot read: a gap, not a contradiction."""

    def __init__(self, observation: str, detail: str) -> None:
        super().__init__(detail)
        self.observation = observation
        self.detail = detail


def _observation_for_winerror(error: int) -> str:
    if error in {_ERROR_ACCESS_DENIED, _ERROR_SHARING_VIOLATION}:
        return "denied"
    if error in {_ERROR_FILE_NOT_FOUND, _ERROR_PATH_NOT_FOUND}:
        return "vanished"
    return "io_error"


def _volume_filesystem(handle: int, label: str) -> str:
    """Return the file system name of the volume behind an already-open handle.

    Only the name is used. This API reports a 32-bit volume serial while
    FILE_ID_INFO reports a 64-bit one, and the relationship between the two
    has not been established, so the serials are never compared.
    """
    volume_name = ctypes.create_unicode_buffer(64)
    serial = ctypes.c_uint32(0)
    maximum_component = ctypes.c_uint32(0)
    flags = ctypes.c_uint32(0)
    filesystem = ctypes.create_unicode_buffer(64)
    ok = _kernel().GetVolumeInformationByHandleW(
        ctypes.c_void_p(handle), volume_name, len(volume_name),
        ctypes.byref(serial), ctypes.byref(maximum_component), ctypes.byref(flags),
        filesystem, len(filesystem),
    )
    if not ok:
        raise CaptureError(
            f"cannot read the volume of {label} (winerror={ctypes.get_last_error()})"
        )
    return filesystem.value


def _require_ntfs(handle: int, label: str) -> None:
    filesystem = _volume_filesystem(handle, label)
    if filesystem.upper() != "NTFS":
        raise CaptureError(
            f"{label} is on a {filesystem or 'unidentified'} volume; "
            "only NTFS volumes are supported"
        )


def _parse_enumeration_page(raw: bytes, label: str) -> tuple[list[_Enumerated], int]:
    """Parse one FILE_ID_EXTD_DIR_INFO page; return records and the entries seen."""
    records: list[_Enumerated] = []
    parsed = 0
    offset = 0
    while True:
        if offset + _ENUM_NAME_OFFSET > len(raw):
            raise CaptureError(
                f"directory enumeration buffer for {label} is malformed: "
                "an entry header does not fit in the buffer"
            )
        next_entry = int.from_bytes(raw[offset:offset + 4], "little")
        name_length = int.from_bytes(
            raw[offset + _ENUM_NAME_LENGTH_OFFSET:offset + _ENUM_NAME_LENGTH_OFFSET + 4], "little"
        )
        if name_length == 0 or name_length % 2 or offset + _ENUM_NAME_OFFSET + name_length > len(raw):
            raise CaptureError(
                f"directory enumeration buffer for {label} is malformed: "
                "the filename does not fit in the buffer"
            )
        name_start = offset + _ENUM_NAME_OFFSET
        name = raw[name_start:name_start + name_length].decode("utf-16-le", "surrogatepass")
        parsed += 1
        if name not in {".", ".."}:
            size_start = offset + _FileIdExtdDirInfo.EndOfFile.offset
            records.append(_Enumerated(
                name=name,
                file_attributes=int.from_bytes(
                    raw[offset + _ENUM_FILE_ATTRIBUTES_OFFSET:offset + _ENUM_FILE_ATTRIBUTES_OFFSET + 4], "little"
                ),
                reparse_tag=int.from_bytes(
                    raw[offset + _ENUM_REPARSE_TAG_OFFSET:offset + _ENUM_REPARSE_TAG_OFFSET + 4], "little"
                ),
                file_id=bytes(raw[offset + _ENUM_FILE_ID_OFFSET:offset + _ENUM_FILE_ID_OFFSET + _FILE_ID_BYTES]),
                size=int.from_bytes(raw[size_start:size_start + 8], "little"),
            ))
        if next_entry == 0:
            break
        if next_entry < _ENUM_NAME_OFFSET or offset + next_entry >= len(raw):
            raise CaptureError(
                f"directory enumeration buffer for {label} is malformed: "
                "NextEntryOffset does not lead to another entry"
            )
        offset += next_entry
    return records, parsed


def _enumerate_directory(handle: int, label: str) -> list[_Enumerated]:
    """Enumerate a pinned directory handle; never re-resolves the path."""
    records: list[_Enumerated] = []
    restart = True
    while True:
        info_class = (
            _FILE_ID_EXTD_DIRECTORY_RESTART_INFO_CLASS if restart
            else _FILE_ID_EXTD_DIRECTORY_INFO_CLASS
        )
        restart = False
        buffer = ctypes.create_string_buffer(_ENUM_BUFFER_SIZE)
        ok = _kernel().GetFileInformationByHandleEx(
            ctypes.c_void_p(handle), info_class, buffer, _ENUM_BUFFER_SIZE,
        )
        if not ok:
            error = ctypes.get_last_error()
            if error == _ERROR_NO_MORE_FILES:
                return records
            raise _Unreadable(
                _observation_for_winerror(error),
                f"cannot enumerate {label} (winerror={error})",
            )
        page, parsed = _parse_enumeration_page(buffer.raw, label)
        if not parsed:
            raise CaptureError(
                f"directory enumeration for {label} returned a page with no entries"
            )
        records.extend(page)


def _handle_state(handle: int, path: str) -> _DirectoryState:
    """Read attributes, tag, timestamps and identity from one verified handle."""
    attributes, tag = _attribute_tag(handle, path)
    basic = _FileBasicInfo()
    if not _kernel().GetFileInformationByHandleEx(
        ctypes.c_void_p(handle), _FILE_BASIC_INFO_CLASS,
        ctypes.byref(basic), ctypes.sizeof(basic),
    ):
        raise CaptureError(
            f"cannot read basic information for {path} (winerror={ctypes.get_last_error()})"
        )
    identity = _file_id(handle, path)
    return _DirectoryState(attributes, tag, basic.ChangeTime, basic.LastWriteTime, identity)


# --- P0-2 slice 2: content read bound to the verified file handle -------------


def _read_bytes(handle: int, buffer: ctypes.Array, wanted: int, label: str) -> int:
    """Read at most ``wanted`` bytes through an opened handle; return bytes read.

    A read that begins at or past the end of the file is not a failure: the
    documented form is ``ERROR_HANDLE_EOF`` and the observed form on this build
    is a successful call reporting zero bytes, so both are reported as zero.
    A short read is not a failure either; the caller keeps reading and compares
    the total with the size it expects.
    """
    received = ctypes.c_uint32(0)
    ok = _kernel().ReadFile(
        ctypes.c_void_p(handle), buffer, wanted, ctypes.byref(received), None,
    )
    if not ok:
        error = ctypes.get_last_error()
        if error == _ERROR_HANDLE_EOF:
            return 0
        if error in {_ERROR_FILE_NOT_FOUND, _ERROR_PATH_NOT_FOUND}:
            # The handle was opened from an enumerated entry and its share mode
            # refuses deletes, so the object cannot legitimately be gone: the
            # state of this entry cannot be explained, which is a contradiction
            # rather than a coverage gap.
            raise CaptureError(
                f"the object being read disappeared while its handle was held: "
                f"{label} (winerror={error})"
            )
        raise _Unreadable(
            _observation_for_winerror(error),
            f"cannot read the content of {label} (winerror={error})",
        )
    return received.value


def _file_state(handle: int, path: str) -> tuple[_DirectoryState, int]:
    """Read identity, attributes, tag, timestamps and EndOfFile from one handle."""
    state = _handle_state(handle, path)
    standard = _FileStandardInfo()
    if not _kernel().GetFileInformationByHandleEx(
        ctypes.c_void_p(handle), _FILE_STANDARD_INFO_CLASS,
        ctypes.byref(standard), ctypes.sizeof(standard),
    ):
        raise CaptureError(
            f"cannot read the size of {path} from its handle "
            f"(winerror={ctypes.get_last_error()})"
        )
    if standard.Directory:
        raise CaptureError(f"{path} is a directory, so it has no file content to read")
    return state, int(standard.EndOfFile)


def _hash_open_handle(
    handle: int,
    label: str,
    identity: tuple[int, bytes],
    enumerated_size: int,
) -> tuple[int, str]:
    """Hash the content read from a handle whose identity was already verified.

    Three sizes must agree before a hash is produced: the size the directory
    enumeration reported, the size the handle reports before the read, and the
    size the handle reports after the read. The first comparison shows whether
    the object changed between enumeration and open; the third shows whether it
    changed during the read. Disagreement is a coverage gap with no hash, not a
    hash of whichever bytes happened to be returned.

    Holding this handle keeps the object from being renamed or deleted, because
    the share mode omits FILE_SHARE_DELETE. It does not keep another handle from
    writing: see the limitation disclosed by the caller.
    """
    before, before_size = _file_state(handle, label)
    if before.identity != identity:
        raise CaptureError(
            f"object identity mismatch for {label}: the handle no longer reports "
            "the identity that was verified before its content was read"
        )
    if before.reparse_tag or before.attributes & _REPARSE_POINT:
        raise CaptureError(
            f"a reparse point was set on {label} before its content was read "
            f"(tag=0x{before.reparse_tag:08X})"
        )
    if before_size < 0:
        raise CaptureError(f"{label} reports an impossible size: {before_size}")
    if before_size != enumerated_size:
        raise _UnstableFile(
            f"file changed between enumeration and read: the directory reported "
            f"{enumerated_size} bytes, the handle reports {before_size} bytes"
        )
    digest = hashlib.sha256()
    buffer = ctypes.create_string_buffer(_READ_CHUNK)
    total = 0
    while total < before_size:
        wanted = min(_READ_CHUNK, before_size - total)
        received = _read_bytes(handle, buffer, wanted, label)
        if received == 0:
            break
        digest.update(buffer.raw[:received])
        total += received
    if total != before_size:
        raise _UnstableFile(
            f"file ended after {total} of {before_size} bytes while it was being read"
        )
    after, after_size = _file_state(handle, label)
    if after.reparse_tag or after.attributes & _REPARSE_POINT:
        raise CaptureError(
            f"a reparse point was set on {label} while its content was being read "
            f"(tag=0x{after.reparse_tag:08X})"
        )
    if after.identity != before.identity:
        raise CaptureError(
            f"object identity changed while the content of {label} was being read"
        )
    if after_size != before_size:
        raise _UnstableFile(
            f"file size changed from {before_size} to {after_size} bytes while it "
            "was being read"
        )
    if after.stable_signature() != before.stable_signature():
        raise _UnstableFile(
            f"file attributes or timestamps changed while the content of {label} "
            "was being read"
        )
    return before_size, "sha256:" + digest.hexdigest()


def _child_path(directory_path: str, name: str) -> str:
    """Join one component onto an already-verbatim directory path."""
    if not directory_path.startswith("\\\\?\\"):
        raise CaptureError(
            f"directory path is not a verbatim path: {directory_path}"
        )
    if any(character in name for character in ("\\", "/", ":")):
        raise CaptureError(
            f"directory entry name cannot be a single path component: {name!r}"
        )
    return directory_path + "\\" + name


def _open_child(path: str, label: str, access: int) -> int:
    handle = _kernel().CreateFileW(
        path, access, _CHILD_SHARE, None, _OPEN_EXISTING,
        _FILE_FLAG_BACKUP_SEMANTICS | _FILE_FLAG_OPEN_REPARSE_POINT, None,
    )
    if handle is None or handle == _INVALID_HANDLE_VALUE:
        error = ctypes.get_last_error()
        if error in {_ERROR_FILE_NOT_FOUND, _ERROR_PATH_NOT_FOUND}:
            # An entry the directory just reported is gone: the enumeration and
            # the tree no longer agree, so nothing about this entry is provable.
            raise CaptureError(
                f"enumerated object disappeared before it could be opened: {label} "
                f"(winerror={error})"
            )
        raise _Unreadable(
            _observation_for_winerror(error),
            f"cannot open {label} (winerror={error})",
        )
    return handle


def _verify_child(
    handle: int,
    path: str,
    record: _Enumerated,
    directory_serial: int,
) -> tuple[int, int, tuple[int, bytes]]:
    """Bind the enumerated entry to the object that was actually opened."""
    attributes, tag = _attribute_tag(handle, path)
    identity = _file_id(handle, path)
    if identity[1] != record.file_id:
        raise CaptureError(
            f"object identity mismatch for {path}: the enumerated FileId "
            f"{record.file_id.hex()} does not match the opened object {identity[1].hex()}"
        )
    if identity[0] != directory_serial:
        raise CaptureError(
            f"volume identity mismatch for {path}: the object is not on the volume "
            "of its parent directory"
        )
    if (attributes & _REPARSE_POINT) != (record.file_attributes & _REPARSE_POINT):
        raise CaptureError(
            f"reparse attribute changed for {path} between enumeration and open"
        )
    if (attributes & _FILE_ATTRIBUTE_DIRECTORY) != (record.file_attributes & _FILE_ATTRIBUTE_DIRECTORY):
        raise CaptureError(f"object type changed for {path} between enumeration and open")
    if record.reparse_tag and not record.file_attributes & _REPARSE_POINT:
        raise CaptureError(f"enumerated reparse tag without a reparse attribute: {path}")
    if attributes & _REPARSE_POINT:
        if tag == 0:
            raise CaptureError(f"reparse point without a tag: {path}")
        if tag != record.reparse_tag:
            raise CaptureError(
                f"reparse tag changed for {path} between enumeration and open "
                f"(0x{record.reparse_tag:08X} -> 0x{tag:08X})"
            )
    elif tag != 0:
        raise CaptureError(f"reparse tag without a reparse attribute: {path} (tag=0x{tag:08X})")
    return attributes, tag, identity


def _reparse_data(handle: int, path: str) -> bytes:
    buffer = ctypes.create_string_buffer(_REPARSE_BUFFER_SIZE)
    returned = ctypes.c_uint32(0)
    ok = _kernel().DeviceIoControl(
        ctypes.c_void_p(handle), _FSCTL_GET_REPARSE_POINT, None, 0,
        buffer, _REPARSE_BUFFER_SIZE, ctypes.byref(returned), None,
    )
    if not ok:
        raise CaptureError(
            f"cannot read reparse data for {path} (winerror={ctypes.get_last_error()})"
        )
    if returned.value < 8 or returned.value > _REPARSE_BUFFER_SIZE:
        raise CaptureError(f"reparse data for {path} has an impossible length: {returned.value}")
    return bytes(buffer.raw[:returned.value])


def _decode_symlink_target(data: bytes, path: str) -> str:
    """Decode a symbolic link the way ``os.readlink`` does on Windows.

    The target is the substitute name with the NT prefix ``\\??\\`` rewritten to
    ``\\\\?\\``. Nothing else is resolved or normalised, so ``lt`` keeps exactly
    the semantics it had while capture read links through ``os.readlink``.
    """
    if len(data) < 20:
        raise CaptureError(f"symbolic link reparse data for {path} is truncated")
    if int.from_bytes(data[0:4], "little") != _IO_REPARSE_TAG_SYMLINK:
        raise CaptureError(f"{path} does not carry symbolic link reparse data")
    buffer_start = 20
    offset = int.from_bytes(data[8:10], "little")
    length = int.from_bytes(data[10:12], "little")
    start = buffer_start + offset
    end = start + length
    if length % 2 or start < buffer_start or end > len(data):
        raise CaptureError(f"symbolic link reparse data for {path} is malformed")
    value = data[start:end].decode("utf-16-le", "surrogatepass")
    if value.startswith("\\??\\") and len(value) > 4:
        value = "\\\\?\\" + value[4:]
    try:
        value.encode("utf-8", errors="strict")
    except UnicodeEncodeError as exc:
        raise CaptureError(
            f"symbolic link target for {path} is not representable as UTF-8"
        ) from exc
    return value


def _link_target(handle: int, path: str) -> str:
    return _decode_symlink_target(_reparse_data(handle, path), path)


def _capture_reparse_point(
    child_path: str,
    relative: str,
    record: _Enumerated,
    directory_serial: int,
) -> tuple[dict[str, Any], CollectionIssue | None]:
    """Classify a reparse point from its verified handle; never follow it."""
    try:
        handle = _open_child(child_path, relative, _ATTRIBUTE_ACCESS)
    except _Unreadable as exc:
        # The target of a reparse point that cannot be opened cannot be read,
        # so it cannot be recorded as a link: it is recorded as other with the
        # observation, which is still a coverage gap.
        return (
            {"p": relative, "t": "o", "obs": exc.observation},
            CollectionIssue(relative, exc.observation, exc.detail),
        )
    try:
        _, tag, _ = _verify_child(handle, child_path, record, directory_serial)
        if tag == _IO_REPARSE_TAG_SYMLINK:
            state_before = _handle_state(handle, child_path)
            target = _link_target(handle, child_path)
            repeated = _link_target(handle, child_path)
            state_after = _handle_state(handle, child_path)
            if target != repeated or state_after != state_before:
                raise CaptureError(f"symbolic link changed during capture: {relative}")
            return {"p": relative, "t": "l", "lt": target}, None
        return (
            {"p": relative, "t": "o"},
            CollectionIssue(
                relative, "unsupported",
                f"reparse point (tag=0x{tag:08X}) is recorded but not followed",
            ),
        )
    finally:
        _close_handle(handle)


def _verify_directory_name(
    child_path: str,
    relative: str,
    identity: tuple[int, bytes],
) -> None:
    """Require the name to still resolve to the object that was enumerated."""
    try:
        check_handle = _open_child(child_path, relative, _ATTRIBUTE_ACCESS)
    except _Unreadable as exc:
        raise CaptureError(
            f"directory {relative} could not be re-verified after enumeration: {exc.detail}"
        ) from exc
    try:
        check_attributes, check_tag = _attribute_tag(check_handle, child_path)
        check_identity = _file_id(check_handle, child_path)
    finally:
        _close_handle(check_handle)
    if check_attributes & _REPARSE_POINT:
        raise CaptureError(
            f"a reparse point was set on directory {relative} during capture "
            f"(tag=0x{check_tag:08X})"
        )
    if check_identity != identity:
        raise CaptureError(
            f"directory identity mismatch: {relative} no longer resolves to the "
            "object that was enumerated"
        )


def _descend(
    child_path: str,
    relative: str,
    parts: tuple[str, ...],
    record: _Enumerated,
    scope: dict[str, Any],
    matcher: _IgnoreMatcher,
    directory_serial: int,
) -> tuple[list[dict[str, Any]], list[CollectionIssue], int, bool]:
    """Open a child directory by path, verify it, and enumerate it via its handle."""
    list_handle = _open_child(
        child_path, relative, _DIRECTORY_LIST_ACCESS | _ATTRIBUTE_ACCESS,
    )
    try:
        _, _, identity = _verify_child(list_handle, child_path, record, directory_serial)
        result = _scan_directory(list_handle, child_path, parts, scope, matcher)
    finally:
        _close_handle(list_handle)
    _verify_directory_name(child_path, relative, identity)
    return result


def _count_ignored_subtree(
    child_path: str,
    relative: str,
    record: _Enumerated,
    directory_serial: int,
) -> int:
    """Count every descendant of a pruned ignored directory from pinned handles.

    The subtree is excluded by declaration, so its content is never opened or
    read: only directory handles are opened, and files, links, junctions and
    other reparse points are counted from the entries their parent reported.
    The same rules as the manifest scan apply to what is opened: the object is
    verified against the parent's enumeration record, and any directory whose
    entries cannot be enumerated fails the capture, because a count that is
    silently short cannot be told apart from a complete one.
    """
    try:
        handle = _open_child(
            child_path, relative, _DIRECTORY_LIST_ACCESS | _ATTRIBUTE_ACCESS,
        )
    except _Unreadable as exc:
        raise CaptureError(
            f"cannot count ignored paths under {relative}: {exc.detail}"
        ) from exc
    try:
        attributes, tag, identity = _verify_child(
            handle, child_path, record, directory_serial,
        )
        if tag or attributes & _REPARSE_POINT:
            raise CaptureError(
                f"a reparse point was set on ignored directory {relative} before it was counted "
                f"(tag=0x{tag:08X})"
            )
        try:
            records = _enumerate_directory(handle, child_path)
        except _Unreadable as exc:
            raise CaptureError(
                f"cannot count ignored paths under {relative}: {exc.detail}"
            ) from exc
        total = len(records)
        for child in records:
            if child.file_attributes & _REPARSE_POINT:
                # Links, junctions and volume mount points are counted, never followed.
                continue
            if not child.file_attributes & _FILE_ATTRIBUTE_DIRECTORY:
                continue
            total += _count_ignored_subtree(
                _child_path(child_path, child.name),
                f"{relative}/{child.name}",
                child,
                identity[0],
            )
    finally:
        _close_handle(handle)
    return total


def _scan_directory(
    handle: int,
    path: str,
    parts: tuple[str, ...],
    scope: dict[str, Any],
    matcher: _IgnoreMatcher,
) -> tuple[list[dict[str, Any]], list[CollectionIssue], int, bool]:
    """Enumerate one pinned directory and record every entry it reports."""
    before = _handle_state(handle, path)
    if before.reparse_tag or before.attributes & _REPARSE_POINT:
        raise CaptureError(f"a reparse point was set on {path} before it was enumerated")
    records = _enumerate_directory(handle, path)
    entries: list[dict[str, Any]] = []
    issues: list[CollectionIssue] = []
    ignored_count = 0
    previous_name: bytes | None = None
    for record in sorted(records, key=lambda item: _path_bytes(item.name)):
        name_bytes = _path_bytes(record.name)
        if name_bytes == previous_name:
            raise CaptureError(f"directory enumeration for {path} reported a duplicate entry: {record.name!r}")
        previous_name = name_bytes
        relative = _manifest_path(parts + (record.name,), scope["normalize"])
        child_path = _child_path(path, record.name)
        reparse = bool(record.file_attributes & _REPARSE_POINT)
        is_directory = bool(record.file_attributes & _FILE_ATTRIBUTE_DIRECTORY) and not reparse
        ignored = matcher.matches(relative)
        if ignored:
            ignored_count += 1
            if reparse or not is_directory:
                continue
            if matcher.prunes(relative, is_directory):
                # The pruned directory itself is counted by the line above; its
                # descendants are counted from its own verified handle.
                ignored_count += _count_ignored_subtree(
                    child_path, relative, record, before.identity[0],
                )
                continue
        if reparse:
            entry, issue = _capture_reparse_point(
                child_path, relative, record, before.identity[0],
            )
            entries.append(entry)
            if issue is not None:
                issues.append(issue)
            continue
        if is_directory:
            try:
                child_entries, child_issues, child_ignored, unstable = _descend(
                    child_path, relative, parts + (record.name,), record, scope, matcher,
                    before.identity[0],
                )
            except _Unreadable as exc:
                if ignored:
                    # An ignored directory has no manifest entry, so its
                    # observation cannot be carried as ``obs``. If its children
                    # cannot be enumerated, any non-ignored descendants it holds
                    # would silently disappear from the manifest while the only
                    # remaining record would be the ignored-path count. That is
                    # an unexpressible coverage gap, so the capture fails closed.
                    # Ignored files, ignored reparse points and pruned ignored
                    # subtrees never reach this branch: they are not descended
                    # into, so their failures are handled by their own paths.
                    raise CaptureError(
                        f"cannot enumerate ignored directory {relative}, so any non-ignored "
                        f"descendants it contains would be missing from the manifest: {exc.detail}"
                    ) from exc
                entries.append({"p": relative, "t": "d", "obs": exc.observation})
                issues.append(CollectionIssue(relative, exc.observation, exc.detail))
                continue
            if ignored:
                entries.extend(child_entries)
                issues.extend(child_issues)
                ignored_count += child_ignored
                if unstable:
                    issues.append(CollectionIssue(
                        relative, "unstable",
                        "directory changed while it was being enumerated",
                    ))
                continue
            entries.extend(child_entries)
            issues.extend(child_issues)
            ignored_count += child_ignored
            entry: dict[str, Any] = {"p": relative, "t": "d"}
            if unstable:
                entry["obs"] = "io_error"
                issues.append(CollectionIssue(
                    relative, "unstable", "directory changed while it was being enumerated",
                ))
            entries.append(entry)
            continue
        entry = {"p": relative, "t": "f", "s": record.size}
        try:
            # FILE_READ_DATA is what lets the content be read from this object
            # instead of from the name that pointed at it during enumeration.
            child_handle = _open_child(
                child_path, relative, _FILE_READ_ACCESS | _ATTRIBUTE_ACCESS,
            )
        except _Unreadable as exc:
            entry["obs"] = exc.observation
            issues.append(CollectionIssue(relative, exc.observation, exc.detail))
            entries.append(entry)
            continue
        try:
            identity = _verify_child(
                child_handle, child_path, record, before.identity[0],
            )[2]
            try:
                size, digest = _hash_open_handle(
                    child_handle, child_path, identity, record.size,
                )
            except _UnstableFile as exc:
                entry["obs"] = "io_error"
                issues.append(CollectionIssue(relative, "unstable", str(exc)))
            except _Unreadable as exc:
                entry["obs"] = exc.observation
                issues.append(CollectionIssue(relative, exc.observation, exc.detail))
            else:
                entry["s"] = size
                entry["h"] = digest
        finally:
            _close_handle(child_handle)
        entries.append(entry)
    after = _handle_state(handle, path)
    if after.reparse_tag or after.attributes & _REPARSE_POINT:
        raise CaptureError(
            f"a reparse point was set on {path} while it was being enumerated "
            f"(tag=0x{after.reparse_tag:08X})"
        )
    if after.identity != before.identity:
        raise CaptureError(f"directory identity changed while it was being enumerated: {path}")
    unstable = after.stable_signature() != before.stable_signature()
    return entries, issues, ignored_count, unstable


def capture_workspace(
    root: str | os.PathLike[str] | RootContext,
    scope: dict[str, Any],
    capture: dict[str, Any],
    provenance: dict[str, Any],
) -> CaptureResult:
    """Capture one Windows workspace without writing to its scanned root."""
    if isinstance(root, RootContext):
        return _capture_context(root, scope, capture, provenance)
    with open_root_context(root) as context:
        return _capture_context(context, scope, capture, provenance)


def _capture_context(
    context: RootContext,
    scope: dict[str, Any],
    capture: dict[str, Any],
    provenance: dict[str, Any],
) -> CaptureResult:
    # The context must still hold its pin before the first scan: a closed or
    # unpinned context would let the scan run against a name nobody holds.
    _require_open_context(context)
    matcher = _IgnoreMatcher(scope["ignore"], scope["case"])
    try:
        entries, issues, ignored_count, root_unstable = _scan_directory(
            context._handles[-1], context.scan_path, (), scope, matcher,
        )
    except _Unreadable as exc:
        raise CaptureError(f"workspace root is not enumerable: {exc.detail}") from exc
    _assert_root_identity(context)
    if root_unstable:
        raise CaptureError("workspace root changed while it was being enumerated")
    entries.sort(key=lambda entry: _path_bytes(entry["p"]))
    _check_collisions(entries, scope["case"])
    if not entries and not scope["expect_empty_root"]:
        raise CaptureError("empty entries require explicit expect_empty_root=true")
    if entries and scope["expect_empty_root"]:
        raise CaptureError("expect_empty_root=true conflicts with captured entries")
    finished_capture = dict(capture)
    finished_capture["finished_at"] = utc_timestamp()
    manifest = build_manifest(scope, finished_capture, entries, provenance)
    limitations = tuple(
        [f"out of scope metadata: {name}" for name in _OUT_OF_SCOPE_METADATA]
        + [
            "capture and provenance metadata are not protected by root_hash",
            "change detection uses before/after metadata checks and is not a snapshot guarantee",
            "baseline creation does not evaluate baseline trust",
            "capture pins the root and its ancestor directories with handles that omit FILE_SHARE_DELETE, "
            "so concurrent renames of those directories are refused while capture runs",
            "a writer holding FILE_WRITE_DATA can still set a reparse point on a physically empty root, "
            "because pinning refuses renames and deletes but not that operation",
            "a reparse point that is still present at the identity check fails the capture, but one set "
            "and removed entirely inside the scan window is not detected",
            "workspace roots on file systems that do not report a non-zero 128-bit file identity are rejected "
            "instead of captured",
            "only NTFS volumes are supported; the file system is read from the pinned root handle",
            "directories are enumerated from pinned handles and every opened child's 128-bit file identity "
            "is compared with the identity the enumeration reported, so a mismatch fails the capture",
            "reparse points are recorded but never followed: symbolic links record their target string, "
            "junctions and unrecognized tags are recorded as unsupported and are not descended into",
            "capture also opens each inspected object without FILE_SHARE_DELETE, so concurrent deletes "
            "or renames of those objects are refused while they are being inspected",
            "the count of ignored descendants is produced by enumerating pinned directory handles "
            "with the same 128-bit identity check as the manifest entries, and no ignored file is "
            "opened or read for content; the count is not covered by root_hash and is not "
            "stability-checked, so a subtree that changes while it is counted can be counted "
            "inaccurately; it remains a declared exclusion count, not integrity evidence",
            "file content is read from the same handle whose 128-bit file identity was compared "
            "with the directory enumeration, so a file that is deleted and replaced cannot be "
            "hashed in place of the enumerated object",
            "the read handle shares FILE_SHARE_READ and FILE_SHARE_WRITE but not FILE_SHARE_DELETE, "
            "so renames and deletes of the file are refused while it is read, but concurrent writes "
            "to its content are not refused",
            "the file content hash is checked, not proven: the size, LastWriteTime, ChangeTime and "
            "reparse state are compared before and after the read, and a disagreement produces a "
            "coverage gap instead of a hash, but a writer holding its own handle can rewrite bytes "
            "in place without changing the size, and NTFS and ReFS may defer the metadata update "
            "until the writing handle is closed, in which case the change is not detected and the "
            "resulting hash is not evidence of one atomic state",
            "entries without a content hash record the size reported by the directory enumeration; "
            "no path-based re-read participates in file content evidence",
        ]
    )
    return CaptureResult(manifest, tuple(issues), ignored_count, limitations)
