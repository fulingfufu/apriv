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
from pathlib import Path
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


def _stat_signature(value: os.stat_result) -> tuple[int, int, int, int, int, int]:
    return (
        value.st_dev,
        value.st_ino,
        value.st_mode,
        value.st_size,
        value.st_mtime_ns,
        value.st_ctime_ns,
    )


def _obs_for_error(exc: OSError) -> str:
    if isinstance(exc, PermissionError):
        return "denied"
    if isinstance(exc, FileNotFoundError):
        return "vanished"
    return "io_error"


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


def _kind(path: Path, metadata: os.stat_result) -> str:
    mode = metadata.st_mode
    if stat.S_ISLNK(mode):
        return "l"
    attributes = getattr(metadata, "st_file_attributes", 0)
    if attributes & _REPARSE_POINT:
        return "o"
    if stat.S_ISDIR(mode):
        return "o" if os.path.ismount(path) else "d"
    if stat.S_ISREG(mode):
        return "f"
    return "o"


def _is_real_directory(path: Path) -> bool:
    try:
        metadata = os.lstat(path)
    except OSError:
        return False
    return _kind(path, metadata) == "d"


def _count_ignored_descendants(path: Path) -> int:
    count = 0
    try:
        with os.scandir(path) as children:
            for child in children:
                count += 1
                child_path = Path(child.path)
                if _is_real_directory(child_path):
                    count += _count_ignored_descendants(child_path)
    except OSError as exc:
        raise CaptureError(f"cannot count ignored paths under {path}: {_detail(exc)}") from exc
    return count


class _UnstableFile(Exception):
    pass


def _hash_regular_file(path: Path, before: os.stat_result) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        opened = os.fstat(stream.fileno())
        if _stat_signature(opened) != _stat_signature(before):
            raise _UnstableFile("file changed or was replaced before it could be read")
        while True:
            chunk = stream.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
        finished = os.fstat(stream.fileno())
    closed = os.lstat(path)
    if _stat_signature(finished) != _stat_signature(before) or _stat_signature(closed) != _stat_signature(before):
        raise _UnstableFile("file changed while it was being read")
    return "sha256:" + digest.hexdigest()


def _scan_directory(
    path: Path,
    parts: tuple[str, ...],
    scope: dict[str, Any],
    matcher: _IgnoreMatcher,
) -> tuple[list[dict[str, Any]], list[CollectionIssue], int]:
    entries: list[dict[str, Any]] = []
    issues: list[CollectionIssue] = []
    ignored_count = 0
    with os.scandir(path) as iterator:
        children = sorted(iterator, key=lambda child: _path_bytes(child.name))
    for child in children:
        child_path = Path(child.path)
        relative = _manifest_path(parts + (child.name,), scope["normalize"])
        try:
            before = os.lstat(child_path)
        except OSError as exc:
            raise CaptureError(f"cannot identify {relative}: {_detail(exc)}") from exc
        kind = _kind(child_path, before)
        if matcher.matches(relative):
            ignored_count += 1
            if matcher.prunes(relative, kind == "d"):
                ignored_count += _count_ignored_descendants(child_path)
            elif kind == "d":
                child_entries, child_issues, child_ignored = _scan_directory(
                    child_path, parts + (child.name,), scope, matcher,
                )
                entries.extend(child_entries)
                issues.extend(child_issues)
                ignored_count += child_ignored
            continue
        if kind == "d":
            entry: dict[str, Any] = {"p": relative, "t": "d"}
            try:
                child_entries, child_issues, child_ignored = _scan_directory(
                    child_path, parts + (child.name,), scope, matcher,
                )
            except OSError as exc:
                observation = _obs_for_error(exc)
                entry["obs"] = observation
                issues.append(CollectionIssue(relative, observation, _detail(exc)))
            else:
                entries.extend(child_entries)
                issues.extend(child_issues)
                ignored_count += child_ignored
                try:
                    after = os.lstat(child_path)
                    if _stat_signature(after) != _stat_signature(before):
                        entry["obs"] = "io_error"
                        issues.append(CollectionIssue(relative, "unstable", "directory changed during enumeration"))
                except OSError as exc:
                    observation = _obs_for_error(exc)
                    entry["obs"] = observation
                    issues.append(CollectionIssue(relative, observation, _detail(exc)))
            entries.append(entry)
        elif kind == "f":
            entry = {"p": relative, "t": "f", "s": before.st_size}
            try:
                entry["h"] = _hash_regular_file(child_path, before)
            except _UnstableFile as exc:
                entry.pop("h", None)
                entry["obs"] = "io_error"
                issues.append(CollectionIssue(relative, "unstable", str(exc)))
            except OSError as exc:
                entry.pop("h", None)
                observation = _obs_for_error(exc)
                entry["obs"] = observation
                issues.append(CollectionIssue(relative, observation, _detail(exc)))
            entries.append(entry)
        elif kind == "l":
            try:
                target = os.readlink(child_path)
                repeated = os.readlink(child_path)
                after = os.lstat(child_path)
            except OSError as exc:
                raise CaptureError(f"cannot read symlink target {relative}: {_detail(exc)}") from exc
            if target != repeated or _stat_signature(after) != _stat_signature(before):
                raise CaptureError(f"symlink changed during capture: {relative}")
            entries.append({"p": relative, "t": "l", "lt": target})
        else:
            entries.append({"p": relative, "t": "o"})
            issues.append(CollectionIssue(relative, "unsupported", "unsupported object, mount point, or reparse point"))
    return entries, issues, ignored_count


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
        _kernel32 = library
    return _kernel32


