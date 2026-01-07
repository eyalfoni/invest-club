"""Configuration management for the investment thesis system."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


@dataclass
class Config:
    """Application configuration."""

    # API settings
    anthropic_api_key: str

    # Model settings
    default_model: str = "claude-sonnet-4-5-20250929"
    synthesis_model: str = "claude-opus-4-5-20251101"

    # Web search settings
    max_searches_per_agent: int = 10

    # Storage settings - defaults to current working directory
    # Theses are stored in data_dir/theses/
    data_dir: Path = Path.cwd()

    # Deliberation settings
    deliberation_rounds: int = 2
    skip_deliberation: bool = False

    @classmethod
    def from_env(cls) -> "Config":
        """Load configuration from environment variables."""
        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            raise ValueError(
                "ANTHROPIC_API_KEY environment variable is required. "
                "Set it in your environment or create a .env file."
            )

        data_dir_str = os.getenv("INVEST_CLUB_DATA_DIR")
        if data_dir_str:
            data_dir = Path(data_dir_str).expanduser()
        else:
            data_dir = Path.cwd()

        return cls(
            anthropic_api_key=api_key,
            default_model=os.getenv("INVEST_CLUB_MODEL", "claude-sonnet-4-5-20250929"),
            synthesis_model=os.getenv(
                "INVEST_CLUB_SYNTHESIS_MODEL", "claude-opus-4-5-20251101"
            ),
            max_searches_per_agent=int(
                os.getenv("INVEST_CLUB_MAX_SEARCHES_PER_AGENT", "10")
            ),
            data_dir=data_dir,
            deliberation_rounds=int(os.getenv("INVEST_CLUB_DELIBERATION_ROUNDS", "2")),
        )

    def ensure_data_dir(self) -> None:
        """Ensure the data directory exists."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        (self.data_dir / "theses").mkdir(exist_ok=True)

    @property
    def theses_dir(self) -> Path:
        """Path to the theses storage directory."""
        return self.data_dir / "theses"


# Global config instance (lazy loaded)
_config: Config | None = None


def get_config() -> Config:
    """Get the global configuration instance."""
    global _config
    if _config is None:
        _config = Config.from_env()
    return _config


def reset_config() -> None:
    """Reset the global configuration (useful for testing)."""
    global _config
    _config = None
