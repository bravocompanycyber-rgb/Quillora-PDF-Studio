"""Non-persistent application logging.

Quillora never writes document paths, filenames, extracted text or exceptions
to a log file. Legacy Quillora log files from previous versions are purged.
"""
import logging

from core.config import LOG_DIR


def purge_legacy_logs():
    """Delete only old Quillora log files from the application-owned log folder."""
    removed = 0
    failures = []
    if LOG_DIR.is_symlink():
        return {"removed": 0, "failures": ["Refusing to follow a symbolic-link log directory."]}
    if LOG_DIR.is_dir():
        for path in LOG_DIR.glob("*.log*"):
            try:
                if path.is_file() and not path.is_symlink():
                    path.unlink()
                    removed += 1
            except OSError as exc:
                failures.append(f"{path.name}: {type(exc).__name__}")
        try:
            if not any(LOG_DIR.iterdir()):
                LOG_DIR.rmdir()
        except OSError:
            pass
    return {"removed": removed, "failures": failures}


_LEGACY_LOG_PURGE = purge_legacy_logs()


def get_logger(name="quillora"):
    logger = logging.getLogger(name)
    if not logger.handlers:
        logger.addHandler(logging.NullHandler())
    logger.propagate = False
    return logger
