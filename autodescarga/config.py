import json
from pathlib import Path
from dataclasses import dataclass, asdict


CONFIG_DIR = Path.home() / ".autodescarga"
CONFIG_FILE = CONFIG_DIR / "config.json"


@dataclass
class AppConfig:
    max_concurrent: int = 4
    default_segments: int = 4
    chunk_size: int = 8192
    min_segment_size: int = 1_048_576  # 1MB
    default_download_folder: str = ""
    throttle_interval: float = 0.1  # seconds between progress updates

    def __post_init__(self):
        if not self.default_download_folder:
            self.default_download_folder = str(Path.home() / "Downloads")

    def save(self):
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        CONFIG_FILE.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")

    @classmethod
    def load(cls) -> "AppConfig":
        if CONFIG_FILE.exists():
            try:
                data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
                return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})
            except (json.JSONDecodeError, TypeError):
                pass
        return cls()
