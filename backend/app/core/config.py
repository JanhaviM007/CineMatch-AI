from __future__ import annotations

from pathlib import Path
import yaml

BASE_DIR = Path(__file__).resolve().parents[2]
PARAMS_PATH = BASE_DIR / 'params.yaml'


def load_params() -> dict:
    with PARAMS_PATH.open('r', encoding='utf-8') as f:
        return yaml.safe_load(f)


PARAMS = load_params()
