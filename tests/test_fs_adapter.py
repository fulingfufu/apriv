from __future__ import annotations

import ctypes
import hashlib
import inspect
import os
import subprocess
import time
from pathlib import Path

import pytest

import apriv.fs_adapter as fs
from apriv.models import CaptureError

pytestmark = pytest.mark.skipif(os.name != "nt", reason="requires the Windows NTFS adapter")

_DELETE = 0x00010000
_FILE_WRITE_DATA = 0x00000002
_SHARE_ALL = 0x7
_BACKUP_SEMANTICS = 0x02000000
_OPEN_REPARSE_POINT = 0x00200000
_INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
_FSCTL_SET_REPARSE_POINT = 0x000900A4
_FSCTL_DELETE_REPARSE_POINT = 0x000900AC
_IO_REPARSE_TAG_MOUNT_POINT = 0xA0000003


def _kernel32():
    library = ctypes.WinDLL("kernel32", use_last_error=True)
    library.CreateFileW.argtypes = [
        ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p,
        ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p,
    ]
    library.CreateFileW.restype = ctypes.c_void_p
    library.CloseHandle.argtypes = [ctypes.c_void_p]
    library.CloseHandle.restype = ctypes.c_int
    library.DeviceIoControl.argtypes = [
        ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32,
        ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(ctypes.c_uint32), ctypes.c_void_p,
    ]
    library.DeviceIoControl.restype = ctypes.c_int
    return library


def _open_handle(path: Path, access: int, share: int = _SHARE_ALL,
                 flags: int = _BACKUP_SEMANTICS) -> tuple[int | None, int]:
    handle = _kernel32().CreateFileW(
        str(path), access, share, None, 3, flags, None,
    )
    if handle is None or handle == _INVALID_HANDLE_VALUE:
        return None, ctypes.get_last_error()
    return handle, 0


def _close_handle(handle: int) -> None:
    _kernel32().CloseHandle(ctypes.c_void_p(handle))


def _make_junction(link: Path, target: Path) -> None:
    completed = subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(link), str(target)],
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, f"mklink failed ({completed.returncode}): {completed.stdout}{completed.stderr}"


def _mount_point_payload(target: Path) -> bytes:
    """Build the REPARSE_DATA_BUFFER mklink writes for a junction (PathBuffer at offset 16)."""
    substitute = ("\\??\\" + str(target)).encode("utf-16-le")
    printable = str(target).encode("utf-16-le")
    print_offset = len(substitute) + 2
    data_length = 8 + print_offset + len(printable) + 2
    buffer = bytearray(8 + data_length)
    buffer[0:4] = _IO_REPARSE_TAG_MOUNT_POINT.to_bytes(4, "little")
    buffer[4:6] = data_length.to_bytes(2, "little")
    buffer[10:12] = len(substitute).to_bytes(2, "little")
    buffer[12:14] = print_offset.to_bytes(2, "little")
    buffer[14:16] = len(printable).to_bytes(2, "little")
    buffer[16:16 + len(substitute)] = substitute
    cursor = 16 + len(substitute) + 2
    buffer[cursor:cursor + len(printable)] = printable
    return bytes(buffer)


def _device_io(path: Path, code: int, payload: bytes, flags: int = _BACKUP_SEMANTICS) -> tuple[bool, int]:
    handle, error = _open_handle(path, _FILE_WRITE_DATA | 0x80, flags=flags)
    if handle is None:
        return False, error
    try:
        returned = ctypes.c_uint32(0)
        buffer = ctypes.create_string_buffer(payload, len(payload))
        ok = _kernel32().DeviceIoControl(
            ctypes.c_void_p(handle), code, buffer, len(payload), None, 0,
            ctypes.byref(returned), None,
        )
        return (True, 0) if ok else (False, ctypes.get_last_error())
    finally:
        _close_handle(handle)


def _set_junction(path: Path, target: Path) -> tuple[bool, int]:
    """FSCTL_SET_REPARSE_POINT; requires a physically empty directory."""
    return _device_io(path, _FSCTL_SET_REPARSE_POINT, _mount_point_payload(target))


def _clear_junction(path: Path) -> tuple[bool, int]:
    """FSCTL_DELETE_REPARSE_POINT; OPEN_REPARSE_POINT is required or the handle follows the junction."""
    tag = bytearray(8)
    tag[0:4] = _IO_REPARSE_TAG_MOUNT_POINT.to_bytes(4, "little")
    return _device_io(path, _FSCTL_DELETE_REPARSE_POINT, bytes(tag),
                      flags=_BACKUP_SEMANTICS | _OPEN_REPARSE_POINT)


def _scope(**changes) -> dict:
    value = {
        "root_id": "ws-test",
        "recovery_point_id": "rp-test",
        "expect_empty_root": False,
        "follow_symlinks": False,
        "case": "insensitive-preserving",
        "normalize": "none",
        "ignore": [],
        "ignore_mode": "glob-v1",
    }
    value.update(changes)
    return value


def _capture() -> dict:
    return {
        "started_at": "2026-01-01T00:00:00Z",
        "finished_at": "2026-01-01T00:00:01Z",
        "time_source": {"kind": "local", "identity": "test", "resolution": "1us", "deviation": "not measured"},
        "quiescence": "UNKNOWN",
        "adapter": "apriv-fs-adapter",
        "adapter_version": "0.1.0",
    }


def _provenance() -> dict[str, str]:
    return {"provider": "test", "identity": "tester", "policy_id": "apriv-default"}


def _capture_root(root: Path, **scope_changes):
    return fs.capture_workspace(root, _scope(**scope_changes), _capture(), _provenance())


def _same_location(candidate: object, expected: Path) -> bool:
    """Compare a scanned path (which is verbatim, ``\\\\?\\...``) with a test path."""
    value = os.fspath(candidate)
    if value.startswith("\\\\?\\"):
        value = value[4:]
    return os.path.normcase(os.path.normpath(value)) == os.path.normcase(os.path.normpath(str(expected)))


def _rename_with_retry(source: Path, destination: Path, timeout: float = 5.0) -> None:
    """Rename a directory, retrying briefly while Windows releases transient handles.

    A handle that lacks FILE_SHARE_DELETE makes the rename fail with a sharing
    violation, so this helper only absorbs short-lived handles held by other
    processes (indexers, antivirus). It never turns a persistent refusal into a
    pass: after ``timeout`` seconds the original error is raised.
    """
    deadline = time.monotonic() + timeout
    while True:
        try:
            os.rename(source, destination)
            return
        except OSError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(0.05)


def test_files_directories_empty_directory_and_binary_content(tmp_path: Path) -> None:
    (tmp_path / "empty").mkdir()
    (tmp_path / "src").mkdir()
    content = b"a\r\n\x00b\n"
    (tmp_path / "src" / "data.bin").write_bytes(content)
    result = _capture_root(tmp_path)

    assert [entry["p"] for entry in result.manifest["entries"]] == ["empty", "src", "src/data.bin"]
    file_entry = result.manifest["entries"][2]
    assert file_entry == {
        "p": "src/data.bin", "t": "f", "s": len(content),
        "h": "sha256:" + hashlib.sha256(content).hexdigest(),
    }
    assert result.issues == ()


def test_empty_root_requires_explicit_declaration(tmp_path: Path) -> None:
    with pytest.raises(CaptureError, match="expect_empty_root"):
        _capture_root(tmp_path)
    result = _capture_root(tmp_path, expect_empty_root=True)
    assert result.manifest["entries"] == []


def test_missing_root_and_file_root_fail_without_manifest(tmp_path: Path) -> None:
    with pytest.raises(CaptureError):
        _capture_root(tmp_path / "missing")
    file_path = tmp_path / "file"
    file_path.write_bytes(b"x")
    with pytest.raises(CaptureError, match="real directory"):
        _capture_root(file_path)


def test_ignore_rules_do_not_hash_or_list_ignored_paths(tmp_path: Path) -> None:
    (tmp_path / "a.log").write_bytes(b"secret")
    (tmp_path / "keep.txt").write_bytes(b"keep")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "nested").mkdir()
    (tmp_path / "node_modules" / "nested" / "x.js").write_bytes(b"x")
    result = _capture_root(tmp_path, ignore=["*.log", "node_modules/"])

    assert [entry["p"] for entry in result.manifest["entries"]] == ["keep.txt"]
    assert result.ignored_path_count == 4
    assert b"secret" not in str(result.manifest).encode()


def test_nfc_collision_fails_closed_on_windows(tmp_path: Path) -> None:
    (tmp_path / "a\u0301.txt").write_bytes(b"1")
    (tmp_path / "\u00e1.txt").write_bytes(b"2")
    with pytest.raises(CaptureError, match="collision"):
        _capture_root(tmp_path, normalize="nfc")


