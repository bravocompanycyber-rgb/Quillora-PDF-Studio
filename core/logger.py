import logging
from core.config import LOG_PATH

def get_logger(name="quillora"):
    logger = logging.getLogger(name)

    if not logger.handlers:
        logger.setLevel(logging.INFO)

        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
        )

        handler = logging.FileHandler(
            LOG_PATH,
            encoding="utf-8"
        )

        handler.setFormatter(formatter)
        logger.addHandler(handler)

    return logger