def _drive_type(drive: str) -> int:
    """Return the Win32 drive type for a root-relative drive such as ``D:``."""
    return _kernel().GetDriveTypeW(drive + "\\")


def _open_directory_handle(path: str, label: str) -> int:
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
        raise CaptureError(
            f"{label} is unavailable or cannot be pinned: {path} "
            f"(winerror={ctypes.get_last_error()})"
        )
    return handle


def _close_handle(handle: int) -> None:
    _kernel().CloseHandle(ctypes.c_void_p(handle))


def _final_path(handle: int) -> str:
    buffer = ctypes.create_unicode_buffer(_FINAL_PATH_BUFFER)
    length = _kernel().GetFinalPathNameByHandleW(
        handle, buffer, _FINAL_PATH_BUFFER, _VOLUME_NAME_DOS | _FILE_NAME_NORMALIZED,
    )
    if length == 0 or length >= _FINAL_PATH_BUFFER:
        raise CaptureError(
            f"workspace root has no usable final path (winerror={ctypes.get_last_error()})"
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


def _open_component(component: str, label: str) -> tuple[int, tuple[int, bytes]]:
    """Open one path component without following reparse points and pin it."""
    handle = _open_directory_handle(component, label)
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


def _normalize_root_input(root: str | os.PathLike[str]) -> _RootPath:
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
        raise CaptureError(f"workspace root is not a path: {root!r}") from exc
    if isinstance(raw, bytes):
        raise CaptureError(f"workspace root must be a text path: {raw!r}")
    value = raw.replace("/", "\\")
    if value.upper().startswith(("GLOBALROOT", "\\GLOBALROOT")):
        raise CaptureError(f"workspace root must not use a GLOBALROOT path: {raw!r}")
    if value.startswith("\\\\"):
        raise CaptureError(
            f"workspace root must not be a UNC, device, or verbatim path: {raw!r}"
        )
    if value.startswith("\\??\\"):
        raise CaptureError(f"workspace root must not use a \\??\\ device path: {raw!r}")
    drive, tail = os.path.splitdrive(value)
    if (
        len(drive) != 2
        or drive[1] != ":"
        or not drive[0].isalpha()
        or not tail.startswith("\\")
    ):
        raise CaptureError(
            f"workspace root must be an absolute drive-letter path (for example D:\\workspace): {raw!r}"
        )
    value = re.sub(r"\\{2,}", "\\\\", value)
    drive, tail = os.path.splitdrive(value)
    parts = tuple(part for part in tail.split("\\") if part)
    for part in parts:
        if part in {".", ".."}:
            raise CaptureError(
                f"workspace root must not contain '.' or '..' components: {raw!r}"
            )
        if part.endswith(".") or part.endswith(" "):
            raise CaptureError(
                f"workspace root must not contain components ending in '.' or a space: {raw!r}"
            )
        if ":" in part:
            raise CaptureError(
                f"workspace root must not select an alternate data stream: {raw!r}"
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
    scan_root = Path(context.scan_path)
    # The context must still hold its pin before the first scan: a closed or
    # unpinned context would let the scan run against a name nobody holds.
    _require_open_context(context)
    matcher = _IgnoreMatcher(scope["ignore"], scope["case"])
    try:
        with os.scandir(scan_root):
            pass
        entries, issues, ignored_count = _scan_directory(scan_root, (), scope, matcher)
    except OSError as exc:
        raise CaptureError(f"workspace root is not enumerable: {_detail(exc)}") from exc
    _assert_root_identity(context)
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
        ]
    )
    return CaptureResult(manifest, tuple(issues), ignored_count, limitations)