def test_directory_enumeration_denial_is_recorded(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    denied = tmp_path / "denied"
    denied.mkdir()
    original = fs._enumerate_directory

    def deny(handle: int, label: str) -> list[object]:
        if _same_location(label, denied):
            raise fs._Unreadable("denied", "simulated Windows access denied")
        return original(handle, label)

    monkeypatch.setattr(fs, "_enumerate_directory", deny)
    result = _capture_root(tmp_path)
    assert result.manifest["entries"] == [{"p": "denied", "t": "d", "obs": "denied"}]
    assert result.issues[0].kind == "denied"


def test_unidentifiable_child_aborts_instead_of_dropping_it(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    child = tmp_path / "child"
    child.write_bytes(b"x")
    original = fs._file_id

    def identify(handle: int, path: str) -> tuple[int, bytes]:
        if _same_location(path, child):
            raise CaptureError(f"cannot verify the identity of {path}")
        return original(handle, path)

    monkeypatch.setattr(fs, "_file_id", identify)
    with pytest.raises(CaptureError, match="identity"):
        _capture_root(tmp_path)


def test_file_change_during_hash_is_a_coverage_gap(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A change seen from the read handle after the content read is recorded, not hashed away."""
    child = tmp_path / "changing.bin"
    child.write_bytes(b"before")
    real = fs._kernel()
    original_open = fs._open_child
    file_handles: set[int] = set()
    basic_reads: dict[int, int] = {}

    def record_open(path: str, label: str, access: int) -> int:
        handle = original_open(path, label, access)
        if _same_location(path, child):
            file_handles.add(handle)
        return handle

    class Drifting:
        """Second basic-info read of the file reports a different ChangeTime."""

        def __getattr__(self, name: str) -> object:
            return getattr(real, name)

        def GetFileInformationByHandleEx(self, handle: object, info_class: int,
                                          buffer: object, size: int) -> int:
            ok = real.GetFileInformationByHandleEx(handle, info_class, buffer, size)
            if ok and info_class == fs._FILE_BASIC_INFO_CLASS and _handle_value(handle) in file_handles:
                key = _handle_value(handle)
                basic_reads[key] = basic_reads.get(key, 0) + 1
                if basic_reads[key] > 1:
                    basic = ctypes.cast(buffer, ctypes.POINTER(fs._FileBasicInfo)).contents
                    basic.ChangeTime += 100
            return ok

    monkeypatch.setattr(fs, "_open_child", record_open)
    monkeypatch.setattr(fs, "_kernel", lambda: Drifting())
    result = _capture_root(tmp_path)
    entry = result.manifest["entries"][0]
    assert entry["obs"] == "io_error"
    assert "h" not in entry
    assert result.issues[0].path == "changing.bin"
    assert result.issues[0].kind == "unstable"


def test_windows_exclusive_file_lock_is_not_silently_ignored(tmp_path: Path) -> None:
    child = tmp_path / "locked.bin"
    child.write_bytes(b"locked")
    handle, error = _open_handle(child, 0x80000000, share=0, flags=0x80)
    assert handle is not None, f"cannot acquire the test lock (WinError {error})"
    try:
        result = _capture_root(tmp_path)
    finally:
        _close_handle(handle)
    entry = result.manifest["entries"][0]
    assert entry["obs"] == "denied"
    assert "h" not in entry
    assert result.issues[0].kind == "denied"


def _make_symlink(target: str, link: Path) -> None:
    try:
        os.symlink(target, link)
    except OSError as exc:
        if getattr(exc, "winerror", None) == 1314:  # ERROR_PRIVILEGE_NOT_HELD
            pytest.skip(f"Windows symlink creation requires a privilege this session lacks: {exc}")
        raise


@pytest.mark.parametrize("winerror", [1314, 3, 5])
def test_symlink_setup_only_skips_missing_privilege(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, winerror: int,
) -> None:
    error = ctypes.WinError(winerror)

    def fail(*args: object) -> None:
        raise error

    monkeypatch.setattr(os, "symlink", fail)
    if winerror == 1314:
        with pytest.raises(pytest.skip.Exception, match=r"WinError 1314"):
            _make_symlink("target.txt", tmp_path / "link")
    else:
        with pytest.raises(OSError) as caught:
            _make_symlink("target.txt", tmp_path / "link")
        assert caught.value is error


def test_symlink_and_dangling_link_targets_when_permitted(tmp_path: Path) -> None:
    (tmp_path / "target.txt").write_bytes(b"target")
    _make_symlink("target.txt", tmp_path / "link")
    _make_symlink("missing.txt", tmp_path / "dangling")
    result = _capture_root(tmp_path)
    links = {entry["p"]: entry["lt"] for entry in result.manifest["entries"] if entry["t"] == "l"}
    assert links == {"dangling": "missing.txt", "link": "target.txt"}


def test_windows_junction_is_unsupported_and_not_followed(tmp_path: Path) -> None:
    target = tmp_path / "target"
    target.mkdir()
    (target / "inside.txt").write_bytes(b"inside")
    junction = tmp_path / "junction"
    _make_junction(junction, target)
    result = _capture_root(tmp_path)
    entries = {entry["p"]: entry for entry in result.manifest["entries"]}
    assert entries["junction"]["t"] == "o"
    assert "junction/inside.txt" not in entries
    assert any(issue.path == "junction" and issue.kind == "unsupported" for issue in result.issues)


def test_mtime_only_change_does_not_change_root_hash(tmp_path: Path) -> None:
    child = tmp_path / "a.txt"
    child.write_bytes(b"same")
    first = _capture_root(tmp_path)
    os.utime(child, ns=(1_000_000_000, 1_000_000_000))
    second = _capture_root(tmp_path)
    assert first.manifest["root_hash"] == second.manifest["root_hash"]


# --- P0-1 root acquisition: pinning, identity, path preprocessing ----------


def test_junction_root_is_rejected(tmp_path: Path) -> None:
    """B1: a junction root is refused instead of scanning the tree behind it."""
    target = tmp_path / "target"
    target.mkdir()
    (target / "a.txt").write_bytes(b"a")
    junction = tmp_path / "jnk"
    _make_junction(junction, target)
    with pytest.raises(CaptureError, match="reparse point"):
        _capture_root(junction)


def test_intermediate_junction_component_is_rejected(tmp_path: Path) -> None:
    """B3: a junction above the root is refused, so the root is not reached through it."""
    target = tmp_path / "target"
    (target / "ws").mkdir(parents=True)
    (target / "ws" / "a.txt").write_bytes(b"a")
    junction = tmp_path / "jnk"
    _make_junction(junction, target)
    with pytest.raises(CaptureError, match="reparse point"):
        _capture_root(junction / "ws")


@pytest.mark.parametrize("suffix", ["::$DATA", ":stream"])
def test_alternate_data_stream_root_is_rejected_before_any_open(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, suffix: str,
) -> None:
    """B4: ADS/colon roots fail during preprocessing, before a handle is opened."""
    opened: list[object] = []

    def forbidden(*args: object, **kwargs: object) -> int:
        opened.append(args)
        raise AssertionError("no handle may be opened for a rejected root")

    monkeypatch.setattr(fs, "_open_directory_handle", forbidden)
    with pytest.raises(CaptureError, match="alternate data stream"):
        _capture_root(Path(str(tmp_path) + suffix))
    assert opened == []


def test_attribute_tag_read_failure_aborts_capture(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """B5: a failed FileAttributeTagInfo read aborts capture instead of guessing."""
    real = fs._kernel()
    monkeypatch.setattr(fs, "_kernel", lambda: _FaultyKernel(real, "tag_fail"))
    with pytest.raises(CaptureError, match="cannot read file attributes"):
        _capture_root(tmp_path)


class _FaultyKernel:
    """A kernel32 proxy that fails one call on demand."""

    def __init__(self, real: object, fault: str) -> None:
        self._real = real
        self._fault = fault

    def CreateFileW(self, path: object, access: int, share: int, security: object,
                    disposition: int, flags: int, template: object) -> int:
        if self._fault == "open_missing":
            ctypes.set_last_error(2)
            return _INVALID_HANDLE_VALUE
        if self._fault == "open_denied":
            ctypes.set_last_error(32)
            return _INVALID_HANDLE_VALUE
        return self._real.CreateFileW(path, access, share, security, disposition, flags, template)

    def GetVolumeInformationByHandleW(self, handle: object, name: object, name_size: int,
                                      serial: object, maximum_component: object, flags: object,
                                      filesystem: object, filesystem_size: int) -> int:
        if self._fault == "volume_fat":
            filesystem.value = "FAT32"
            return 1
        return self._real.GetVolumeInformationByHandleW(
            handle, name, name_size, serial, maximum_component, flags, filesystem, filesystem_size,
        )

    def GetFileInformationByHandleEx(self, handle: object, info_class: int, buffer: object, size: int) -> int:
        if self._fault == "enum_truncated" and info_class in {
            fs._FILE_ID_EXTD_DIRECTORY_INFO_CLASS, fs._FILE_ID_EXTD_DIRECTORY_RESTART_INFO_CLASS,
        }:
            raw = bytearray(size)
            raw[fs._ENUM_NAME_LENGTH_OFFSET:fs._ENUM_NAME_LENGTH_OFFSET + 4] = (
                size + 2
            ).to_bytes(4, "little")
            ctypes.memmove(buffer, bytes(raw), size)
            return 1
        if info_class == fs._FILE_ID_INFO_CLASS and self._fault in {"id_zero", "id_fail"}:
            if self._fault == "id_fail":
                ctypes.set_last_error(87)
                return 0
            info = ctypes.cast(buffer, ctypes.POINTER(fs._FileIdInfo)).contents
            info.volume_serial_number = 7
            for index in range(fs._FILE_ID_BYTES):
                info.file_id[index] = 0
            return 1
        if info_class == fs._FILE_ATTRIBUTE_TAG_INFO_CLASS and self._fault == "tag_fail":
            ctypes.set_last_error(87)
            return 0
        return self._real.GetFileInformationByHandleEx(handle, info_class, buffer, size)

    def __getattr__(self, name: str) -> object:
        return getattr(self._real, name)


@pytest.mark.parametrize(
    ("mode", "match"),
    [("id_zero", "all-zero"), ("id_fail", "FileIdInfo failed")],
)
def test_file_id_must_succeed_and_be_non_zero(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str, match: str,
) -> None:
    """B6: FileIdInfo failure and an all-zero FileId both fail closed, with no 64-bit fallback."""
    real = fs._kernel()
    monkeypatch.setattr(fs, "_kernel", lambda: _FaultyKernel(real, mode))
    with pytest.raises(CaptureError, match=match):
        _capture_root(tmp_path)
    source = inspect.getsource(fs)
    assert "nFileIndex" not in source
    assert "GetFileInformationByHandle(" not in source


def test_preexisting_delete_handle_prevents_capture(tmp_path: Path) -> None:
    """B7: an existing DELETE holder makes the pin impossible -> fail closed."""
    (tmp_path / "a.txt").write_bytes(b"a")
    handle, error = _open_handle(tmp_path, _DELETE)
    assert handle is not None, f"cannot hold the test DELETE handle (WinError {error})"
    try:
        with pytest.raises(CaptureError, match=r"cannot be pinned|winerror=32"):
            _capture_root(tmp_path)
    finally:
        _close_handle(handle)


def test_delete_open_is_refused_while_root_is_pinned(tmp_path: Path) -> None:
    """B8: while the root is pinned, a new DELETE open is refused and scanning still works."""
    root = tmp_path / "ws"
    root.mkdir()
    (root / "a.txt").write_bytes(b"a")
    with fs.open_root_context(root) as context:
        handle, error = _open_handle(root, _DELETE)
        assert handle is None
        assert error == 32
        result = fs.capture_workspace(context, _scope(), _capture(), _provenance())
        assert [entry["p"] for entry in result.manifest["entries"]] == ["a.txt"]


def test_pinned_ancestors_refuse_rename_until_released(tmp_path: Path) -> None:
    """B9: root, intermediate and upper directories cannot be renamed while pinned."""
    outer = tmp_path / "outer"
    outer.mkdir()
    mid = outer / "mid"
    mid.mkdir()
    root = mid / "root"
    root.mkdir()
    (root / "a.txt").write_bytes(b"a")
    with fs.open_root_context(root):
        for path, destination in (
            (root, mid / "root-renamed"),
            (mid, outer / "mid-renamed"),
            (outer, tmp_path / "outer-renamed"),
        ):
            with pytest.raises(OSError) as excinfo:
                os.rename(path, destination)
            assert excinfo.value.winerror == 32
    os.rename(root, mid / "root-renamed")
    os.rename(mid, outer / "mid-renamed")
    os.rename(outer, tmp_path / "outer-renamed")


def test_identity_mismatch_after_scan_aborts_capture(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """B10: if the scanned name no longer resolves to the pinned object, capture fails."""
    (tmp_path / "a.txt").write_bytes(b"a")
    original = fs._file_id

    def tampered(handle: int, path: str) -> tuple[int, bytes]:
        identity = original(handle, path)
        return (identity[0] + 1, identity[1]) if path.startswith("\\\\?\\") else identity

    monkeypatch.setattr(fs, "_file_id", tampered)
    with pytest.raises(CaptureError, match="root identity mismatch"):
        _capture_root(tmp_path)


def test_context_handles_are_released_after_success_and_failure(tmp_path: Path) -> None:
    """B11: no handle outlives capture, so the root and rejected roots can be renamed."""
    root = tmp_path / "ws"
    root.mkdir()
    (root / "a.txt").write_bytes(b"a")
    _capture_root(root)
    os.rename(root, tmp_path / "ws-renamed")

    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(CaptureError, match="expect_empty_root"):
        _capture_root(empty)
    os.rename(empty, tmp_path / "empty-renamed")

    target = tmp_path / "target"
    target.mkdir()
    junction = tmp_path / "jnk"
    _make_junction(junction, target)
    with pytest.raises(CaptureError, match="reparse point"):
        _capture_root(junction)
    os.rename(junction, tmp_path / "jnk-renamed")


@pytest.mark.parametrize(
    ("value", "match"),
    [
        ("\\ws", "absolute drive-letter"),
        ("D:ws", "absolute drive-letter"),
        ("ws", "absolute drive-letter"),
        ("D:\\ws\\.\\sub", r"'.' or '..'"),
        ("D:\\ws\\..\\sub", r"'.' or '..'"),
        ("D:\\ws.", "ending in"),
        ("D:\\ws ", "ending in"),
        ("\\\\server\\share\\ws", "UNC"),
        ("\\\\?\\D:\\ws", "verbatim"),
        ("\\\\.\\D:\\ws", "verbatim"),
        ("\\??\\D:\\ws", "device path"),
        ("\\GLOBALROOT\\Device\\X", "GLOBALROOT"),
        ("D:\\ws:stream", "alternate data stream"),
    ],
)
def test_root_input_preprocessing_rejects_aliases(value: str, match: str) -> None:
    """The root string is validated without abspath, so no alias is silently resolved."""
    with pytest.raises(CaptureError, match=match):
        fs._normalize_root_input(value)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("D:\\ws", "D:\\ws"),
        ("D:\\ws\\sub", "D:\\ws\\sub"),
        ("D:\\ws\\\\sub\\\\", "D:\\ws\\sub"),
        ("D:/ws/sub", "D:\\ws\\sub"),
    ],
)
def test_root_input_preprocessing_only_normalises_separators(value: str, expected: str) -> None:
    parsed = fs._normalize_root_input(value)
    assert parsed.drive == "D:"
    assert parsed.path == expected


def test_network_drive_roots_are_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A mapped network drive is a UNC root in disguise and is refused the same way."""
    monkeypatch.setattr(fs, "_drive_type", lambda drive: fs._DRIVE_REMOTE)
    with pytest.raises(CaptureError, match="network drive"):
        fs.open_root_context(tmp_path)


def test_scan_path_is_the_handle_final_path(tmp_path: Path) -> None:
    """The scanned name comes from the pinned root handle, not from the user string."""
    root = tmp_path / "ws"
    root.mkdir()
    (root / "a.txt").write_bytes(b"a")
    with fs.open_root_context(str(root).replace("\\", "/")) as context:
        assert context.scan_path.startswith("\\\\?\\")
        assert not context.scan_path.startswith("\\\\?\\UNC\\")
        assert context.dos_path == context.scan_path[len("\\\\?\\"):]
        assert os.path.isdir(context.scan_path)
        assert os.path.normpath(context.scan_path) == context.scan_path
        assert not os.path.ismount(context.scan_path)
        with os.scandir(context.scan_path) as iterator:
            assert [entry.name for entry in iterator] == ["a.txt"]


def test_closed_root_context_cannot_be_reused(tmp_path: Path) -> None:
    """A closed context fails instead of capturing a name nobody pins."""
    root = tmp_path / "ws"
    root.mkdir()
    (root / "a.txt").write_bytes(b"a")
    context = fs.open_root_context(root)
    with context:
        fs.capture_workspace(context, _scope(), _capture(), _provenance())
    assert context._closed
    assert context._handles == []
    with pytest.raises(CaptureError, match="already closed"):
        with context:
            pass
    with pytest.raises(CaptureError, match="already closed"):
        fs.capture_workspace(context, _scope(), _capture(), _provenance())


def test_context_without_a_usable_pin_is_rejected(tmp_path: Path) -> None:
    """An empty or invalid handle list fails before any scan starts."""
    root = tmp_path / "ws"
    root.mkdir()
    (root / "a.txt").write_bytes(b"a")
    unpinned = fs.RootContext(
        requested_path=str(root),
        scan_path=str(root),
        dos_path=str(root),
        identity=(0, bytes(16)),
        _handles=[],
    )
    with pytest.raises(CaptureError, match="no pinned handle"):
        fs.capture_workspace(unpinned, _scope(), _capture(), _provenance())
    invalid = fs.RootContext(
        requested_path=str(root),
        scan_path=str(root),
        dos_path=str(root),
        identity=(0, bytes(16)),
        _handles=[_INVALID_HANDLE_VALUE],
    )
    with pytest.raises(CaptureError, match="invalid handle"):
        fs.capture_workspace(invalid, _scope(), _capture(), _provenance())


def test_context_releases_handles_on_normal_and_error_paths(tmp_path: Path) -> None:
    """Closing stays idempotent and both exits leave the directory renameable."""
    root = tmp_path / "ws"
    root.mkdir()
    (root / "a.txt").write_bytes(b"a")
    with fs.open_root_context(root):
        pass
    os.rename(root, tmp_path / "ws-renamed")

    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(CaptureError, match="expect_empty_root"):
        with fs.open_root_context(empty) as context:
            fs.capture_workspace(context, _scope(), _capture(), _provenance())
    os.rename(empty, tmp_path / "empty-renamed")

    again = tmp_path / "again"
    again.mkdir()
    (again / "a.txt").write_bytes(b"a")
    context = fs.open_root_context(again)
    fs._close_context(context)
    fs._close_context(context)
    assert context._handles == []
    os.rename(again, tmp_path / "again-renamed")


def test_reparse_point_set_while_pinned_is_detected(tmp_path: Path) -> None:
    """P1-1: a junction set on a pinned empty root is detected and the capture fails closed."""
    root = tmp_path / "ws"
    root.mkdir()  # FSCTL_SET_REPARSE_POINT refuses non-empty directories (winerror 145)
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "outside.txt").write_bytes(b"OUTSIDE")

    context = fs.open_root_context(root)
    try:
        ok, error = _set_junction(root, outside)
        assert ok, f"cannot set a junction on the pinned test directory (WinError {error})"
        # The pin did not stop the conversion, and the path scan now follows the target.
        assert [entry.name for entry in os.scandir(context.scan_path)] == ["outside.txt"]
        with pytest.raises(CaptureError, match="reparse point"):
            fs._assert_root_identity(context)
        # Fail closed: the foreign tree must never become an accepted manifest.
        with pytest.raises(CaptureError, match="reparse point"):
            fs.capture_workspace(context, _scope(), _capture(), _provenance())
    finally:
        fs._close_context(context)

    # Handles are released: the directory can be renamed even while it is a reparse point.
    renamed = tmp_path / "ws-renamed"
    os.rename(root, renamed)
    cleared, clear_error = _clear_junction(renamed)
    assert cleared, f"cannot clear the junction for cleanup: winerror={clear_error}"
    assert [entry.name for entry in os.scandir(renamed)] == []


# --- P0-2 slice 1: handle enumeration, identity, reparse classification ------


def test_volume_gate_rejects_a_non_ntfs_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    real = fs._kernel()
    monkeypatch.setattr(fs, "_kernel", lambda: _FaultyKernel(real, "volume_fat"))
    with pytest.raises(CaptureError, match="only NTFS"):
        _capture_root(tmp_path)


def test_volume_gate_reads_the_pinned_root_handle(tmp_path: Path) -> None:
    with fs.open_root_context(tmp_path) as context:
        assert fs._volume_filesystem(context._handles[-1], "test").upper() == "NTFS"


def test_directory_enumeration_never_scans_by_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The whole tree is enumerated through handles, not os.scandir."""
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "a.txt").write_bytes(b"a")

    def forbidden(*args: object, **kwargs: object) -> None:
        raise AssertionError("directory scanning must use handles, not paths")

    monkeypatch.setattr(fs.os, "scandir", forbidden)
    result = _capture_root(tmp_path)
    assert [entry["p"] for entry in result.manifest["entries"]] == ["sub", "sub/a.txt"]


def test_enumeration_pages_past_one_buffer(tmp_path: Path) -> None:
    """A directory larger than one 64 KiB page is enumerated completely."""
    count = 700
    stem = "n" + "x" * 60
    for index in range(count):
        (tmp_path / f"{stem}{index:04d}.bin").write_bytes(b"")
    result = _capture_root(tmp_path)
    paths = [entry["p"] for entry in result.manifest["entries"]]
    assert len(paths) == count
    assert paths == sorted(paths, key=lambda path: path.encode("utf-8"))


def test_enumeration_buffer_corruption_fails_closed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    real = fs._kernel()
    monkeypatch.setattr(fs, "_kernel", lambda: _FaultyKernel(real, "enum_truncated"))
    with pytest.raises(CaptureError, match="malformed"):
        _capture_root(tmp_path)


def test_enumerated_identity_must_match_the_opened_object(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "a.txt").write_bytes(b"a")
    with fs.open_root_context(tmp_path) as context:
        original = fs._file_id

        def drifting(handle: int, path: str) -> tuple[int, bytes]:
            identity = original(handle, path)
            if path != context.scan_path:
                return (identity[0], bytes([identity[1][0] ^ 0xFF]) + identity[1][1:])
            return identity

        monkeypatch.setattr(fs, "_file_id", drifting)
        with pytest.raises(CaptureError, match="identity mismatch"):
            fs.capture_workspace(context, _scope(), _capture(), _provenance())


def test_child_must_be_on_the_volume_of_its_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "a.txt").write_bytes(b"a")
    with fs.open_root_context(tmp_path) as context:
        original = fs._file_id

        def other_volume(handle: int, path: str) -> tuple[int, bytes]:
            identity = original(handle, path)
            if path != context.scan_path:
                return (identity[0] + 1, identity[1])
            return identity

        monkeypatch.setattr(fs, "_file_id", other_volume)
        with pytest.raises(CaptureError, match="volume identity mismatch"):
            fs.capture_workspace(context, _scope(), _capture(), _provenance())


def test_verify_child_rejects_contradictory_observations(monkeypatch: pytest.MonkeyPatch) -> None:
    """Enumeration and the opened object must agree on every distinguishing field."""
    file_id = bytes(range(16))
    record = fs._Enumerated(
        name="entry", file_attributes=0x410, reparse_tag=0xA000000C, file_id=file_id, size=0,
    )
    identity = (11, file_id)
    monkeypatch.setattr(fs, "_file_id", lambda handle, path: identity)
    monkeypatch.setattr(fs, "_attribute_tag", lambda handle, path: (0x410, 0xA000000C))
    assert fs._verify_child(0, "entry", record, 11) == (0x410, 0xA000000C, identity)

    monkeypatch.setattr(fs, "_file_id", lambda handle, path: (11, b"\xff" * 16))
    with pytest.raises(CaptureError, match="identity mismatch"):
        fs._verify_child(0, "entry", record, 11)

    monkeypatch.setattr(fs, "_file_id", lambda handle, path: identity)
    with pytest.raises(CaptureError, match="volume identity mismatch"):
        fs._verify_child(0, "entry", record, 12)

    monkeypatch.setattr(fs, "_attribute_tag", lambda handle, path: (0x410, 0xA0000003))
    with pytest.raises(CaptureError, match="reparse tag changed"):
        fs._verify_child(0, "entry", record, 11)

    monkeypatch.setattr(fs, "_attribute_tag", lambda handle, path: (0x410, 0))
    with pytest.raises(CaptureError, match="without a tag"):
        fs._verify_child(0, "entry", record, 11)

    monkeypatch.setattr(fs, "_attribute_tag", lambda handle, path: (0x30, 0x0A000003))
    with pytest.raises(CaptureError, match="reparse attribute changed"):
        fs._verify_child(0, "entry", record, 11)

    dir_record = fs._Enumerated(
        name="entry", file_attributes=0x30, reparse_tag=0, file_id=file_id, size=0,
    )
    monkeypatch.setattr(fs, "_attribute_tag", lambda handle, path: (0x20, 0))
    with pytest.raises(CaptureError, match="object type changed"):
        fs._verify_child(0, "entry", dir_record, 11)

    tagged_record = fs._Enumerated(
        name="entry", file_attributes=0x20, reparse_tag=0x1234, file_id=file_id, size=0,
    )
    with pytest.raises(CaptureError, match="enumerated reparse tag without a reparse attribute"):
        fs._verify_child(0, "entry", tagged_record, 11)

    monkeypatch.setattr(fs, "_attribute_tag", lambda handle, path: (0x20, 0x1234))
    untagged_record = fs._Enumerated(
        name="entry", file_attributes=0x20, reparse_tag=0, file_id=file_id, size=0,
    )
    with pytest.raises(CaptureError, match="reparse tag without a reparse attribute"):
        fs._verify_child(0, "entry", untagged_record, 11)


def test_directory_name_is_reverified_after_enumeration(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    sub = tmp_path / "sub"
    sub.mkdir()
    handle = fs._open_directory_handle(str(sub), "test")
    try:
        enumerated = fs._file_id(handle, str(sub))
    finally:
        fs._close_handle(handle)
    monkeypatch.setattr(
        fs, "_file_id",
        lambda handle, path: (enumerated[0], b"\xff" * 16),
    )
    with pytest.raises(CaptureError, match="no longer resolves"):
        fs._verify_directory_name(str(sub), "sub", enumerated)


def test_directory_name_recheck_detects_a_reparse_point(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    sub = tmp_path / "sub"
    sub.mkdir()
    identity = (1, b"\x02" * 16)
    monkeypatch.setattr(fs, "_attribute_tag", lambda handle, path: (0x410, 0xA0000003))
    monkeypatch.setattr(fs, "_file_id", lambda handle, path: identity)
    with pytest.raises(CaptureError, match="reparse point was set on directory"):
        fs._verify_directory_name(str(sub), "sub", identity)


def test_directory_change_during_enumeration_is_a_coverage_gap(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "a.txt").write_bytes(b"a")
    original = fs._enumerate_directory

    def touching(handle: int, label: str) -> list[object]:
        records = original(handle, label)
        if _same_location(label, sub):
            os.utime(sub, ns=(1_000_000_000, 5_000_000_000))
        return records

    monkeypatch.setattr(fs, "_enumerate_directory", touching)
    result = _capture_root(tmp_path)
    entries = {entry["p"]: entry for entry in result.manifest["entries"]}
    assert entries["sub"]["t"] == "d"
    assert entries["sub"]["obs"] == "io_error"
    assert any(issue.path == "sub" and issue.kind == "unstable" for issue in result.issues)


def test_injected_root_instability_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    (tmp_path / "a.txt").write_bytes(b"a")
    original = fs._scan_directory

    def signal(handle, path, parts, scope, matcher):
        entries, issues, ignored, unstable = original(handle, path, parts, scope, matcher)
        return entries, issues, ignored, unstable or not parts

    monkeypatch.setattr(fs, "_scan_directory", signal)
    with pytest.raises(CaptureError, match="workspace root changed while it was being enumerated"):
        _capture_root(tmp_path)


def test_injected_subdirectory_instability_is_recorded_as_gap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "keep.txt").write_bytes(b"keep")
    original = fs._scan_directory

    def signal(handle, path, parts, scope, matcher):
        entries, issues, ignored, unstable = original(handle, path, parts, scope, matcher)
        return entries, issues, ignored, unstable or parts == ("sub",)

    monkeypatch.setattr(fs, "_scan_directory", signal)
    result = _capture_root(tmp_path)
    entries = {entry["p"]: entry for entry in result.manifest["entries"]}
    assert entries["sub"] == {"p": "sub", "t": "d", "obs": "io_error"}
    assert "sub/keep.txt" in entries
    assert any(issue.path == "sub" and issue.kind == "unstable" for issue in result.issues)


def test_injected_non_pruned_ignored_parent_instability_is_preserved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "keep.txt").write_bytes(b"keep")
    original = fs._scan_directory

    def signal(handle, path, parts, scope, matcher):
        entries, issues, ignored, unstable = original(handle, path, parts, scope, matcher)
        return entries, issues, ignored, unstable or parts == ("sub",)

    monkeypatch.setattr(fs, "_scan_directory", signal)
    result = _capture_root(tmp_path, ignore=["sub"])
    entries = {entry["p"]: entry for entry in result.manifest["entries"]}
    assert "sub" not in entries
    assert "sub/keep.txt" in entries
    assert result.ignored_path_count == 1
    assert any(issue.path == "sub" and issue.kind == "unstable" for issue in result.issues)


def test_pruned_ignored_subtree_keeps_exclusion_count_without_stability_issue(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    (tmp_path / "keep.txt").write_bytes(b"keep")
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "nested.txt").write_bytes(b"nested")
    original = fs._scan_directory
    scanned_parts: list[tuple[str, ...]] = []

    def signal(handle, path, parts, scope, matcher):
        scanned_parts.append(parts)
        return original(handle, path, parts, scope, matcher)

    monkeypatch.setattr(fs, "_scan_directory", signal)
    result = _capture_root(tmp_path, ignore=["sub/"])
    assert [entry["p"] for entry in result.manifest["entries"]] == ["keep.txt"]
    assert result.ignored_path_count == 2
    assert result.issues == ()
    assert all(parts[:1] != ("sub",) for parts in scanned_parts)
    assert any("not stability-checked" in note for note in result.limitations)


def test_opening_a_missing_child_fails_closed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    real = fs._kernel()
    monkeypatch.setattr(fs, "_kernel", lambda: _FaultyKernel(real, "open_missing"))
    with pytest.raises(CaptureError, match="disappeared"):
        fs._open_child(str(tmp_path / "gone"), "gone", fs._ATTRIBUTE_ACCESS)


def test_opening_a_child_without_permission_is_a_coverage_gap(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    real = fs._kernel()
    monkeypatch.setattr(fs, "_kernel", lambda: _FaultyKernel(real, "open_denied"))
    with pytest.raises(fs._Unreadable) as excinfo:
        fs._open_child(str(tmp_path / "locked"), "locked", fs._ATTRIBUTE_ACCESS)
    assert excinfo.value.observation == "denied"


def test_child_paths_never_add_a_second_verbatim_prefix(tmp_path: Path) -> None:
    assert fs._child_path("\\\\?\\C:\\ws", "a.txt") == "\\\\?\\C:\\ws\\a.txt"
    with pytest.raises(CaptureError, match="not a verbatim path"):
        fs._child_path("C:\\ws", "a.txt")
    for name in ("a:b", "a\\b", "a/b"):
        with pytest.raises(CaptureError, match="single path component"):
            fs._child_path("\\\\?\\C:\\ws", name)


def test_reparse_data_is_read_from_the_opened_handle(tmp_path: Path) -> None:
    """FSCTL plumbing is exercised on a real reparse point (a junction).

    A real symlink cannot be created here (1314), so this does not test link
    target decoding; it shows the handle-based read path itself works.
    """
    target = tmp_path / "target"
    target.mkdir()
    junction = tmp_path / "jnk"
    _make_junction(junction, target)
    handle = fs._open_child(str(junction), "jnk", fs._ATTRIBUTE_ACCESS)
    try:
        attributes, tag = fs._attribute_tag(handle, str(junction))
        data = fs._reparse_data(handle, str(junction))
    finally:
        fs._close_handle(handle)
    assert attributes & fs._REPARSE_POINT
    assert tag == fs._IO_REPARSE_TAG_MOUNT_POINT
    assert int.from_bytes(data[0:4], "little") == fs._IO_REPARSE_TAG_MOUNT_POINT


def test_reparse_point_set_on_an_enumerated_directory_is_detected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A junction set on a child directory mid-scan fails the capture closed."""
    sub = tmp_path / "sub"  # SET_REPARSE_POINT requires a physically empty directory
    sub.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "marker.txt").write_bytes(b"OUTSIDE")
    original = fs._enumerate_directory

    def convert(handle: int, label: str) -> list[object]:
        records = original(handle, label)
        if _same_location(label, sub):
            ok, error = _set_junction(sub, outside)
            assert ok, f"cannot set a junction on the enumerated test directory (WinError {error})"
        return records

    monkeypatch.setattr(fs, "_enumerate_directory", convert)
    try:
        with pytest.raises(CaptureError, match="reparse point"):
            _capture_root(tmp_path)
    finally:
        if os.lstat(sub).st_file_attributes & fs._REPARSE_POINT:
            _clear_junction(sub)


def test_object_that_disappears_after_enumeration_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D2: an enumerated object that is gone when opened is an identity contradiction."""
    (tmp_path / "a.txt").write_bytes(b"a")
    real = fs._kernel()

    class Vanishing:
        def __getattr__(self, name: str) -> object:
            return getattr(real, name)

        def CreateFileW(self, path: object, access: int, share: int, security: object,
                        disposition: int, flags: int, template: object) -> int:
            # Files are now opened for reading as well as for attributes, so the
            # fake must refuse both masks to keep exercising the same rule.
            if str(path).endswith("a.txt") and access in {
                fs._ATTRIBUTE_ACCESS,
                fs._FILE_READ_ACCESS | fs._ATTRIBUTE_ACCESS,
            }:
                ctypes.set_last_error(2)
                return _INVALID_HANDLE_VALUE
            return real.CreateFileW(path, access, share, security, disposition, flags, template)

    monkeypatch.setattr(fs, "_kernel", lambda: Vanishing())
    with pytest.raises(CaptureError, match="disappeared"):
        _capture_root(tmp_path)


def test_ignored_directory_that_cannot_be_enumerated_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A descended ignored directory has no entry to carry a gap for its children."""
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "keep.txt").write_bytes(b"keep")
    original = fs._enumerate_directory

    def deny(handle: int, label: str) -> list[object]:
        if _same_location(label, sub):
            raise fs._Unreadable("denied", "simulated Windows access denied")
        return original(handle, label)

    monkeypatch.setattr(fs, "_enumerate_directory", deny)
    with pytest.raises(CaptureError, match=r"ignored directory sub.*missing from the manifest"):
        _capture_root(tmp_path, ignore=["sub"])


