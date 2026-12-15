"""Type definitions for the aria2 service."""

from pathlib import Path
from typing import NamedTuple


class Files(NamedTuple):
    """Describes a file included in an Aria2 download."""

    idx: int
    path: Path
    size: str


class DownloadStatus(NamedTuple):
    """Describes the current status of an Aria2 download."""

    name: str
    status: str
    dir: Path
    progress: str
    speed: str
    seeders: str
    num_selected_files: int
    num_total_files: int
    downloaded_size: str
    total_size: str
    total_size_bytes: int
    eta: str
    is_complete: bool
    files: list[Files]
    followed_by_ids: list[str] | None = None
    error: str | None = None
