import logging
import os
import weakref


def new_logger(name: str, task_id: str) -> logging.Logger:
    logger = logging.Logger(name)
    # FileHandler does not create the folder; the loggers of one task share it.
    os.makedirs(f"./runs/{task_id}", exist_ok=True)
    handler = logging.FileHandler(f"./runs/{task_id}/{name}.log")
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    
    weakref.finalize(logger, handler.close)
    return logger
