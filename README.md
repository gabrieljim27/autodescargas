# AutoDescarga - Download Manager

A modern desktop download manager built with Python, PySide6 (Qt), and asyncio.

![Python](https://img.shields.io/badge/Python-3.10+-blue?logo=python&logoColor=white)
![PySide6](https://img.shields.io/badge/PySide6-6.5+-green?logo=qt&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-yellow)

## Features

- **Batch URL input** — paste multiple URLs at once, one per line
- **Configurable concurrency** — run 1 to 8 simultaneous downloads
- **Segmented downloads** — splits files into parallel chunks via HTTP Range requests for faster speeds
- **Pause / Resume** — individual and global controls
- **Resume interrupted downloads** — control files (`.autodl`) track segment progress
- **Real-time progress** — per-file progress bars, speed, and ETA
- **Context menu** — right-click any download to pause, resume, cancel, or remove
- **Auto filename detection** — extracts filenames from `Content-Disposition` headers or URL path
- **Dark theme** — clean Catppuccin Mocha color scheme

## Installation

```bash
# Clone the repository
git clone git@github.com:gabrieljim27/autodescargas.git
cd autodescargas

# Install dependencies
pip install -r requirements.txt
```

### Requirements

- Python 3.10+
- PySide6 >= 6.5
- aiohttp >= 3.9
- aiofiles >= 23.0

## Usage

```bash
python run.py
```

1. Click **+ Add URLs** in the toolbar
2. Paste your download links (one per line)
3. Choose the destination folder and number of segments
4. Click **Add Downloads**

Downloads will start automatically based on the configured concurrency limit.

### Controls

| Action | How |
|---|---|
| Add downloads | Click **+ Add URLs** or paste links |
| Pause/Resume one | Right-click a download |
| Pause/Resume all | Toolbar buttons |
| Change concurrency | Adjust the **Simultaneous** spinner (1-8) |
| Remove downloads | Right-click > Remove |
| Clear finished | Click **Clear Completed** |

## Architecture

```
autodescarga/
├── main.py              # Application entry point
├── models.py            # Data models (DownloadItem, DownloadStatus, etc.)
├── config.py            # Persistent configuration (JSON)
├── engine.py            # Async download engine (runs in background thread)
├── downloader.py        # Download logic (simple + segmented with HTTP Range)
├── queue_manager.py     # Queue with concurrency control
└── ui/
    ├── main_window.py   # Main application window
    ├── download_table.py # Table with custom progress bar delegate
    ├── add_dialog.py    # URL input dialog
    └── styles.py        # Dark theme stylesheet
```

### How it works

- **asyncio + aiohttp** run in a dedicated background thread, keeping the UI responsive
- The Qt main thread communicates with the async engine via **signals/slots** (thread-safe)
- Segmented downloads send a `HEAD` request to detect `Accept-Ranges: bytes` support, then split the file into N parallel `GET` requests with `Range` headers
- A `SpeedTracker` uses a rolling 3-second window to calculate download speed and ETA
- Progress updates are throttled to 10 emissions/second to avoid UI flooding

## License

MIT
