import asyncio
import os
import re
import time
import json
from pathlib import Path
from collections import deque
from urllib.parse import urlparse, unquote

import aiohttp

from .models import DownloadItem, DownloadStatus, SegmentInfo, DownloadProgress


async def probe_url(session: aiohttp.ClientSession, url: str) -> tuple[int, bool, str]:
    """Send HEAD request to get file info. Returns (content_length, supports_range, filename)."""
    filename = _filename_from_url(url)
    try:
        async with session.head(url, allow_redirects=True, timeout=aiohttp.ClientTimeout(total=15)) as resp:
            content_length = int(resp.headers.get("Content-Length", 0))
            accept_ranges = resp.headers.get("Accept-Ranges", "").lower()
            supports_range = accept_ranges == "bytes" and content_length > 0

            cd = resp.headers.get("Content-Disposition", "")
            if "filename=" in cd:
                match = re.search(r'filename[*]?=["\']?(?:UTF-8\'\')?([^"\';\n]+)', cd)
                if match:
                    filename = unquote(match.group(1)).strip()

            if not filename:
                filename = _filename_from_url(str(resp.url))

            return content_length, supports_range, filename
    except Exception:
        return 0, False, filename


def _filename_from_url(url: str) -> str:
    parsed = urlparse(url)
    name = unquote(Path(parsed.path).name)
    if not name or name == "/":
        name = "download"
    return name


def _unique_filename(folder: str, name: str) -> str:
    dest = Path(folder) / name
    if not dest.exists():
        return name
    stem = dest.stem
    suffix = dest.suffix
    counter = 1
    while True:
        new_name = f"{stem} ({counter}){suffix}"
        if not (Path(folder) / new_name).exists():
            return new_name
        counter += 1


def _control_file_path(item: DownloadItem) -> Path:
    return Path(item.destination_folder) / f"{item.filename}.autodl"


def save_control_file(item: DownloadItem):
    data = {
        "url": item.url,
        "filename": item.filename,
        "total_size": item.total_size,
        "segments": [
            {"index": s.index, "start": s.start_byte, "end": s.end_byte, "downloaded": s.downloaded_bytes}
            for s in item.segments
        ],
    }
    _control_file_path(item).write_text(json.dumps(data, indent=2), encoding="utf-8")


def remove_control_file(item: DownloadItem):
    p = _control_file_path(item)
    if p.exists():
        p.unlink()


class SpeedTracker:
    def __init__(self, window: float = 3.0):
        self._samples: deque[tuple[float, int]] = deque()
        self._window = window

    def update(self, total_downloaded: int):
        now = time.monotonic()
        self._samples.append((now, total_downloaded))
        cutoff = now - self._window
        while self._samples and self._samples[0][0] < cutoff:
            self._samples.popleft()

    @property
    def speed(self) -> float:
        if len(self._samples) < 2:
            return 0.0
        dt = self._samples[-1][0] - self._samples[0][0]
        if dt <= 0:
            return 0.0
        db = self._samples[-1][1] - self._samples[0][1]
        return max(0.0, db / dt)

    def eta(self, remaining: int) -> float:
        s = self.speed
        if s <= 0:
            return 0.0
        return remaining / s


async def download_file(
    session: aiohttp.ClientSession,
    item: DownloadItem,
    pause_event: asyncio.Event,
    progress_callback,
    chunk_size: int = 8192,
    min_segment_size: int = 1_048_576,
):
    """Download a single file (simple or segmented)."""
    content_length, supports_range, filename = await probe_url(session, item.url)
    item.filename = _unique_filename(item.destination_folder, filename)
    item.total_size = content_length
    item.supports_range = supports_range

    os.makedirs(item.destination_folder, exist_ok=True)

    if supports_range and content_length > min_segment_size and item.num_segments > 1:
        await download_segmented(session, item, pause_event, progress_callback, chunk_size)
    else:
        item.num_segments = 1
        await download_simple(session, item, pause_event, progress_callback, chunk_size)


