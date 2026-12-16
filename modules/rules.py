"""Loads the JSON rule files from the data folder."""
import json
from functools import lru_cache

import config


@lru_cache(maxsize=None)
def load_rules(name: str) -> dict:
    return json.loads((config.DATA_DIR / name).read_text(encoding="utf-8"))
