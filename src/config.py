"""Load local .env values once without logging or exposing secrets."""
from pathlib import Path
import os

ROOT=Path(__file__).resolve().parents[1]

def load_local_env() -> None:
    path=ROOT/".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        value=line.strip()
        if not value or value.startswith("#") or "=" not in value:
            continue
        key,setting=value.split("=",1)
        os.environ.setdefault(key.strip(),setting.strip().strip('"').strip("'"))
