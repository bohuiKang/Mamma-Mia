from __future__ import annotations
import logging

def get_logger(name: str = "cctv", *, level: int = logging.INFO) -> logging.Logger:
    logger = logging.getLogger(name)
    logger.setLevel(level)
    if logger.handlers:
        for h in logger.handlers:
            h.setLevel(level)
        return logger

    h = logging.StreamHandler()
    h.setLevel(level)
    fmt = logging.Formatter("[%(asctime)s] %(levelname)s %(name)s: %(message)s", datefmt="%Y-%m-%dT%H:%M:%S%z")
    h.setFormatter(fmt)
    logger.addHandler(h)
    logger.propagate = False
    return logger
