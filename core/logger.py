"""Non-persistent application logging.

Document paths, filenames, extracted text and exception traces can be sensitive.
Quillora therefore does not create log files or persist diagnostic details.
The application may still use Python logging APIs without writing to disk.
"""
import logging


def get_logger(name="quillora"):
    logger = logging.getLogger(name)
    if not logger.handlers:
        logger.addHandler(logging.NullHandler())
    # Do not forward application records to root handlers which may write them
    # to files or external collectors configured by the host environment.
    logger.propagate = False
    return logger
