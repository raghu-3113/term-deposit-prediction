"""Build the static application's versioned, non-executable model and aggregate data."""

import argparse
import json
import logging
from pathlib import Path

import pandas as pd
import sklearn
from sklearn.pipeline import Pipeline
from threadpoolctl import threadpool_limits

from .data import DOMAINS, NUMERIC, ROOT, SHA256, load_data
from .model import evaluate

OUTPUT = ROOT / "docs" / "model.json"


def export_weights(model: Pipeline, train: pd.DataFrame) -> dict:
    """Center each term on its training mean without changing the linear predictor."""
    prep = model["features"]
    classifier = model["classifier"]
    coefficients = classifier.coef_[0]
    center = prep.transform(train).mean(axis=0) * coefficients
    bias = float(classifier.intercept_[0] + center.sum())
    effects = {}
    offset = 0
    for key, labels in zip(
        DOMAINS, prep.named_transformers_["categories"].categories_, strict=True
    ):
        stop = offset + len(labels)
        values = coefficients[offset:stop] - center[offset:stop].sum()
        mapping = dict(zip(labels, values.tolist(), strict=True))
        effects[key] = {label: mapping[label] for label in DOMAINS[key]}
        offset = stop
    scalers = [prep.named_transformers_["attempt"][-1], prep.named_transformers_["rate"]]
    numeric = {}
    for i, (key, scaler) in enumerate(zip(NUMERIC, scalers, strict=True), start=offset):
        numeric[key] = {
            "mean": float(scaler.mean_[0]),
            "weight": float(coefficients[i] / scaler.scale_[0]),
            "min": float(train[key].min()),
            "max": float(train[key].max()),
        }
    # A rate far from any observed value for that month deserves a warning.
    rates = {k: sorted(v.unique().tolist()) for k, v in train.groupby("month").euribor3m}
    return {"bias": bias, "effects": effects, "numeric": numeric, "rates": rates}


def summaries(data: pd.DataFrame) -> dict:
    """Aggregate observed conversions for the channel filters, independent of predictions."""
    result = {}
    for channel in ("all", *DOMAINS["contact"]):
        sample = data if channel == "all" else data[data.contact == channel]
        groups = {}
        for field in ("month", "day_of_week", "poutcome"):
            rows = {}
            for label in DOMAINS[field]:
                outcomes = sample.loc[sample[field] == label, "y"]
                rows[label] = {"calls": len(outcomes), "hits": int(outcomes.eq("yes").sum())}
            groups[field] = rows
        result[channel] = {
            "calls": len(sample),
            "hits": int(sample.y.eq("yes").sum()),
            "groups": groups,
        }
    return result


@threadpool_limits.wrap(limits=1)
def build() -> dict:
    data = load_data()
    fitted, train, report = evaluate(data)
    return {
        "version": "1.0",
        "dataset": SHA256,
        "sklearn": sklearn.__version__,
        "model": export_weights(fitted, train),
        "report": report,
        "history": summaries(data),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    artifact = build()
    payload = json.dumps(artifact, allow_nan=False, indent=2) + "\n"
    args.output.write_text(payload, encoding="utf-8")
    logging.info("Wrote %s. Grouped holdout %s", args.output, artifact["report"]["holdout"])


if __name__ == "__main__":
    main()
