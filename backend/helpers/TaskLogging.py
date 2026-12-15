import logging
import os
import re
import threading
from logging.handlers import RotatingFileHandler

LOG_FORMAT = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'

_lock = threading.Lock()


def _slug(name: str) -> str:
    return re.sub(r'[^A-Za-z0-9_.-]+', '_', name).strip('_').lower() or 'task'


def get_task_logger(task_name: str) -> logging.Logger:
    """Return a logger that writes to its own rotating file: <LOGS_DIR>/tasks/<task_name>.log.

    Rotation is controlled by ENGINE_LOG_MAX_BYTES (default 5 MiB) and
    ENGINE_LOG_BACKUP_COUNT (default 5). Records still propagate to the root
    logger, so they also reach the API log / console. Calling it repeatedly
    for the same task never adds a second handler.
    """
    from utils import Config  # local import: Config creates directories on import

    slug = _slug(task_name)
    logger = logging.getLogger(f"task.{slug}")
    with _lock:
        if any(getattr(h, "_certbuddy_task", None) == slug for h in logger.handlers):
            return logger
        tasks_dir = os.path.join(Config.LOGS_DIR, "tasks")
        os.makedirs(tasks_dir, exist_ok=True)
        handler = RotatingFileHandler(
            os.path.join(tasks_dir, f"{slug}.log"),
            maxBytes=Config.LOG_MAX_BYTES,
            backupCount=Config.LOG_BACKUP_COUNT,
            encoding="utf-8",
        )
        handler.setFormatter(logging.Formatter(LOG_FORMAT))
        handler._certbuddy_task = slug
        logger.addHandler(handler)
        if logger.level == logging.NOTSET:
            logger.setLevel(logging.DEBUG)
    return logger
