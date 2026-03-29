import asyncio
import threading
from typing import Optional

import aiohttp
from PySide6.QtCore import QObject, Signal

from .models import DownloadItem, DownloadStatus, DownloadProgress
from .downloader import download_file


class DownloadEngine(QObject):
    """Runs an asyncio event loop in a background thread and manages downloads."""

    progress_updated = Signal(object)  # DownloadProgress
    download_finished = Signal(str, object)  # download_id, DownloadStatus
    filename_resolved = Signal(str, str)  # download_id, resolved filename

    def __init__(self, parent=None):
        super().__init__(parent)
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._thread: Optional[threading.Thread] = None
        self._session: Optional[aiohttp.ClientSession] = None
        self._tasks: dict[str, asyncio.Task] = {}
        self._pause_events: dict[str, asyncio.Event] = {}
        self._items: dict[str, DownloadItem] = {}

    def start(self):
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()

    def _run_loop(self):
        asyncio.set_event_loop(self._loop)
        self._loop.run_until_complete(self._init_session())
        self._loop.run_forever()
        self._loop.run_until_complete(self._cleanup())

    async def _init_session(self):
        connector = aiohttp.TCPConnector(limit=50, limit_per_host=8)
        self._session = aiohttp.ClientSession(connector=connector)

    async def _cleanup(self):
        if self._session:
            await self._session.close()

    def stop(self):
        if self._loop and self._loop.is_running():
            self._loop.call_soon_threadsafe(self._loop.stop)
        if self._thread:
            self._thread.join(timeout=5)

    def submit_download(self, item: DownloadItem, chunk_size: int = 8192, min_segment_size: int = 1_048_576):
        evt = asyncio.Event()
        evt.set()  # start running immediately
        self._pause_events[item.id] = evt
        self._items[item.id] = item

        future = asyncio.run_coroutine_threadsafe(
            self._run_download(item, chunk_size, min_segment_size), self._loop
        )
        # We wrap it in a Task-like handle
        self._tasks[item.id] = future

    async def _run_download(self, item: DownloadItem, chunk_size: int, min_segment_size: int):
        pause_event = self._pause_events[item.id]

        def on_progress(prog: DownloadProgress):
            self.progress_updated.emit(prog)

        try:
            item.status = DownloadStatus.DOWNLOADING
            on_progress(DownloadProgress(
                download_id=item.id,
                downloaded_bytes=0,
                total_size=0,
                speed_bps=0,
                eta_seconds=0,
                status=DownloadStatus.DOWNLOADING,
            ))

            await download_file(
                self._session, item, pause_event, on_progress,
                chunk_size=chunk_size, min_segment_size=min_segment_size,
            )

            if item.status != DownloadStatus.CANCELLED:
                item.status = DownloadStatus.COMPLETED
                self.download_finished.emit(item.id, DownloadStatus.COMPLETED)

                # Final progress update
                on_progress(DownloadProgress(
                    download_id=item.id,
                    downloaded_bytes=item.total_size,
                    total_size=item.total_size,
                    speed_bps=0,
                    eta_seconds=0,
                    status=DownloadStatus.COMPLETED,
                ))

        except asyncio.CancelledError:
            item.status = DownloadStatus.CANCELLED
            self.download_finished.emit(item.id, DownloadStatus.CANCELLED)
        except Exception as e:
            item.status = DownloadStatus.ERROR
            item.error_message = str(e)
            self.download_finished.emit(item.id, DownloadStatus.ERROR)
            on_progress(DownloadProgress(
                download_id=item.id,
                downloaded_bytes=item.downloaded_bytes,
                total_size=item.total_size,
                speed_bps=0,
                eta_seconds=0,
                status=DownloadStatus.ERROR,
            ))
        finally:
            self._tasks.pop(item.id, None)

    def pause_download(self, download_id: str):
        evt = self._pause_events.get(download_id)
        if evt and self._loop:
            self._loop.call_soon_threadsafe(evt.clear)
        item = self._items.get(download_id)
        if item:
            item.status = DownloadStatus.PAUSED

    def resume_download(self, download_id: str):
        evt = self._pause_events.get(download_id)
        if evt and self._loop:
            self._loop.call_soon_threadsafe(evt.set)
        item = self._items.get(download_id)
        if item:
            item.status = DownloadStatus.DOWNLOADING

    def cancel_download(self, download_id: str):
        item = self._items.get(download_id)
        if item:
            item.status = DownloadStatus.CANCELLED
        evt = self._pause_events.get(download_id)
        if evt and self._loop:
            self._loop.call_soon_threadsafe(evt.set)  # unblock if paused
        future = self._tasks.get(download_id)
        if future:
            future.cancel()
