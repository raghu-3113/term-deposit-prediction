"""Input contract for the comma-separated copy of UCI Bank Marketing."""

import hashlib
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "dataset.csv"
SHA256 = "bb45add91d4e02870fcde28ee4f913b78268a5aa6051e8fbe2c3e16010404355"
DOMAINS = {
    "contact": ("cellular", "telephone"),
    "month": ("mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"),
    "day_of_week": ("mon", "tue", "wed", "thu", "fri"),
    "poutcome": ("nonexistent", "failure", "success"),
}
NUMERIC = ["campaign", "euribor3m"]
# Explicit allowlist. Post-call duration and personal attributes stay in descriptive analysis.
FEATURES = [*DOMAINS, *NUMERIC]


def validate(frame: pd.DataFrame) -> None:
    """Reject invalid inputs instead of silently recoding them as negative outcomes."""
    required = [*FEATURES, "y"]
    missing = set(required) - set(frame)
    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")
    if frame.empty or frame[required].isna().any().any():
        raise ValueError("Expected non-empty records with complete model inputs")
    if set(frame.y) != {"yes", "no"}:
        raise ValueError("Expected both yes and no targets")
    for name, values in DOMAINS.items():
        if not frame[name].isin(values).all():
            raise ValueError(f"Unexpected category in {name}")
    for name in NUMERIC:
        if not pd.api.types.is_numeric_dtype(frame[name]) or not np.isfinite(frame[name]).all():
            raise ValueError(f"Expected finite numbers in {name}")
    if (frame.campaign < 1).any() or (frame.campaign % 1 != 0).any():
        raise ValueError("Expected positive integer campaign counts")


def load_data(path: Path = DATASET) -> pd.DataFrame:
    """Verify the reference snapshot and retain source order for the drift diagnostic."""
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA256:
        raise ValueError("Dataset checksum mismatch. Restore dataset.csv before training.")
    frame = pd.read_csv(path)
    validate(frame)
    return frame.drop_duplicates(ignore_index=True)
