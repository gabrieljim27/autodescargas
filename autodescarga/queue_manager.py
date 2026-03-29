from collections import deque

from .models import DownloadItem, DownloadStatus
from .engine import DownloadEngine
from .config import AppConfig


class QueueManager:
    """Manages the download queue and enforces concurrency limits."""

    def __init__(self, engine: DownloadEngine, config: AppConfig):
        self.engine = engine
        self.config = config
        self._queue: deque[DownloadItem] = deque()
        self._active: dict[str, DownloadItem] = {}
        self._all_items: dict[str, DownloadItem] = {}
        self._paused_global = False

        engine.download_finished.connect(self._on_download_finished)

    @property
    def all_items(self) -> dict[str, DownloadItem]:
        return self._all_items

    def add_download(self, item: DownloadItem):
        self._all_items[item.id] = item
        self._queue.append(item)
        self._try_start_next()

    def _try_start_next(self):
        if self._paused_global:
            return
        while len(self._active) < self.config.max_concurrent and self._queue:
            item = self._queue.popleft()
            if item.status == DownloadStatus.CANCELLED:
                continue
            item.status = DownloadStatus.DOWNLOADING
            self._active[item.id] = item
            self.engine.submit_download(
                item,
                chunk_size=self.config.chunk_size,
                min_segment_size=self.config.min_segment_size,
            )

    def _on_download_finished(self, download_id: str, status: DownloadStatus):
        self._active.pop(download_id, None)
        item = self._all_items.get(download_id)
        if item:
            item.status = status
        self._try_start_next()

    def pause_download(self, download_id: str):
        item = self._all_items.get(download_id)
        if not item:
            return
        if item.status == DownloadStatus.DOWNLOADING:
            self.engine.pause_download(download_id)
            item.status = DownloadStatus.PAUSED

    def resume_download(self, download_id: str):
        item = self._all_items.get(download_id)
        if not item:
            return
        if item.status == DownloadStatus.PAUSED:
            if download_id in self._active:
                self.engine.resume_download(download_id)
                item.status = DownloadStatus.DOWNLOADING
            else:
                item.status = DownloadStatus.QUEUED
                self._queue.appendleft(item)
                self._try_start_next()

    def cancel_download(self, download_id: str):
        item = self._all_items.get(download_id)
        if not item:
            return
        item.status = DownloadStatus.CANCELLED
        if download_id in self._active:
            self.engine.cancel_download(download_id)
            self._active.pop(download_id, None)
        else:
            # Remove from queue
            self._queue = deque(i for i in self._queue if i.id != download_id)
        self._try_start_next()

    def remove_download(self, download_id: str):
        self.cancel_download(download_id)
        self._all_items.pop(download_id, None)

    def pause_all(self):
        self._paused_global = True
        for did in list(self._active.keys()):
            self.engine.pause_download(did)
            item = self._all_items.get(did)
            if item:
                item.status = DownloadStatus.PAUSED

    def resume_all(self):
        self._paused_global = False
        for did in list(self._active.keys()):
            self.engine.resume_download(did)
            item = self._all_items.get(did)
            if item:
                item.status = DownloadStatus.DOWNLOADING
        self._try_start_next()

    def set_max_concurrent(self, n: int):
        self.config.max_concurrent = max(1, min(8, n))
        self._try_start_next()
