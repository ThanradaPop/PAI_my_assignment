"""ActivityLogger: writes pipeline events to logs/activity.log."""

import logging
from pathlib import Path


class ActivityLogger:
    """Thin wrapper around Python's logging module."""

    def __init__(self, log_path: str | Path = "logs/activity.log") -> None:
        Path(log_path).parent.mkdir(parents=True, exist_ok=True)
        handler = logging.FileHandler(str(log_path))
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        self._log = logging.getLogger("basket_analytics")
        if not self._log.handlers:
            self._log.addHandler(handler)
        self._log.setLevel(logging.INFO)

    def info(self, msg: str) -> None:
        self._log.info(msg)

    def error(self, msg: str) -> None:
        self._log.error(msg)

    def warning(self, msg: str) -> None:
        self._log.warning(msg)
