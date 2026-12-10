"""Local rotating logs without prompts, student rows, or secrets."""
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

def configure_logging():
    log_dir=Path(__file__).resolve().parents[1]/"logs"
    log_dir.mkdir(parents=True,exist_ok=True)
    handler=RotatingFileHandler(log_dir/"campus_placement.log",maxBytes=1_000_000,backupCount=3,encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    root=logging.getLogger()
    if not any(isinstance(h,RotatingFileHandler) and getattr(h,"baseFilename","").endswith("campus_placement.log") for h in root.handlers):
        root.addHandler(handler)
    root.setLevel(logging.INFO)
