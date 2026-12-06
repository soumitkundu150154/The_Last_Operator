from pathlib import Path
from typing import List
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_ROOT = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_ROOT.parent


def _resolve_repo_path(raw_path: Path) -> Path:
    """Resolve relative paths consistently regardless of process working directory."""
    if raw_path.is_absolute():
        return raw_path
    base = PROJECT_ROOT if (PROJECT_ROOT / "backend").is_dir() else BACKEND_ROOT
    return (base / raw_path).resolve()


def _resolve_sqlite_url(url: str) -> str:
    """Normalize relative sqlite:/// URLs against repository/backend root."""
    prefix = "sqlite:///"
    if not url.startswith(prefix):
        return url
    raw_target = url[len(prefix):]
    if raw_target == ":memory:":
        return url
    if raw_target.startswith("/") or (len(raw_target) >= 2 and raw_target[1] == ":"):
        return url
    resolved = _resolve_repo_path(Path(raw_target))
    return f"sqlite:///{resolved.as_posix()}"


class Settings(BaseSettings):
    app_name: str = "The Last Operator"
    app_env: str = "development"
    api_v1_prefix: str = "/api/v1"
    database_url: str = f"sqlite:///{(BACKEND_ROOT / 'the_last_operator.db').as_posix()}"
    generated_dir: Path = BACKEND_ROOT / "generated"
    dataset_dir: Path = PROJECT_ROOT / "dataset"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    # Multimodal AI Provider settings (kept server-side only; never exposed to frontend)
    gemini_api_key: str = ""
    gemini_default_model: str = "gemini-4-hydrogen"

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @model_validator(mode="after")
    def _normalize_paths(self) -> "Settings":
        self.database_url = _resolve_sqlite_url(self.database_url)
        self.generated_dir = _resolve_repo_path(self.generated_dir)
        self.dataset_dir = _resolve_repo_path(self.dataset_dir)
        return self

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
settings.generated_dir.mkdir(parents=True, exist_ok=True)
settings.dataset_dir.mkdir(parents=True, exist_ok=True)
