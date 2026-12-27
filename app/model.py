"""Loads the trained model and gives a risk score from 0 to 1."""
import json
import os
from pathlib import Path

import numpy as np

from .features import FEATURES


class Model:
    def __init__(self, path):
        import lightgbm as lgb

        self.booster = lgb.Booster(model_file=str(path))
        meta = json.loads(path.with_suffix(".json").read_text())
        self.threshold, self.version = meta["threshold"], meta["version"]

    def score(self, features):
        row = np.array([[features[name] for name in FEATURES]], dtype=float)
        return float(self.booster.predict(row)[0])


def load(name="model"):
    """Returns None if there is no usable model. The rules then decide alone."""
    path = Path(os.getenv("MODEL_DIR", "models")) / f"{name}.txt"
    if not path.exists():
        return None
    try:
        return Model(path)
    except Exception as error:  # a broken model must not stop payments
        print(f"Could not load {path}: {error}")
        return None
