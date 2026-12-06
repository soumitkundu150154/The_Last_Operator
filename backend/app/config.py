from pathlib import Path
from typing import List, Optional
from pydantic import AliasChoices, Field, model_validator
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


def _ensure_sqlite_parent_dir(url: str) -> None:
    prefix = "sqlite:///"
    if not url.startswith(prefix):
        return
    raw_target = url[len(prefix):]
    if raw_target == ":memory:":
        return
    db_path = Path(raw_target)
    db_path.parent.mkdir(parents=True, exist_ok=True)


class Settings(BaseSettings):
    app_name: str = "The Last Operator"
    app_env: str = "development"
    api_v1_prefix: str = "/api/v1"

    # Optional persistent base directory (e.g. /var/data on Render).
    # When unset, local repository defaults are preserved.
    data_dir: Optional[Path] = None
    database_url: Optional[str] = None
    generated_dir: Optional[Path] = None
    dataset_dir: Optional[Path] = None
    export_dir: Optional[Path] = None

    # CORS configuration (supports ALLOWED_ORIGINS or legacy CORS_ORIGINS)
    allowed_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000",
        validation_alias=AliasChoices("ALLOWED_ORIGINS", "CORS_ORIGINS"),
    )
    allowed_origin_regex: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("ALLOWED_ORIGIN_REGEX", "CORS_ORIGIN_REGEX"),
    )

    # Multimodal AI Provider settings (kept server-side only; never exposed to frontend)
    gemini_api_key: str = ""
    gemini_default_model: str = "gemini-4-hydrogen"

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    @model_validator(mode="after")
    def _normalize_paths(self) -> "Settings":
        if self.data_dir is not None:
            resolved_data_dir = _resolve_repo_path(self.data_dir)
            self.data_dir = resolved_data_dir
            default_db = f"sqlite:///{(resolved_data_dir / 'the_last_operator.db').as_posix()}"
            default_gen = resolved_data_dir / "generated"
            default_ds = resolved_data_dir / "dataset"
            default_exp = resolved_data_dir / "exports"
        else:
            default_db = f"sqlite:///{(BACKEND_ROOT / 'the_last_operator.db').as_posix()}"
            default_gen = BACKEND_ROOT / "generated"
            base_data = PROJECT_ROOT if (PROJECT_ROOT / "backend").is_dir() else BACKEND_ROOT
            default_ds = base_data / "dataset"
            default_exp = default_ds

        self.database_url = _resolve_sqlite_url(self.database_url or default_db)
        self.generated_dir = _resolve_repo_path(self.generated_dir or default_gen)
        self.dataset_dir = _resolve_repo_path(self.dataset_dir or default_ds)
        self.export_dir = _resolve_repo_path(self.export_dir or default_exp)
        return self

    @property
    def cors_origin_list(self) -> List[str]:
        origins = [origin.strip().rstrip("/") for origin in self.allowed_origins.split(",") if origin.strip()]
        # Never allow wildcard '*' when allow_credentials=True
        return [o for o in origins if o != "*"]


settings = Settings()
_ensure_sqlite_parent_dir(settings.database_url)
settings.generated_dir.mkdir(parents=True, exist_ok=True)
settings.dataset_dir.mkdir(parents=True, exist_ok=True)
settings.export_dir.mkdir(parents=True, exist_ok=True)
