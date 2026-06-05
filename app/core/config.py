from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    app_name: str = "Legal Clause Extractor"
    database_url: str = "sqlite:///./data/app.db"
    openai_api_key: str | None = Field(default=None, validation_alias="OPENAI_API_KEY")
    openai_model: str = Field(default="gpt-5.5", validation_alias="OPENAI_MODEL")
    openai_reasoning_effort: str = Field(default="low", validation_alias="OPENAI_REASONING_EFFORT")
    max_upload_mb: int = Field(default=10, validation_alias="MAX_UPLOAD_MB")
    chunk_max_chars: int = Field(default=48_000, validation_alias="CHUNK_MAX_CHARS")
    chunk_overlap_chars: int = Field(default=2_000, validation_alias="CHUNK_OVERLAP_CHARS")

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def sqlite_path(self) -> Path | None:
        prefix = "sqlite:///"
        if not self.database_url.startswith(prefix):
            return None
        db_path = self.database_url.removeprefix(prefix)
        if db_path == ":memory:":
            return None
        return Path(db_path)


@lru_cache
def get_settings() -> Settings:
    return Settings()
