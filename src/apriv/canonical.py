"""Canonical ``apriv-canon/0.1`` serialization and SHA-256 helpers."""

from __future__ import annotations

import hashlib
from typing import Any


def _utf8(value: str) -> bytes:
    try:
        return value.encode("utf-8", errors="strict")
    except UnicodeEncodeError as exc:
        raise ValueError("strings must contain valid Unicode scalar values") from exc


def _string(value: str) -> str:
    _utf8(value)
    pieces = ['"']
    for character in value:
        codepoint = ord(character)
        if character == '"':
            pieces.append('\\"')
        elif character == "\\":
            pieces.append("\\\\")
        elif codepoint <= 0x1F:
            pieces.append(f"\\u{codepoint:04x}")
        else:
            pieces.append(character)
    pieces.append('"')
    return "".join(pieces)


def canonical_bytes(value: Any) -> bytes:
    """Return the exact UTF-8 bytes prescribed by ``apriv-canon/0.1``."""
    if value is None:
        return b"null"
    if value is True:
        return b"true"
    if value is False:
        return b"false"
    if isinstance(value, int) and not isinstance(value, bool):
        return str(value).encode("ascii")
    if isinstance(value, str):
        return _string(value).encode("utf-8", errors="strict")
    if isinstance(value, (list, tuple)):
        return b"[" + b",".join(canonical_bytes(item) for item in value) + b"]"
    if isinstance(value, dict):
        if not all(isinstance(key, str) for key in value):
            raise ValueError("canonical object keys must be strings")
        items = sorted(value.items(), key=lambda item: _utf8(item[0]))
        return b"{" + b",".join(
            _string(key).encode("utf-8") + b":" + canonical_bytes(item)
            for key, item in items
        ) + b"}"
    raise ValueError(f"unsupported canonical value type: {type(value).__name__}")


def sha256_prefixed(data: bytes) -> str:
    """Return ``sha256:`` followed by lowercase hexadecimal digest bytes."""
    return "sha256:" + hashlib.sha256(data).hexdigest()
