"""Runtime configuration, read from environment variables prefixed with ``PWHL_``."""

from functools import lru_cache
from pathlib import Path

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
    feed_user_agent: str = "pwhl-tracker/0.1 (non-commercial fan site)"

    # Storage
    database_path: Path = Path("data/pwhl.db")

    # Background sync. When true the API process also runs the sync worker, which is the
    # simplest setup for a single small machine.
    run_worker: bool = True
    # Seasons kept up to date. Empty means "the league's current season".
    # Older seasons can be loaded on demand with `pwhl-admin load-season <id>`.
    tracked_season_ids: list[int] = []
    live_poll_seconds: int = 30
    idle_poll_seconds: int = 900
    # How many teams per standings group (conference) currently hold a playoff spot.
    # Top 4 in each conference (2026-27, confirmed) and top 4 overall in earlier seasons.
    playoff_spots_per_group: int = 4
    # How long a cached player profile is served before re-fetching from the feed.
    player_profile_ttl_seconds: int = 6 * 3600

    # API
    cors_origins: list[str] = ["*"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