def test_ignored_directory_that_cannot_be_opened_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A descended ignored directory that cannot be opened hides its children the same way."""
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "keep.txt").write_bytes(b"keep")
    original = fs._open_child

    def deny(path: str, label: str, access: int) -> int:
        if label == "sub":
            raise fs._Unreadable("denied", "simulated Windows access denied")
        return original(path, label, access)

    monkeypatch.setattr(fs, "_open_child", deny)
    with pytest.raises(CaptureError, match=r"ignored directory sub.*missing from the manifest"):
        _capture_root(tmp_path, ignore=["sub"])


def _inside(root: Path, candidate: object) -> bool:
    """True when a path (possibly verbatim) lies at or under ``root``."""
    try:
        value = os.fspath(candidate)
    except TypeError:
        return False
    if not isinstance(value, str):
        return False
    if value.startswith("\\\\?\\"):
        value = value[4:]
    value = os.path.normcase(os.path.normpath(value))
    root_text = os.path.normcase(os.path.normpath(str(root)))
    return value == root_text or value.startswith(root_text + os.sep)


def test_pruned_ignored_subtree_is_counted_through_handle_enumeration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A pruned subtree produces no manifest entries, but is counted from handles."""
    (tmp_path / "keep.txt").write_bytes(b"keep")
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "a.txt").write_bytes(b"a")
    (sub / "nested").mkdir()
    (sub / "nested" / "x.js").write_bytes(b"x")
    enumerated: list[str] = []
    original = fs._enumerate_directory

    def spy(handle: int, label: str) -> list[object]:
        enumerated.append(label)
        return original(handle, label)

    monkeypatch.setattr(fs, "_enumerate_directory", spy)
    result = _capture_root(tmp_path, ignore=["sub/"])
    assert any(_same_location(label, sub) for label in enumerated)
    assert any(_same_location(label, sub / "nested") for label in enumerated)
    assert [entry["p"] for entry in result.manifest["entries"]] == ["keep.txt"]
    assert result.ignored_path_count == 4


