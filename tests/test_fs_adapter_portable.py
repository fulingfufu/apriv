from __future__ import annotations

import ctypes
from pathlib import Path

import pytest

import apriv.fs_adapter as fs
from apriv.models import CaptureError


def _mount_point_payload(target: Path) -> bytes:
    """Build the REPARSE_DATA_BUFFER layout used by a junction."""
    tag = 0xA0000003
    substitute = ("\\??\\" + str(target)).encode("utf-16-le")
    printable = str(target).encode("utf-16-le")
    print_offset = len(substitute) + 2
    data_length = 8 + print_offset + len(printable) + 2
    buffer = bytearray(8 + data_length)
    buffer[0:4] = tag.to_bytes(4, "little")
    buffer[4:6] = data_length.to_bytes(2, "little")
    buffer[10:12] = len(substitute).to_bytes(2, "little")
    buffer[12:14] = print_offset.to_bytes(2, "little")
    buffer[14:16] = len(printable).to_bytes(2, "little")
    buffer[16:16 + len(substitute)] = substitute
    cursor = 16 + len(substitute) + 2
    buffer[cursor:cursor + len(printable)] = printable
    return bytes(buffer)


def _symlink_buffer(substitute: str, printable: str, flags: int = 0) -> bytes:
    """Build a SYMBOLIC_LINK_REPARSE_BUFFER exactly as the API lays it out."""
    sub = substitute.encode("utf-16-le")
    prn = printable.encode("utf-16-le")
    print_offset = len(sub) + 2
    data_length = 12 + print_offset + len(prn) + 2
    buffer = bytearray(8 + data_length)
    buffer[0:4] = (0xA000000C).to_bytes(4, "little")
    buffer[4:6] = data_length.to_bytes(2, "little")
    buffer[10:12] = len(sub).to_bytes(2, "little")
    buffer[12:14] = print_offset.to_bytes(2, "little")
    buffer[14:16] = len(prn).to_bytes(2, "little")
    buffer[16:20] = flags.to_bytes(4, "little")
    buffer[20:20 + len(sub)] = sub
    cursor = 20 + len(sub) + 2
    buffer[cursor:cursor + len(prn)] = prn
    return bytes(buffer)


def test_case_collision_detection_is_not_filesystem_dependent() -> None:
    entries = [{"p": "A.txt"}, {"p": "a.txt"}]
    with pytest.raises(CaptureError, match="collision"):
        fs._check_collisions(entries, "insensitive-preserving")


def test_enumeration_layout_offsets_are_pinned() -> None:
    """Layout is asserted, not assumed: it was measured against ground truth."""
    assert fs._ENUM_FILE_ATTRIBUTES_OFFSET == 56
    assert fs._ENUM_NAME_LENGTH_OFFSET == 60
    assert fs._FileIdExtdDirInfo.EaSize.offset == 64
    assert fs._ENUM_REPARSE_TAG_OFFSET == 68
    assert fs._ENUM_FILE_ID_OFFSET == 72
    assert fs._ENUM_NAME_OFFSET == 88
    assert ctypes.sizeof(fs._FileIdExtdDirInfo) == 96


def test_symlink_target_decoder_matches_readlink_semantics() -> None:
    """Synthetic buffers exercise decoding without creating a real symlink."""
    absolute = _symlink_buffer("\\??\\C:\\ws\\target.txt", "C:\\ws\\target.txt")
    assert fs._decode_symlink_target(absolute, "link") == "\\\\?\\C:\\ws\\target.txt"
    relative = _symlink_buffer("target.txt", "target.txt", flags=1)
    assert fs._decode_symlink_target(relative, "link") == "target.txt"
    with pytest.raises(CaptureError, match="does not carry symbolic link reparse data"):
        fs._decode_symlink_target(_mount_point_payload(Path("C:/ws/target")), "link")
    with pytest.raises(CaptureError, match="truncated"):
        fs._decode_symlink_target(b"\x00" * 4, "link")