async def download_simple(
    session: aiohttp.ClientSession,
    item: DownloadItem,
    pause_event: asyncio.Event,
    progress_callback,
    chunk_size: int,
):
    part_path = Path(item.destination_folder) / f"{item.filename}.part"
    final_path = Path(item.destination_folder) / item.filename
    tracker = SpeedTracker()
    last_emit = 0.0

    headers = {}
    existing = 0
    if part_path.exists():
        existing = part_path.stat().st_size
        if existing > 0 and item.supports_range:
            headers["Range"] = f"bytes={existing}-"
            item.downloaded_bytes = existing

    async with session.get(item.url, headers=headers, timeout=aiohttp.ClientTimeout(total=None, sock_read=60)) as resp:
        if resp.status not in (200, 206):
            raise Exception(f"HTTP {resp.status}")

        if resp.status == 200 and existing > 0:
            item.downloaded_bytes = 0
            existing = 0

        if item.total_size == 0:
            cl = resp.headers.get("Content-Length")
            if cl:
                item.total_size = int(cl) + existing

        mode = "ab" if resp.status == 206 else "wb"
        with open(part_path, mode) as f:
            async for chunk in resp.content.iter_chunked(chunk_size):
                await pause_event.wait()
                if item.status == DownloadStatus.CANCELLED:
                    return
                f.write(chunk)
                item.downloaded_bytes += len(chunk)
                tracker.update(item.downloaded_bytes)

                now = time.monotonic()
                if now - last_emit >= 0.1:
                    last_emit = now
                    remaining = max(0, item.total_size - item.downloaded_bytes)
                    progress_callback(DownloadProgress(
                        download_id=item.id,
                        downloaded_bytes=item.downloaded_bytes,
                        total_size=item.total_size,
                        speed_bps=tracker.speed,
                        eta_seconds=tracker.eta(remaining),
                        status=DownloadStatus.DOWNLOADING,
                    ))

    part_path.rename(final_path)


async def download_segmented(
    session: aiohttp.ClientSession,
    item: DownloadItem,
    pause_event: asyncio.Event,
    progress_callback,
    chunk_size: int,
):
    n = item.num_segments
    size = item.total_size
    seg_size = size // n

    item.segments = []
    for i in range(n):
        start = i * seg_size
        end = ((i + 1) * seg_size - 1) if i < n - 1 else (size - 1)
        item.segments.append(SegmentInfo(index=i, start_byte=start, end_byte=end))

    # Check existing partial segments
    for seg in item.segments:
        part_file = Path(item.destination_folder) / f"{item.filename}.part.{seg.index}"
        if part_file.exists():
            seg.downloaded_bytes = min(part_file.stat().st_size, seg.total_bytes)

    tracker = SpeedTracker()
    last_emit = 0.0
    segment_lock = asyncio.Lock()

    async def on_segment_chunk(nbytes: int):
        nonlocal last_emit
        async with segment_lock:
            item.downloaded_bytes = sum(s.downloaded_bytes for s in item.segments)
        tracker.update(item.downloaded_bytes)
        now = time.monotonic()
        if now - last_emit >= 0.1:
            last_emit = now
            remaining = max(0, item.total_size - item.downloaded_bytes)
            progress_callback(DownloadProgress(
                download_id=item.id,
                downloaded_bytes=item.downloaded_bytes,
                total_size=item.total_size,
                speed_bps=tracker.speed,
                eta_seconds=tracker.eta(remaining),
                status=DownloadStatus.DOWNLOADING,
            ))

    save_control_file(item)

    tasks = []
    for seg in item.segments:
        if seg.is_complete:
            continue
        tasks.append(download_segment(session, item, seg, pause_event, on_segment_chunk, chunk_size))

    if tasks:
        try:
            await asyncio.gather(*tasks)
        except Exception:
            save_control_file(item)
            raise

    # Merge segments
    item.status = DownloadStatus.MERGING
    progress_callback(DownloadProgress(
        download_id=item.id,
        downloaded_bytes=item.downloaded_bytes,
        total_size=item.total_size,
        speed_bps=0,
        eta_seconds=0,
        status=DownloadStatus.MERGING,
    ))

    final_path = Path(item.destination_folder) / item.filename
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(None, _merge_segments, item, final_path)
    remove_control_file(item)


async def download_segment(
    session: aiohttp.ClientSession,
    item: DownloadItem,
    seg: SegmentInfo,
    pause_event: asyncio.Event,
    chunk_callback,
    chunk_size: int,
):
    part_file = Path(item.destination_folder) / f"{item.filename}.part.{seg.index}"
    start = seg.start_byte + seg.downloaded_bytes
    end = seg.end_byte

    if start > end:
        return

    headers = {"Range": f"bytes={start}-{end}"}
    async with session.get(item.url, headers=headers, timeout=aiohttp.ClientTimeout(total=None, sock_read=60)) as resp:
        if resp.status not in (200, 206):
            raise Exception(f"Segment {seg.index}: HTTP {resp.status}")

        mode = "ab" if seg.downloaded_bytes > 0 else "wb"
        with open(part_file, mode) as f:
            async for chunk in resp.content.iter_chunked(chunk_size):
                await pause_event.wait()
                if item.status == DownloadStatus.CANCELLED:
                    return
                f.write(chunk)
                seg.downloaded_bytes += len(chunk)
                await chunk_callback(len(chunk))


def _merge_segments(item: DownloadItem, final_path: Path):
    with open(final_path, "wb") as out:
        for seg in sorted(item.segments, key=lambda s: s.index):
            part_file = Path(item.destination_folder) / f"{item.filename}.part.{seg.index}"
            with open(part_file, "rb") as pf:
                while True:
                    data = pf.read(65536)
                    if not data:
                        break
                    out.write(data)
            part_file.unlink()