def test_ignored_counting_never_uses_path_scanning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """S3: the ignored count must not fall back to os.scandir, os.lstat or ismount."""
    (tmp_path / "keep.txt").write_bytes(b"keep")
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "a.txt").write_bytes(b"a")
    (sub / "deep").mkdir()
    (sub / "deep" / "b.txt").write_bytes(b"b")
    used: list[str] = []

    def guard(name: str, original: object):
        def checked(target: object, *args: object, **kwargs: object) -> object:
            if _inside(tmp_path, target):
                used.append(name)
                raise AssertionError(f"{name} was used for a path inside the workspace")
            return original(target, *args, **kwargs)
        return checked

    monkeypatch.setattr(fs.os, "scandir", guard("os.scandir", os.scandir))
    monkeypatch.setattr(fs.os, "lstat", guard("os.lstat", os.lstat))
    monkeypatch.setattr(fs.os.path, "ismount", guard("os.path.ismount", os.path.ismount))
    result = _capture_root(tmp_path, ignore=["sub/"])
    assert used == []
    assert result.ignored_path_count == 4
    assert [entry["p"] for entry in result.manifest["entries"]] == ["keep.txt"]


def test_ignored_count_matches_the_tree_walk(tmp_path: Path) -> None:
    """S3: the counted descendants equal an independent walk of the pruned subtree.

    Scope limit: ``os.walk`` follows junctions on Windows, so this oracle is only
    valid for a tree without reparse points, which is what this test builds. It
    must not be reused for trees that may contain junctions.
    """
    (tmp_path / "keep.txt").write_bytes(b"keep")
    ignored = tmp_path / "ignored"
    ignored.mkdir()
    (ignored / "a.txt").write_bytes(b"a")
    (ignored / "empty").mkdir()
    nested = ignored / "nested"
    nested.mkdir()
    (nested / "b.bin").write_bytes(b"b" * 10)
    (nested / "deeper").mkdir()
    (nested / "deeper" / "c.txt").write_bytes(b"c")
    expected_descendants = sum(len(files) + len(dirs) for _, dirs, files in os.walk(ignored))
    result = _capture_root(tmp_path, ignore=["ignored/"])
    assert result.ignored_path_count == 1 + expected_descendants
    assert [entry["p"] for entry in result.manifest["entries"]] == ["keep.txt"]


