"""Centralized logging for PersonaDock.

Usage anywhere in the codebase:
    from core.logger import get_logger
    logger = get_logger(__name__)
    logger.info("Something happened")
    logger.debug("Detailed info")
    logger.warning("Something unexpected")
    logger.error("Something failed", exc_info=True)
"""

import logging
import sys
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path


def setup_logging(log_dir: Path, log_level: str = "INFO") -> None:
    """Configure root logger with file rotation + console output.

    Call once at app startup (main.py). Safe to call multiple times.

    Args:
        log_dir: Directory where log files are written.
        log_level: One of DEBUG, INFO, WARNING, ERROR.
    """
    root = logging.getLogger()

    # Avoid duplicate handlers on Streamlit reruns
    if root.handlers:
        return

    level = getattr(logging, log_level.upper(), logging.INFO)
    root.setLevel(level)

    fmt = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # ── Console handler (WARNING+ only to keep terminal clean) ──────────
    console = logging.StreamHandler(sys.stdout)
    console.setLevel(logging.WARNING)
    console.setFormatter(fmt)
    root.addHandler(console)

    # ── File handler (daily rotation, keep 7 days) ───────────────────────
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
        log_file = log_dir / "personadock.log"
        file_handler = TimedRotatingFileHandler(
            filename=str(log_file),
            when="midnight",
            backupCount=7,
            encoding="utf-8",
        )
        file_handler.setLevel(level)
        file_handler.setFormatter(fmt)
        root.addHandler(file_handler)
    except OSError as e:
        root.warning(f"Could not create log file: {e}")


def get_logger(name: str) -> logging.Logger:
    """Return a named logger. Call setup_logging() first."""
    return logging.getLogger(name)
