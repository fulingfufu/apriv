"""Shared data models and operational errors for capture and verification."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any


class AprivError(Exception):
    """Base class for expected APRIV operational failures."""


class CaptureError(AprivError):
    """Raised when a workspace cannot be captured without inventing evidence."""


class ManifestValidationError(AprivError):
    """Raised when a manifest does not conform to the domain profile."""


class BaselineStoreError(AprivError):
    """Raised when a baseline cannot be saved and read back completely."""


class ComparisonError(AprivError):
    """Raised when an entry join cannot be completed."""


@dataclass(frozen=True)
class CollectionIssue:
    """A disclosed coverage limitation encountered during observation."""

    path: str
    kind: str
    detail: str

    def as_dict(self) -> dict[str, str]:
        return {"detail": self.detail, "kind": self.kind, "path": self.path}


@dataclass(frozen=True)
class CaptureResult:
    """A captured manifest and the limitations associated with its collection."""

    manifest: dict[str, Any]
    issues: tuple[CollectionIssue, ...]
    ignored_path_count: int
    limitations: tuple[str, ...]


@dataclass(frozen=True)
class BaselineCreationResult:
    """A baseline that was completely saved and successfully read back."""

    record: dict[str, Any]
    record_path: Path
    manifest_path: Path