def test_junction_inside_a_pruned_subtree_is_counted_but_not_followed(tmp_path: Path) -> None:
    """S3: a junction is one counted entry; its target is not counted through it."""
    target = tmp_path / "target"
    target.mkdir()
    (target / "inside.txt").write_bytes(b"inside")
    (tmp_path / "keep.txt").write_bytes(b"keep")
    ignored = tmp_path / "ignored"
    ignored.mkdir()
    (ignored / "file.txt").write_bytes(b"f")
    junction = ignored / "junction"
    _make_junction(junction, target)

    result = _capture_root(tmp_path, ignore=["ignored/"])
    assert result.ignored_path_count == 3     # ignored itself + file.txt + junction
    entries = [entry["p"] for entry in result.manifest["entries"]]
    assert entries == ["keep.txt", "target", "target/inside.txt"]
    assert "ignored" not in entries


def test_pruned_subtree_that_disappears_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """S3: the subtree that must be counted cannot be allowed to vanish silently."""
    (tmp_path / "keep.txt").write_bytes(b"keep")
    ignored = tmp_path / "ignored"
    ignored.mkdir()
    (ignored / "a.txt").write_bytes(b"a")
    real = fs._kernel()

    class Vanishing:
        def __getattr__(self, name: str) -> object:
            return getattr(real, name)

        def CreateFileW(self, path: object, access: int, share: int, security: object,
                        disposition: int, flags: int, template: object) -> int:
            if str(path).endswith("\\ignored"):
                ctypes.set_last_error(2)
                return _INVALID_HANDLE_VALUE
            return real.CreateFileW(path, access, share, security, disposition, flags, template)

    monkeypatch.setattr(fs, "_kernel", lambda: Vanishing())
    with pytest.raises(CaptureError, match="disappeared"):
        _capture_root(tmp_path, ignore=["ignored/"])


