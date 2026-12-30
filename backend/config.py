"""Settings. Each one can be set as LOCUS_<NAME> in the environment or in .env."""

from pathlib import Path

from pydantic_settings import BaseSettings

BASE_DIR = Path(__file__).resolve().parent
VERSION = "0.1.0-beta.1"
DEFAULT_MODEL = "yolo26s-int8"


class Settings(BaseSettings):
    host: str = "0.0.0.0"
    port: int = 3000
    data_dir: Path = BASE_DIR / "data"
    max_video_upload_bytes: int = 10 * 1024**3

    model_config = {
        "env_prefix": "LOCUS_",
        "env_file": BASE_DIR.parent / ".env",
        "extra": "ignore",
    }

    @property
    def database_path(self) -> Path:
        return self.data_dir / "locusvision.db"

    @property
    def models_dir(self) -> Path:
        return self.data_dir / "models"

    @property
    def videos_dir(self) -> Path:
        return self.data_dir / "videos"


settings = Settings()
settings.data_dir = settings.data_dir.expanduser().resolve()
for _dir in (settings.models_dir, settings.videos_dir):
    _dir.mkdir(parents=True, exist_ok=True)
