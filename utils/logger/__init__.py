"""Logger utility module."""

import logging


def get_logger(name: str) -> logging.Logger:
    """Returns a logger with the specified name."""
    logging.basicConfig(
        level=logging.INFO,
        datefmt="%d-%m-%Y %H:%M:%S",
        format="[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s",
    )
    return logging.getLogger(name)
