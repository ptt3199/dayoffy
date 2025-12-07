import logging
import sys


def get_logger(name: str, loglevel: int = logging.DEBUG) -> logging.Logger:
    """Return a configured logger with both console and file output.

    - Adds StreamHandler to stdout for console output
    - Adds RotatingFileHandler to write to db.log
    - Enables propagation to show logs alongside processing service
    """
    logger = logging.getLogger(name)
    logger.setLevel(logging.getLevelName(loglevel))

    # Enable propagation to show alongside processing service logs
    logger.propagate = True

    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s:%(funcName)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Add console handler if not present
    has_stdout_stream = any(
        isinstance(h, logging.StreamHandler)
        and getattr(h, "stream", None) is sys.stdout
        for h in logger.handlers
    )

    if not has_stdout_stream:
        stream_handler = logging.StreamHandler(sys.stdout)
        stream_handler.setFormatter(formatter)
        logger.addHandler(stream_handler)

    return logger
