"""Runtime configuration, read from environment variables prefixed with ``PWHL_``."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PWHL_", env_file=".env", extra="ignore")

    # HockeyTech / LeagueStat feed. The key is the public one embedded in thepwhl.com pages.
    feed_base_url: str = "https://lscluster.hockeytech.com/feed/index.php"
    feed_key: str = "446521baf8c38984"
    feed_client_code: str = "pwhl"
    feed_league_id: int = 1
    feed_lang: str = "en"
    feed_timeout_seconds: float = 20.0
    feed_max_retries: int = 3
    feed_user_agent: str = "pwhl-tracker/0.1 (+https://github.com/)"


@lru_cache
def get_settings() -> Settings:
    return Settings()
