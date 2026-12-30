"""Settings. Each one can be set as LOCUS_<NAME> in the environment or in .env."""

from pathlib import Path

from pydantic_settings import BaseSettings

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_MODEL = "yolo11n-int8"


class Settings(BaseSettings):
    host: str = "127.0.0.1"  # the web server passes on /api, so this needs no other address
    data_dir: Path = BASE_DIR / "data"
    database_path: str = ""  # default: locusvision.db in data_dir
    max_video_upload_bytes: int = 10 * 1024**3

    model_config = {
        "env_prefix": "LOCUS_",
        "env_file": (BASE_DIR.parent / ".env", BASE_DIR / ".env"),
        "extra": "ignore",
    }

    @property
    def models_dir(self) -> Path:
        return self.data_dir / "models"

    @property
    def videos_dir(self) -> Path:
        return self.data_dir / "videos"

    @property
    def archives_dir(self) -> Path:
        return self.data_dir / "archives"

    @property
    def telemetry_path(self) -> Path:
        return self.data_dir / "locus_active.duckdb"


settings = Settings()
settings.data_dir = settings.data_dir.expanduser().resolve()
settings.database_path = settings.database_path or str(settings.data_dir / "locusvision.db")
for _dir in (settings.models_dir, settings.videos_dir, settings.archives_dir):
    _dir.mkdir(parents=True, exist_ok=True)
