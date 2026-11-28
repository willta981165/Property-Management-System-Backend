import logging
import os
import time
from datetime import datetime

try:
    from concurrent_log_handler import ConcurrentRotatingFileHandler
    _USE_CONCURRENT = True
except ImportError:
    from logging.handlers import TimedRotatingFileHandler
    _USE_CONCURRENT = False

LOG_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), '..', '..', 'logs')
)
LOG_FILE = os.path.join(LOG_DIR, 'logging.txt')

_FORMATTER = logging.Formatter(
    fmt='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S',
)


def _namer(default_name: str) -> str:
    base_dir = os.path.dirname(default_name)
    date_suffix = default_name.rsplit('.', 1)[-1]
    try:
        mmdd = datetime.strptime(date_suffix, '%Y-%m-%d').strftime('%m%d')
    except ValueError:
        mmdd = date_suffix
    return os.path.join(base_dir, f'logging{mmdd}.txt')


def _cleanup_old_logs(days: int = 10) -> None:
    if not os.path.isdir(LOG_DIR):
        return
    cutoff = time.time() - days * 86400
    for fname in os.listdir(LOG_DIR):
        if fname == 'logging.txt':
            continue
        if not (fname.startswith('logging') and fname.endswith('.txt')):
            continue
        fpath = os.path.join(LOG_DIR, fname)
        try:
            if os.path.getmtime(fpath) < cutoff:
                os.remove(fpath)
        except OSError:
            pass


def _build_logger() -> logging.Logger:
    logger = logging.getLogger('civic_app')
    if logger.handlers:
        return logger

    logger.setLevel(logging.DEBUG)

    # stdout handler — Docker always captures this; never lost on worker restart
    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(_FORMATTER)
    logger.addHandler(stream_handler)

    # file handler — multi-process safe via concurrent_log_handler if available
    os.makedirs(LOG_DIR, exist_ok=True)
    if _USE_CONCURRENT:
        # rotate at 50 MB, keep 90 backups; file-lock safe for gunicorn multi-worker
        file_handler = ConcurrentRotatingFileHandler(
            filename=LOG_FILE,
            maxBytes=50 * 1024 * 1024,
            backupCount=90,
            encoding='utf-8',
        )
    else:
        # fallback: plain TimedRotatingFileHandler (single-worker only)
        file_handler = TimedRotatingFileHandler(
            filename=LOG_FILE,
            when='midnight',
            backupCount=90,
            encoding='utf-8',
        )
        file_handler.namer = _namer

    file_handler.setFormatter(_FORMATTER)
    logger.addHandler(file_handler)

    _cleanup_old_logs(days=10)
    return logger


app_logger = _build_logger()
