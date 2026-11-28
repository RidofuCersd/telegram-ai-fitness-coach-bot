"""Application configuration and logging setup using pathlib.Path."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR: Path = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


@dataclass(frozen=True)
class Settings:
    """Immutable application settings loaded from environment variables."""

    telegram_bot_token: str
    gemini_api_key: str | None
    default_timezone: str
    db_path: Path
    exercises_path: Path
    locales_dir: Path
    logs_dir: Path
    gemini_model: str = "gemini-2.5-flash"


def load_settings() -> Settings:
    """Load and normalize settings from environment variables."""
    db_raw = os.getenv("DB_PATH", "data/bot.db")
    db_path = Path(db_raw)
    if not db_path.is_absolute():
        db_path = BASE_DIR / db_path

    return Settings(
        telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", "").strip(),
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip() or None,
        default_timezone=os.getenv("DEFAULT_TIMEZONE", "Asia/Ho_Chi_Minh").strip()
        or "Asia/Ho_Chi_Minh",
        db_path=db_path,
        exercises_path=BASE_DIR / "data" / "exercises.json",
        locales_dir=BASE_DIR / "locales",
        logs_dir=BASE_DIR / "logs",
    )


def setup_logging(logs_dir: Path, level: int = logging.INFO) -> None:
    """Configure root logger to write to both console and logs/bot.log."""
    logs_dir.mkdir(parents=True, exist_ok=True)
    log_file = logs_dir / "bot.log"

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    root_logger = logging.getLogger()
    root_logger.setLevel(level)
    root_logger.handlers.clear()

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(formatter)
    root_logger.addHandler(file_handler)

    # Reduce noisy HTTP polling logs from httpx/telegram
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("apscheduler").setLevel(logging.WARNING)
