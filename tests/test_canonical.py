from __future__ import annotations

import pytest

from apriv.canonical import canonical_bytes, sha256_prefixed


def test_canonical_strings_use_only_mandatory_lowercase_escapes() -> None:
    value = {"z": "é", "a": '"\\\n\b\t'}
    assert canonical_bytes(value) == b'{"a":"\\"\\\\\\u000a\\u0008\\u0009","z":"\xc3\xa9"}'


def test_canonical_object_keys_use_utf8_byte_order() -> None:
    assert canonical_bytes({"é": 1, "z": 2, "a": 3}) == '{"a":3,"z":2,"é":1}'.encode()


def test_canonical_arrays_preserve_order_and_booleans() -> None:
    assert canonical_bytes([True, False, None, -12]) == b"[true,false,null,-12]"


@pytest.mark.parametrize("value", [1.0, {1: "non-string key"}, "\udcff"])
def test_canonical_rejects_unrepresentable_values(value: object) -> None:
    with pytest.raises(ValueError):
        canonical_bytes(value)


def test_sha256_empty_bytes_matches_standard_vector() -> None:
    assert sha256_prefixed(b"") == "sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