def test_pruned_subtree_that_cannot_be_enumerated_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """S3: a refused enumeration of the subtree must fail the capture, not shorten the count."""
    (tmp_path / "keep.txt").write_bytes(b"keep")
    ignored = tmp_path / "ignored"
    ignored.mkdir()
    (ignored / "a.txt").write_bytes(b"a")
    original = fs._enumerate_directory

    def deny(handle: int, label: str) -> list[object]:
        if _same_location(label, ignored):
            raise fs._Unreadable("denied", "simulated Windows access denied")
        return original(handle, label)

    monkeypatch.setattr(fs, "_enumerate_directory", deny)
    with pytest.raises(CaptureError, match="cannot count ignored paths"):
        _capture_root(tmp_path, ignore=["ignored/"])


def test_pruned_subtree_identity_mismatch_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """S3: the counted subtree must be the object the parent enumeration reported."""
    (tmp_path / "keep.txt").write_bytes(b"keep")
    ignored = tmp_path / "ignored"
    ignored.mkdir()
    (ignored / "a.txt").write_bytes(b"a")
    original = fs._file_id

    def drifting(handle: int, path: str) -> tuple[int, bytes]:
        if _same_location(path, ignored):
            return (11, b"\xff" * 16)
        return original(handle, path)

    monkeypatch.setattr(fs, "_file_id", drifting)
    with pytest.raises(CaptureError, match="identity mismatch"):
        _capture_root(tmp_path, ignore=["ignored/"])


def test_ignored_files_are_never_opened_or_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """S3: counting opens directories only; ignored files are neither opened nor read."""
    (tmp_path / "keep.txt").write_bytes(b"keep")
    ignored = tmp_path / "ignored"
    ignored.mkdir()
    (ignored / "secret.bin").write_bytes(b"secret")
    (ignored / "nested").mkdir()
    (ignored / "nested" / "more.bin").write_bytes(b"more")
    opened: list[tuple[str, int]] = []
    read_labels: list[str] = []
    original_open = fs._open_child
    original_read = fs._read_bytes

    def open_spy(path: str, label: str, access: int) -> int:
        opened.append((os.fspath(path), access))
        return original_open(path, label, access)

    def read_spy(handle: int, buffer: object, wanted: int, label: str) -> int:
        read_labels.append(label)
        return original_read(handle, buffer, wanted, label)

    monkeypatch.setattr(fs, "_open_child", open_spy)
    monkeypatch.setattr(fs, "_read_bytes", read_spy)
    result = _capture_root(tmp_path, ignore=["ignored/"])
    assert result.ignored_path_count == 4
    ignored_opens = [access for path, access in opened if _inside(ignored, path)]
    assert ignored_opens == [fs._DIRECTORY_LIST_ACCESS | fs._ATTRIBUTE_ACCESS,
                             fs._DIRECTORY_LIST_ACCESS | fs._ATTRIBUTE_ACCESS]
    assert not any(_inside(ignored, label) for label in read_labels)


def test_ignored_subtree_content_does_not_change_root_hash(tmp_path: Path) -> None:
    """S3: ignored content stays out of the projection while the count follows it."""
    (tmp_path / "keep.txt").write_bytes(b"keep")
    ignored = tmp_path / "ignored"
    ignored.mkdir()
    (ignored / "a.bin").write_bytes(b"a")
    first = _capture_root(tmp_path, ignore=["ignored/"])
    (ignored / "added.bin").write_bytes(b"added")
    (ignored / "nested").mkdir()
    second = _capture_root(tmp_path, ignore=["ignored/"])
    assert first.manifest["root_hash"] == second.manifest["root_hash"]
    assert first.manifest["entries"] == second.manifest["entries"]
    assert first.ignored_path_count == 2      # ignored itself + a.bin
    assert second.ignored_path_count == 4     # ignored + a.bin + added.bin + nested


