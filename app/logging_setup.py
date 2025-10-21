import logging
from pathlib import Path


def configure_logging(log_level: str, log_file: Path) -> logging.Logger:
    """コンソールとファイルの双方へログを流す設定を構築"""
    logger = logging.getLogger("plant-ai-web")
    numeric_level = getattr(logging, log_level.upper(), logging.INFO)

    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    logger.handlers.clear()

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(formatter)

    logger.addHandler(stream_handler)
    logger.addHandler(file_handler)
    logger.setLevel(numeric_level)
    logger.propagate = False
    return logger
