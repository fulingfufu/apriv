from __future__ import annotations

import ctypes
import hashlib
import inspect
import os
import subprocess
from pathlib import Path

import pytest

import apriv.fs_adapter as fs
from apriv.models import CaptureError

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
    if completed.returncode != 0:
        pytest.skip(f"Windows junction creation is unavailable: {completed.stdout}{completed.stderr}")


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


def test_case_collision_detection_is_not_filesystem_dependent() -> None:
    entries = [{"p": "A.txt"}, {"p": "a.txt"}]
    with pytest.raises(CaptureError, match="collision"):
        fs._check_collisions(entries, "insensitive-preserving")


def test_directory_enumeration_denial_is_recorded(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    denied = tmp_path / "denied"
    denied.mkdir()
    original = os.scandir

    def scan(path):
        if _same_location(path, denied):
            raise PermissionError(13, "simulated Windows access denied", str(path))
        return original(path)

    monkeypatch.setattr(fs.os, "scandir", scan)
    result = _capture_root(tmp_path)
    assert result.manifest["entries"] == [{"p": "denied", "t": "d", "obs": "denied"}]
    assert result.issues[0].kind == "denied"


def test_unidentifiable_child_aborts_instead_of_dropping_it(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    child = tmp_path / "child"
    child.write_bytes(b"x")
    original = os.lstat

    def identify(path):
        if _same_location(path, child):
            raise PermissionError(13, "simulated identify failure", str(path))
        return original(path)

    monkeypatch.setattr(fs.os, "lstat", identify)
    with pytest.raises(CaptureError, match="cannot identify"):
        _capture_root(tmp_path)


def test_file_change_during_hash_is_a_coverage_gap(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    child = tmp_path / "changing.bin"
    child.write_bytes(b"before")
    original = os.lstat
    calls = 0

    def changing(path):
        nonlocal calls
        if _same_location(path, child):
            calls += 1
            if calls == 2:
                child.write_bytes(b"after!")
        return original(path)

    monkeypatch.setattr(fs.os, "lstat", changing)
    result = _capture_root(tmp_path)
    entry = result.manifest["entries"][0]
    assert entry["obs"] == "io_error"
    assert "h" not in entry
    assert result.issues[0].kind == "unstable"


def test_windows_exclusive_file_lock_is_not_silently_ignored(tmp_path: Path) -> None:
    if os.name != "nt":
        pytest.skip("Windows file-lock behavior")
    child = tmp_path / "locked.bin"
    child.write_bytes(b"locked")
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    create_file = kernel32.CreateFileW
    create_file.argtypes = [
        ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p,
        ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p,
    ]
    create_file.restype = ctypes.c_void_p
    handle = create_file(str(child), 0x80000000, 0, None, 3, 0x80, None)
    invalid = ctypes.c_void_p(-1).value
    if handle == invalid:
        pytest.skip(f"CreateFileW failed: {ctypes.get_last_error()}")
    try:
        result = _capture_root(tmp_path)
    finally:
        ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(handle))
    entry = result.manifest["entries"][0]
    assert entry["obs"] == "denied"
    assert "h" not in entry
    assert result.issues[0].kind == "denied"


def test_symlink_and_dangling_link_targets_when_permitted(tmp_path: Path) -> None:
    (tmp_path / "target.txt").write_bytes(b"target")
    try:
        os.symlink("target.txt", tmp_path / "link")
        os.symlink("missing.txt", tmp_path / "dangling")
    except (OSError, NotImplementedError) as exc:
        pytest.skip(f"Windows symlink creation is unavailable: {exc}")
    result = _capture_root(tmp_path)
    links = {entry["p"]: entry["lt"] for entry in result.manifest["entries"] if entry["t"] == "l"}
    assert links == {"dangling": "missing.txt", "link": "target.txt"}


def test_windows_junction_is_unsupported_and_not_followed(tmp_path: Path) -> None:
    if os.name != "nt":
        pytest.skip("Windows junction behavior")
    target = tmp_path / "target"
    target.mkdir()
    (target / "inside.txt").write_bytes(b"inside")
    junction = tmp_path / "junction"
    completed = subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(junction), str(target)],
        capture_output=True,
        text=True,
    )
    if completed.returncode != 0:
        pytest.skip(f"Windows junction creation is unavailable: {completed.stdout}{completed.stderr}")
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
    """A kernel32 proxy that fails one GetFileInformationByHandleEx class on demand."""

    def __init__(self, real: object, fault: str) -> None:
        self._real = real
        self._fault = fault

    def GetFileInformationByHandleEx(self, handle: object, info_class: int, buffer: object, size: int) -> int:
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
    if handle is None:
        pytest.skip(f"cannot hold a DELETE handle: winerror={error}")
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
    if os.name != "nt":
        pytest.skip("Windows reparse point behaviour")
    root = tmp_path / "ws"
    root.mkdir()  # FSCTL_SET_REPARSE_POINT refuses non-empty directories (winerror 145)
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "outside.txt").write_bytes(b"OUTSIDE")

    context = fs.open_root_context(root)
    try:
        ok, error = _set_junction(root, outside)
        if not ok:
            pytest.skip(f"cannot set a junction on a pinned empty directory: winerror={error}")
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