def test_nested_failure_inside_a_pruned_subtree_fails_closed_and_releases_handles(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """S3 P1-1: a failure below the pruned root must unwind the recursion and close every handle."""
    (tmp_path / "keep.txt").write_bytes(b"keep")
    ignored = tmp_path / "ignored"
    ignored.mkdir()
    nested = ignored / "nested"
    nested.mkdir()
    (nested / "a.txt").write_bytes(b"a")
    original = fs._enumerate_directory

    def deny(handle: int, label: str) -> list[object]:
        if _same_location(label, nested):
            raise fs._Unreadable("denied", "simulated Windows access denied")
        return original(handle, label)

    monkeypatch.setattr(fs, "_enumerate_directory", deny)
    with pytest.raises(CaptureError, match="cannot count ignored paths under ignored/nested"):
        _capture_root(tmp_path, ignore=["ignored/"])

    # This assertion relies on the capture's own handles: they are opened without
    # FILE_SHARE_DELETE (a shared-mode property of the source, not of this test),
    # so Windows refuses to rename the directory while any of them is still open.
    # A short bounded retry absorbs transient handles held by other processes and
    # still fails if a handle leaked from the capture.
    _rename_with_retry(nested, ignored / "nested-renamed")
    _rename_with_retry(ignored, tmp_path / "ignored-renamed")
    assert (tmp_path / "ignored-renamed" / "nested-renamed" / "a.txt").is_file()


def test_pruned_directory_that_is_a_junction_is_counted_once_and_not_followed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """S3 P1-2: a junction matching a subtree pattern is counted, never opened for counting."""
    target = tmp_path / "target"
    target.mkdir()
    (target / "inside.txt").write_bytes(b"inside")
    (tmp_path / "keep.txt").write_bytes(b"keep")
    junction = tmp_path / "sub"
    _make_junction(junction, target)
    counted: list[str] = []
    original_count = fs._count_ignored_subtree

    def spy(path: str, relative: str, record: object, serial: int) -> int:
        counted.append(relative)
        return original_count(path, relative, record, serial)

    monkeypatch.setattr(fs, "_count_ignored_subtree", spy)
    try:
        result = _capture_root(tmp_path, ignore=["sub/"])
    finally:
        # Remove the link itself so the temporary-tree cleanup cannot walk into
        # the target through the reparse point.
        if os.path.lexists(junction):
            os.rmdir(junction)
    assert counted == [], "a pruned junction must not enter the counting function"
    assert result.ignored_path_count == 1      # the junction itself only
    assert [entry["p"] for entry in result.manifest["entries"]] == [
        "keep.txt", "target", "target/inside.txt",
    ]
    assert not result.issues


def test_empty_pruned_directory_counts_only_itself(tmp_path: Path) -> None:
    """S3 P2: an empty pruned directory adds exactly one to the count."""
    (tmp_path / "keep.txt").write_bytes(b"keep")
    (tmp_path / "empty").mkdir()
    result = _capture_root(tmp_path, ignore=["empty/"])
    assert result.ignored_path_count == 1
    assert [entry["p"] for entry in result.manifest["entries"]] == ["keep.txt"]


def test_file_matching_a_subtree_pattern_is_counted_once_without_recursion(
    tmp_path: Path,
) -> None:
    """S3 P2: `sub/` matching a plain file counts it once; only directories are descended."""
    (tmp_path / "sub").write_bytes(b"submatched")
    (tmp_path / "keep.txt").write_bytes(b"keep")
    result = _capture_root(tmp_path, ignore=["sub/"])
    assert result.ignored_path_count == 1
    assert [entry["p"] for entry in result.manifest["entries"]] == ["keep.txt"]


def test_ignored_file_outside_a_pruned_subtree_is_never_opened_or_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """S3 P2: an ignored file is counted from its parent entry, never opened or read."""
    ignored_file = tmp_path / "secret.log"
    ignored_file.write_bytes(b"secret")
    keep = tmp_path / "keep.txt"
    keep.write_bytes(b"keep")
    opened: list[str] = []
    read_labels: list[str] = []
    original_open = fs._open_child
    original_read = fs._read_bytes

    def open_spy(path: str, label: str, access: int) -> int:
        opened.append(os.fspath(path))
        return original_open(path, label, access)

    def read_spy(handle: int, buffer: object, wanted: int, label: str) -> int:
        read_labels.append(label)
        return original_read(handle, buffer, wanted, label)

    monkeypatch.setattr(fs, "_open_child", open_spy)
    monkeypatch.setattr(fs, "_read_bytes", read_spy)
    result = _capture_root(tmp_path, ignore=["*.log"])
    assert result.ignored_path_count == 1
    assert [entry["p"] for entry in result.manifest["entries"]] == ["keep.txt"]
    # Positive control: the captured file is observed by both spies, so the
    # negative assertions below cannot pass on an inert spy.
    assert any(_same_location(path, keep) for path in opened)
    assert any(_same_location(label, keep) for label in read_labels)
    # Negative: the ignored file is neither opened nor read for content.
    assert not any(_same_location(path, ignored_file) for path in opened)
    assert not any(_same_location(label, ignored_file) for label in read_labels)


def test_limitations_disclose_the_ignored_count_boundaries(tmp_path: Path) -> None:
    """S3 P2-2: the declared limits of ignored_path_count must stay in the limitations text."""
    (tmp_path / "keep.txt").write_bytes(b"keep")
    result = _capture_root(tmp_path, ignore=["nothing/"])
    text = " ".join(result.limitations)
    assert "no ignored file is opened or read for content" in text
    assert "not covered by root_hash" in text
    assert "not stability-checked" in text
    assert "declared exclusion count, not integrity evidence" in text


def test_denial_inside_an_ignored_subtree_is_still_a_coverage_gap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D2 denial classification survives inside a descended ignored directory."""
    sub = tmp_path / "sub"
    sub.mkdir()
    blocked = sub / "blocked"
    blocked.mkdir()
    (sub / "keep.txt").write_bytes(b"keep")
    original = fs._enumerate_directory

    def deny(handle: int, label: str) -> list[object]:
        if _same_location(label, blocked):
            raise fs._Unreadable("denied", "simulated Windows access denied")
        return original(handle, label)

    monkeypatch.setattr(fs, "_enumerate_directory", deny)
    result = _capture_root(tmp_path, ignore=["sub"])
    entries = {entry["p"]: entry for entry in result.manifest["entries"]}
    assert entries["sub/keep.txt"]["h"]
    assert entries["sub/blocked"] == {"p": "sub/blocked", "t": "d", "obs": "denied"}
    assert result.ignored_path_count == 1
    assert any(issue.path == "sub/blocked" and issue.kind == "denied" for issue in result.issues)


# --- P0-2 slice 2: content read bound to the verified file handle -----------


def _handle_value(handle: object) -> object:
    """Handles arrive as ``c_void_p`` from the scan and as plain ints from CreateFileW."""
    return handle.value if isinstance(handle, ctypes.c_void_p) else handle


def _set_received(received: object, value: int) -> None:
    """Write through the ``LPWORD`` the scan passed to ReadFile."""
    ctypes.cast(received, ctypes.POINTER(ctypes.c_uint32)).contents.value = value


def _received_value(received: object) -> int:
    """Read the byte count the real ReadFile wrote through the ``LPWORD``."""
    return ctypes.cast(received, ctypes.POINTER(ctypes.c_uint32)).contents.value


class _FileReadFake:
    """A kernel32 proxy whose faults fire only on handles opened for one file.

    Handles are recognised by the name they were opened with, so a hook never
    fires for the directory handles the scan also holds. The parent directory's
    handle is held throughout the scan and cannot reuse the file handle number.
    """

    def __init__(self, real: object, suffix: str) -> None:
        self._real = real
        self._suffix = suffix
        self._handles: set[int] = set()
        self._calls = {"size": 0, "basic": 0, "attributes": 0, "file_id": 0, "read": 0}
        self.size_hook: object = None
        self.basic_hook: object = None
        self.attribute_hook: object = None
        self.identity_hook: object = None
        self.read_hook: object = None

    def __getattr__(self, name: str) -> object:
        return getattr(self._real, name)

    def _target(self, handle: object) -> bool:
        return _handle_value(handle) in self._handles

    def CreateFileW(self, path: object, access: int, share: int, security: object,
                    disposition: int, flags: int, template: object) -> int:
        handle = self._real.CreateFileW(path, access, share, security, disposition, flags, template)
        if handle not in (None, _INVALID_HANDLE_VALUE) and str(path).endswith(self._suffix):
            self._handles.add(handle)
        return handle

    def GetFileInformationByHandleEx(self, handle: object, info_class: int,
                                     buffer: object, size: int) -> int:
        ok = self._real.GetFileInformationByHandleEx(handle, info_class, buffer, size)
        if not ok or not self._target(handle):
            return ok
        if info_class == fs._FILE_STANDARD_INFO_CLASS and self.size_hook is not None:
            self._calls["size"] += 1
            info = ctypes.cast(buffer, ctypes.POINTER(fs._FileStandardInfo)).contents
            self.size_hook(self._calls["size"], info)
        elif info_class == fs._FILE_BASIC_INFO_CLASS and self.basic_hook is not None:
            self._calls["basic"] += 1
            basic = ctypes.cast(buffer, ctypes.POINTER(fs._FileBasicInfo)).contents
            self.basic_hook(self._calls["basic"], basic)
        elif info_class == fs._FILE_ATTRIBUTE_TAG_INFO_CLASS and self.attribute_hook is not None:
            self._calls["attributes"] += 1
            info = ctypes.cast(buffer, ctypes.POINTER(fs._FileAttributeTagInfo)).contents
            self.attribute_hook(self._calls["attributes"], info)
        elif info_class == fs._FILE_ID_INFO_CLASS and self.identity_hook is not None:
            self._calls["file_id"] += 1
            info = ctypes.cast(buffer, ctypes.POINTER(fs._FileIdInfo)).contents
            self.identity_hook(self._calls["file_id"], info)
        return ok

    def ReadFile(self, handle: object, buffer: object, wanted: int,
                 received: object, overlapped: object) -> int:
        if self.read_hook is None or not self._target(handle):
            return self._real.ReadFile(handle, buffer, wanted, received, overlapped)
        self._calls["read"] += 1
        return self.read_hook(self._calls["read"], handle, buffer, wanted, received)

    @property
    def calls(self) -> dict[str, int]:
        return dict(self._calls)


def _install_file_fake(monkeypatch: pytest.MonkeyPatch, suffix: str) -> _FileReadFake:
    real = fs._kernel()
    fake = _FileReadFake(real, suffix)
    monkeypatch.setattr(fs, "_kernel", lambda: fake)
    return fake


def _only_file_entry(result: object) -> dict:
    entries = result.manifest["entries"]
    assert len(entries) == 1
    return entries[0]


def test_file_content_never_reopens_the_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """S2.3: hashing a regular file must not go back to the name for os.stat, os.lstat or open.

    The guard fires only for this file, so unrelated callers (the test runner's own
    capture machinery) keep working while the capture runs.
    """
    import builtins

    child = tmp_path / "data.bin"
    content = b"a\r\n\x00b\n"
    child.write_bytes(content)
    forbidden: list[str] = []

    def guard(name: str, original: object):
        def checked(target: object, *args: object, **kwargs: object) -> object:
            try:
                text = os.fspath(target)
            except TypeError:
                text = None
            if text is not None and isinstance(text, str) and _same_location(text, child):
                forbidden.append(name)
                raise AssertionError(f"{name} was used to reach the file by name")
            return original(target, *args, **kwargs)
        return checked

    monkeypatch.setattr(fs.os, "stat", guard("os.stat", os.stat))
    monkeypatch.setattr(fs.os, "lstat", guard("os.lstat", os.lstat))
    monkeypatch.setattr(Path, "open", guard("Path.open", Path.open))
    monkeypatch.setattr(builtins, "open", guard("builtins.open", builtins.open))
    result = _capture_root(tmp_path)
    assert forbidden == []
    entry = _only_file_entry(result)
    assert entry == {
        "p": "data.bin", "t": "f", "s": len(content),
        "h": "sha256:" + hashlib.sha256(content).hexdigest(),
    }


def test_regular_file_is_opened_for_reading_and_attributes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """S2.3: the content read uses FILE_READ_DATA on the handle that is verified."""
    child = tmp_path / "data.bin"
    child.write_bytes(b"payload")
    access_used: list[int] = []
    original = fs._open_child

    def spy(path: str, label: str, access: int) -> int:
        if _same_location(path, child):
            access_used.append(access)
        return original(path, label, access)

    monkeypatch.setattr(fs, "_open_child", spy)
    result = _capture_root(tmp_path)
    assert access_used == [fs._FILE_READ_ACCESS | fs._ATTRIBUTE_ACCESS]
    assert "h" in _only_file_entry(result)


def test_chunked_reads_are_concatenated_into_the_full_hash(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """S2.2: many small full reads are concatenated; each one returns what it asked for."""
    content = b"0123456789"
    (tmp_path / "data.bin").write_bytes(content)
    fake = _install_file_fake(monkeypatch, "data.bin")
    real_read = fake._real.ReadFile
    pairs: list[tuple[int, int]] = []

    def small_requests(call_index: int, handle: object, buffer: object,
                       wanted: int, received: object) -> int:
        # A request of 3 bytes that returns 3 bytes is a full read, not a short
        # one: this test covers chunking and concatenation only. The genuine
        # short read is covered by the truncation test below.
        ok = real_read(handle, buffer, min(wanted, 3), received, None)
        pairs.append((min(wanted, 3), _received_value(received)))
        return ok

    fake.read_hook = small_requests
    result = _capture_root(tmp_path)
    entry = _only_file_entry(result)
    assert entry["s"] == len(content)
    assert entry["h"] == "sha256:" + hashlib.sha256(content).hexdigest()
    assert len(pairs) >= 4
    assert all(request == returned for request, returned in pairs)
    assert result.issues == ()


def test_genuine_positive_short_read_continues_and_is_caught(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """S2.2: a request for 10 bytes answered with 6 is a real short read.

    A stable file cannot produce one: the only ways to get fewer bytes than
    requested are a request past the end of the file or a concurrent
    truncation. This test performs the second one through a separate writer,
    then checks that the scan keeps reading, notices the missing bytes and
    produces a gap instead of a hash over 6 of 10 bytes.
    """
    target = tmp_path / "data.bin"
    content = b"0123456789"
    target.write_bytes(content)
    fake = _install_file_fake(monkeypatch, "data.bin")
    real_read = fake._real.ReadFile
    pairs: list[tuple[int, int]] = []

    def truncate_then_read(call_index: int, handle: object, buffer: object,
                           wanted: int, received: object) -> int:
        if call_index == 1:
            os.truncate(target, 6)      # a second writer shrinks the file
        ok = real_read(handle, buffer, wanted, received, None)
        pairs.append((wanted, _received_value(received)))
        return ok

    fake.read_hook = truncate_then_read
    result = _capture_root(tmp_path)
    entry = _only_file_entry(result)
    assert pairs[0] == (10, 6), "the first read must be short in the positive sense"
    assert len(pairs) >= 2, "the scan must keep reading after a positive short read"
    assert entry["obs"] == "io_error"
    assert entry["s"] == len(content)
    assert "h" not in entry
    assert result.issues[0].kind == "unstable"
    assert "ended after 6 of 10 bytes" in result.issues[0].detail


def test_early_end_of_file_is_unstable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """S2.2: zero bytes before the expected size is a gap with no hash."""
    content = b"0123456789"
    (tmp_path / "data.bin").write_bytes(content)
    fake = _install_file_fake(monkeypatch, "data.bin")
    real_read = fake._real.ReadFile

    def ends_early(call_index: int, handle: object, buffer: object,
                   wanted: int, received: object) -> int:
        if call_index > 1:
            _set_received(received, 0)
            return 1
        return real_read(handle, buffer, min(wanted, 4), received, None)

    fake.read_hook = ends_early
    result = _capture_root(tmp_path)
    entry = _only_file_entry(result)
    assert entry["obs"] == "io_error"
    assert entry["s"] == len(content)   # the enumeration size is what remains
    assert "h" not in entry
    assert result.issues[0].kind == "unstable"
    assert "ended after 4 of 10 bytes" in result.issues[0].detail


@pytest.mark.parametrize(("winerror", "observation"), [(5, "denied"), (32, "denied"), (1, "io_error")])
def test_read_errors_are_reported_as_coverage_gaps(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, winerror: int, observation: str,
) -> None:
    """S2.3: read failures keep their own class and never yield a hash."""
    (tmp_path / "data.bin").write_bytes(b"payload")
    fake = _install_file_fake(monkeypatch, "data.bin")

    def fails(call_index: int, handle: object, buffer: object,
              wanted: int, received: object) -> int:
        ctypes.set_last_error(winerror)
        _set_received(received, 0)
        return 0

    fake.read_hook = fails
    result = _capture_root(tmp_path)
    entry = _only_file_entry(result)
    assert entry["obs"] == observation
    assert "h" not in entry
    assert result.issues[0].kind == observation
    assert f"winerror={winerror}" in result.issues[0].detail


@pytest.mark.parametrize("winerror", [2, 3])
def test_file_that_disappears_during_the_read_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, winerror: int,
) -> None:
    """S2.3: a held handle cannot report the object as gone; that is a contradiction."""
    (tmp_path / "data.bin").write_bytes(b"payload")
    fake = _install_file_fake(monkeypatch, "data.bin")

    def gone(call_index: int, handle: object, buffer: object,
             wanted: int, received: object) -> int:
        ctypes.set_last_error(winerror)
        _set_received(received, 0)
        return 0

    fake.read_hook = gone
    with pytest.raises(CaptureError, match="disappeared"):
        _capture_root(tmp_path)


def test_size_growth_after_the_read_is_unstable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A file that grew after the content was read has no trustworthy hash."""
    content = b"0123456789"
    (tmp_path / "data.bin").write_bytes(content)
    fake = _install_file_fake(monkeypatch, "data.bin")

    def grows(call_index: int, info: object) -> None:
        if call_index > 1:
            info.EndOfFile += 6

    fake.size_hook = grows
    result = _capture_root(tmp_path)
    entry = _only_file_entry(result)
    assert entry["obs"] == "io_error"
    assert "h" not in entry
    assert result.issues[0].kind == "unstable"
    assert "size changed" in result.issues[0].detail


def test_handle_size_disagreeing_with_the_enumeration_is_unstable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """S2.1: the enumeration size, the pre-read size and the post-read size must agree."""
    content = b"0123456789"
    (tmp_path / "data.bin").write_bytes(content)
    fake = _install_file_fake(monkeypatch, "data.bin")

    def already_different(call_index: int, info: object) -> None:
        if call_index == 1:
            info.EndOfFile += 1

    fake.size_hook = already_different
    result = _capture_root(tmp_path)
    entry = _only_file_entry(result)
    assert entry["obs"] == "io_error"
    assert "h" not in entry
    assert result.issues[0].kind == "unstable"
    assert "between enumeration and read" in result.issues[0].detail


@pytest.mark.parametrize(
    ("drift_at", "match"),
    [(2, "no longer reports the identity"), (3, "identity changed while")],
)
def test_identity_contradiction_during_the_read_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, drift_at: int, match: str,
) -> None:
    """S2.3: identity drift is a contradiction, never downgraded to a coverage gap."""
    (tmp_path / "data.bin").write_bytes(b"payload")
    fake = _install_file_fake(monkeypatch, "data.bin")

    def drifts(call_index: int, info: object) -> None:
        if call_index == drift_at:
            info.file_id[0] ^= 0xFF

    fake.identity_hook = drifts
    with pytest.raises(CaptureError, match=match):
        _capture_root(tmp_path)


