"""Regression tests for provenance, split isolation and the published artifact."""

import json

import numpy as np
import pandas as pd
import pytest

from deposit.build import OUTPUT, build
from deposit.data import FEATURES, SHA256, load_data, validate
from deposit.model import splits, threshold_counts


@pytest.fixture(scope="module")
def data():
    return load_data()


def test_source_and_features(data):
    assert len(data) == 41176
    assert data.y.eq("yes").sum() == 4639
    assert not data.duplicated().any()
    assert set(FEATURES) == {"contact", "day_of_week", "month", "campaign", "euribor3m", "poutcome"}


def test_reject_unverified_data(tmp_path):
    path = tmp_path / "dataset.csv"
    path.write_text("campaign,y\n1,no")
    with pytest.raises(ValueError, match="checksum"):
        load_data(path)


@pytest.mark.parametrize(
    "column, value",
    [
        ("month", "jan"),
        ("campaign", 0),
        ("campaign", 1.5),
        ("euribor3m", np.inf),
        ("y", "maybe"),
        ("contact", None),
    ],
)
def test_invalid_inputs(data, column, value):
    sample = data.iloc[:1000].copy().astype({"campaign": float})
    sample.loc[0, column] = value
    with pytest.raises(ValueError):
        validate(sample)


def test_missing_columns(data):
    with pytest.raises(ValueError, match="Missing"):
        validate(data.drop(columns=["contact"]))


def test_disjoint_groups(data):
    x = data[FEATURES]
    y = data.y.eq("yes")
    train, test = next(splits(x, y))
    assert set(x.iloc[train].euribor3m).isdisjoint(x.iloc[test].euribor3m)
    dev = x.iloc[train]
    for fit, valid in splits(dev, y.iloc[train], 4):
        assert set(dev.iloc[fit].euribor3m).isdisjoint(dev.iloc[valid].euribor3m)


def test_threshold_is_inclusive():
    rows = threshold_counts(pd.Series([True, False, True]), np.array([0.2, 0.21, 0.01]))
    assert rows[0] == {"calls": 3, "hits": 2}
    assert rows[19] == {"calls": 2, "hits": 1}
    assert rows[-1] == {"calls": 0, "hits": 0}


def test_rebuild_matches_published_artifact():
    published = json.loads(OUTPUT.read_text())
    assert published["dataset"] == SHA256

    # Normalize the last few digits for BLAS differences across operating systems.
    def normalize(obj):
        return json.loads(json.dumps(obj), parse_float=lambda value: round(float(value), 7))

    assert normalize(build()) == normalize(published)
    for sample in published["history"].values():
        for groups in sample["groups"].values():
            for key in ["hits", "calls"]:
                assert sum(group[key] for group in groups.values()) == sample[key]
