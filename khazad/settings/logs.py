"""Log lines on the console."""

import logging
import sys

_loggers = {}
_level = "INFO"


class _Console(logging.StreamHandler):
    """Writes to what the console is at that moment, because the self check catches what is written."""

    @property
    def stream(self):
        return sys.stderr

    @stream.setter
    def stream(self, _):
        pass


def setup_logger(name: str) -> logging.Logger:
    """Return a logger that writes to the console, with ``name`` in front of each line."""
    logger = logging.getLogger(name)
    logger.setLevel(_level)
    if not logger.handlers:
        handler = _Console()
        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s - [%(name)s] - %(levelname)s - %(message)s",
                datefmt="%H:%M:%S",
            )
        )
        logger.addHandler(handler)
    _loggers[name] = logger
    return logger


def set_log_level(level: str) -> None:
    """Set how much is logged, such as ``DEBUG``. Also for loggers that are made later."""
    global _level
    _level = level
    for logger in _loggers.values():
        logger.setLevel(level)