def test_reparse_point_set_during_the_read_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A reparse point appearing during the read changes the object's kind."""
    (tmp_path / "data.bin").write_bytes(b"payload")
    fake = _install_file_fake(monkeypatch, "data.bin")

    def becomes_link(call_index: int, info: object) -> None:
        if call_index > 2:
            info.file_attributes |= fs._REPARSE_POINT
            info.reparse_tag = 0xA000000C

    fake.attribute_hook = becomes_link
    with pytest.raises(CaptureError, match="reparse point"):
        _capture_root(tmp_path)


def test_last_access_time_change_does_not_mark_unstable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reading updates the access time, so it must not be part of the stability check."""
    content = b"payload"
    (tmp_path / "data.bin").write_bytes(content)
    fake = _install_file_fake(monkeypatch, "data.bin")

    def touches_access(call_index: int, basic: object) -> None:
        if call_index > 1:
            basic.LastAccessTime += 1000

    fake.basic_hook = touches_access
    result = _capture_root(tmp_path)
    entry = _only_file_entry(result)
    assert entry["h"] == "sha256:" + hashlib.sha256(content).hexdigest()
    assert result.issues == ()


def test_read_handle_refuses_a_concurrent_delete_open(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """S2.1: while the content handle is open, a DELETE open is refused by the system."""
    (tmp_path / "held.bin").write_bytes(b"payload")
    original = fs._read_bytes
    attempts: list[int] = []

    def probing(handle: int, buffer: object, wanted: int, label: str) -> int:
        if not attempts:
            kernel = fs._kernel()
            probe = kernel.CreateFileW(
                label, 0x00010000, fs._FILE_SHARE_READ | fs._FILE_SHARE_WRITE,
                None, fs._OPEN_EXISTING,
                fs._FILE_FLAG_BACKUP_SEMANTICS | fs._FILE_FLAG_OPEN_REPARSE_POINT, None,
            )
            if probe in (None, _INVALID_HANDLE_VALUE):
                attempts.append(ctypes.get_last_error())
            else:
                attempts.append(0)
                kernel.CloseHandle(ctypes.c_void_p(probe))
        return original(handle, buffer, wanted, label)

    monkeypatch.setattr(fs, "_read_bytes", probing)
    result = _capture_root(tmp_path)
    assert attempts == [32], "a delete open must be refused with ERROR_SHARING_VIOLATION"
    assert "h" in _only_file_entry(result)
    # Control: with no read handle held, the same DELETE open is granted.
    kernel = fs._kernel()
    verbatim = "\\\\?\\" + str(tmp_path / "held.bin")
    after = kernel.CreateFileW(
        verbatim, 0x00010000, fs._FILE_SHARE_READ | fs._FILE_SHARE_WRITE,
        None, fs._OPEN_EXISTING,
        fs._FILE_FLAG_BACKUP_SEMANTICS | fs._FILE_FLAG_OPEN_REPARSE_POINT, None,
    )
    assert after not in (None, _INVALID_HANDLE_VALUE)
    kernel.CloseHandle(ctypes.c_void_p(after))


def test_empty_file_matches_the_conformance_vector(tmp_path: Path) -> None:
    """S2.6: an empty file keeps the conformance entry and root hash."""
    (tmp_path / "a.txt").write_bytes(b"")
    scope = {
        "root_id": "ws-1", "recovery_point_id": "rp-1", "expect_empty_root": False,
        "follow_symlinks": False, "case": "sensitive", "normalize": "none",
        "ignore": [], "ignore_mode": "glob-v1",
    }
    result = fs.capture_workspace(tmp_path, scope, _capture(), _provenance())
    assert result.manifest["entries"] == [{
        "p": "a.txt", "t": "f", "s": 0,
        "h": "sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
    }]
    assert result.manifest["root_hash"] == (
        "sha256:d825b8581b129443a02380aff76ff97aec39c04186d2c3488bf882f18a22ac65"
    )


def test_stable_workspace_hashes_are_reproducible(tmp_path: Path) -> None:
    """S2.6: stable files produce the same root hash on every capture."""
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.bin").write_bytes(b"alpha")
    (tmp_path / "b.txt").write_bytes(b"beta")
    first = _capture_root(tmp_path)
    second = _capture_root(tmp_path)
    assert first.manifest["root_hash"] == second.manifest["root_hash"]
    assert not first.issues
    entries = {entry["p"]: entry for entry in first.manifest["entries"]}
    assert entries["src/a.bin"]["h"] == "sha256:" + hashlib.sha256(b"alpha").hexdigest()
    assert entries["b.txt"]["h"] == "sha256:" + hashlib.sha256(b"beta").hexdigest()


