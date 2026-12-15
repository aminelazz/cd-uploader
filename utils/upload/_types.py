"""Type definitions for upload utilities."""

from typing import NamedTuple, Optional, TypedDict


class UploadResult(NamedTuple):
    """Represents the outcome of an upload operation."""

    success: bool
    error_message: Optional[str] = None
    file_url: Optional[str] = None
    skipped: bool = False


class BuzzheavierUploadDataDict(TypedDict, total=False):
    """Dictionary representation of Buzzheavier upload data."""

    id: str
    name: str
    isDirectory: bool
    locationId: str
    size: int
    expiry: str
    views: int
    downloads: int
    sha256: str
    md5: str
    note: str
    createdAt: str


class BuzzheavierUploadResultDict(TypedDict, total=False):
    """Dictionary representation of Buzzheavier API response."""

    code: int
    error: Optional[str]
    data: Optional[BuzzheavierUploadDataDict]


class BuzzheavierUploadData(NamedTuple):
    """Parsed Buzzheavier upload file metadata."""

    id: str = ""
    name: str = ""
    is_directory: bool = False
    location_id: str = ""
    size: int = 0
    expiry: str = ""
    views: int = 0
    downloads: int = 0
    sha256: str = ""
    md5: str = ""
    note: str = ""
    created_at: str = ""

    @property
    def download_url(self) -> str:
        """Public Buzzheavier download URL."""
        return f"https://buzzheavier.com/{self.id}" if self.id else ""

    @classmethod
    def from_dict(cls, data: Optional[BuzzheavierUploadDataDict]) -> "BuzzheavierUploadData":
        """Constructs BuzzheavierUploadData from dictionary."""
        if not data:
            return cls()
        return cls(
            id=str(data.get("id", "")),
            name=str(data.get("name", "")),
            is_directory=bool(data.get("isDirectory", False)),
            location_id=str(data.get("locationId", "")),
            size=int(data.get("size", 0) or 0),
            expiry=str(data.get("expiry", "")),
            views=int(data.get("views", 0) or 0),
            downloads=int(data.get("downloads", 0) or 0),
            sha256=str(data.get("sha256", "")),
            md5=str(data.get("md5", "")),
            note=str(data.get("note", "")),
            created_at=str(data.get("createdAt", "")),
        )


class BuzzheavierUploadResult(NamedTuple):
    """Parsed Buzzheavier API response."""

    code: int = 0
    error: Optional[str] = None
    data: Optional[BuzzheavierUploadData] = None

    @property
    def success(self) -> bool:
        """True when API returned a 2xx code."""
        return 200 <= self.code < 300

    @property
    def download_url(self) -> str:
        """Public download URL if upload succeeded."""
        return self.data.download_url if self.data else ""

    @classmethod
    def from_dict(cls, data: BuzzheavierUploadResultDict) -> "BuzzheavierUploadResult":
        """Constructs BuzzheavierUploadResult from raw API JSON."""
        code = int(data.get("code", 0) or 0)
        error = data.get("error")
        raw_data = data.get("data")
        data_obj = BuzzheavierUploadData.from_dict(raw_data) if isinstance(raw_data, dict) else None
        return cls(code=code, error=error, data=data_obj)
