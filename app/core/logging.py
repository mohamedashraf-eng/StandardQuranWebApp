import logging
import os
import sys
from pathlib import Path
from colorlog import ColoredFormatter

# Configuration
LOG_DIR = ".logs"
LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)-12s | %(message)s"
COLOR_FORMAT = "%(log_color)s%(asctime)s | %(levelname)-8s | %(name)-12s | %(message)s%(reset)s"

def get_logger(module_name: str):
    """
    Creates a child logger that outputs to both console (colors) 
    and a module-specific file (plain text).
    """
    
    # 1. Ensure the log directory exists
    log_path = Path(LOG_DIR)
    log_path.mkdir(exist_ok=True)

    logger = logging.getLogger(module_name)
    logger.setLevel(logging.DEBUG)
    
    # Prevent duplicate logs if the logger is retrieved multiple times
    if logger.hasHandlers():
        logger.handlers.clear()

    # 2. Console Handler (with Colors)
    console_handler = logging.StreamHandler(sys.stdout)
    console_formatter = ColoredFormatter(
        COLOR_FORMAT,
        datefmt="%Y-%m-%d %H:%M:%S",
        log_colors={
            'DEBUG':    'cyan',
            'INFO':     'green',
            'WARNING':  'yellow',
            'ERROR':    'red',
            'CRITICAL': 'red,bg_white',
        }
    )
    console_handler.setFormatter(console_formatter)
    logger.addHandler(console_handler)

    # 3. File Handler (Plain text, specific to the module)
    file_filename = f"{module_name.split('.')[-1]}.log"
    file_handler = logging.FileHandler(log_path / file_filename)
    file_formatter = logging.Formatter(LOG_FORMAT, datefmt="%Y-%m-%d %H:%M:%S")
    file_handler.setFormatter(file_formatter)
    logger.addHandler(file_handler)

    return logger