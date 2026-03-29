from dataclasses import dataclass, field
from enum import Enum
from typing import Optional
import uuid
import time


class DownloadStatus(Enum):
    QUEUED = "Queued"
    DOWNLOADING = "Downloading"
    PAUSED = "Paused"
    COMPLETED = "Completed"
    ERROR = "Error"
    CANCELLED = "Cancelled"
    MERGING = "Merging"


@dataclass
class SegmentInfo:
    index: int
    start_byte: int
    end_byte: int
    downloaded_bytes: int = 0

    @property
    def total_bytes(self) -> int:
        return self.end_byte - self.start_byte + 1

    @property
    def is_complete(self) -> bool:
        return self.downloaded_bytes >= self.total_bytes


@dataclass
class DownloadItem:
    url: str
    destination_folder: str
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    filename: str = ""
    total_size: int = 0
    downloaded_bytes: int = 0
    status: DownloadStatus = DownloadStatus.QUEUED
    supports_range: bool = False
    num_segments: int = 4
    segments: list[SegmentInfo] = field(default_factory=list)
    speed_bps: float = 0.0
    eta_seconds: float = 0.0
    error_message: str = ""
    created_at: float = field(default_factory=time.time)

    @property
    def progress_percent(self) -> float:
        if self.total_size <= 0:
            return 0.0
        return min(100.0, (self.downloaded_bytes / self.total_size) * 100)


@dataclass
class DownloadProgress:
    download_id: str
    downloaded_bytes: int
    total_size: int
    speed_bps: float
    eta_seconds: float
    status: DownloadStatus
