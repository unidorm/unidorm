from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/.env, found from this file, so the app reads it whatever folder it is started from.
ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    """Application settings, loaded from environment variables and backend/.env."""

    model_config = SettingsConfigDict(env_file=ENV_FILE, env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    database_url: str
    cors_origins: str = "http://localhost:5173"
    # How long a login stays valid.
    session_days: int = 7
    # Students can only register with an email on these domains (comma-separated, subdomains allowed).
    # Empty = any email. Existing accounts can always sign in.
    allowed_email_domains: str = "kbtu.kz"
    # Folder with the built React app (frontend/dist). When it exists, FastAPI serves the website too,
    # so the whole site runs as one service on one address (used in production, see docs/DEPLOYMENT.md).
    frontend_dist: str = str(Path(__file__).resolve().parents[3] / "frontend" / "dist")

    @field_validator("database_url")
    @classmethod
    def _use_psycopg_driver(cls, value: str) -> str:
        """Hosting providers (Neon, Render) give postgres:// or postgresql:// URLs; SQLAlchemy needs the driver name."""
        value = value.strip()
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                return "postgresql+psycopg://" + value[len(prefix):]
        return value

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def allowed_email_domains_list(self) -> list[str]:
        return [d.strip().lower().lstrip("@") for d in self.allowed_email_domains.split(",") if d.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
