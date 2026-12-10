"""Read-only Windows workspace observation using no content shortcuts."""

from __future__ import annotations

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


def capture_workspace(
    root: str | os.PathLike[str],
    scope: dict[str, Any],
    capture: dict[str, Any],
    provenance: dict[str, Any],
) -> CaptureResult:
    """Capture one Windows workspace without writing to its scanned root."""
    try:
        root_path = Path(root).resolve(strict=True)
        root_before = os.lstat(root_path)
    except OSError as exc:
        raise CaptureError(f"workspace root is unavailable: {_detail(exc)}") from exc
    if _kind(root_path, root_before) != "d":
        raise CaptureError("workspace root must be a real directory, not a link or reparse point")
    matcher = _IgnoreMatcher(scope["ignore"], scope["case"])
    try:
        with os.scandir(root_path):
            pass
        entries, issues, ignored_count = _scan_directory(root_path, (), scope, matcher)
    except OSError as exc:
        raise CaptureError(f"workspace root is not enumerable: {_detail(exc)}") from exc
    try:
        root_after = os.lstat(root_path)
    except OSError as exc:
        raise CaptureError(f"workspace root vanished during capture: {_detail(exc)}") from exc
    if _stat_signature(root_after) != _stat_signature(root_before):
        raise CaptureError("workspace root changed during capture")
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
        ]
    )
    return CaptureResult(manifest, tuple(issues), ignored_count, limitations)
