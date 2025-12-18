import logging
import os
from rich.logging import RichHandler

def setup_logger(name: str, level: str = "INFO", save_to_file: bool = True, file_path: str = "logs/assistant.log"):
    # Ensure logs directory exists
    os.makedirs(os.path.dirname(file_path), exist_ok=True)

    # Convert string level to logging level
    numeric_level = getattr(logging, level.upper(), logging.INFO)

    # Create logger
    logger = logging.getLogger(name)
    logger.setLevel(numeric_level)

    # Prevent duplicate handlers
    if logger.handlers:
        return logger

    # Console handler using Rich
    console_handler = RichHandler(rich_tracebacks=True)
    console_handler.setLevel(numeric_level)
    
    formatter = logging.Formatter('%(message)s')
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # File handler
    if save_to_file:
        file_handler = logging.FileHandler(file_path, encoding='utf-8')
        file_handler.setLevel(numeric_level)
        file_formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        file_handler.setFormatter(file_formatter)
        logger.addHandler(file_handler)

    return logger

