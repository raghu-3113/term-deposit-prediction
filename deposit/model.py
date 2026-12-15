"""Fold-local preprocessing, comparison and evaluation for pre-call scoring."""

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler

from .data import DOMAINS, FEATURES

SEED = 42
SELECTED = "Logistic regression (C=0.1)"


def pipeline(classifier=None) -> Pipeline:
    """Encode labels without imposing an order. Dampen the long tail of attempt counts."""
    transform = ColumnTransformer(
        [
            (
                "categories",
                OneHotEncoder(handle_unknown="ignore", sparse_output=False),
                list(DOMAINS),
            ),
            ("attempt", make_pipeline(FunctionTransformer(np.log), StandardScaler()), ["campaign"]),
            ("rate", StandardScaler(), ["euribor3m"]),
        ]
    )
    if classifier is None:
        classifier = LogisticRegression(C=0.1, max_iter=1000, tol=1e-8)
    return Pipeline([("features", transform), ("classifier", classifier)])


def splits(x: pd.DataFrame, y: pd.Series, folds: int = 5):
    """Keep identical market rates (and thus identical feature vectors) in one partition."""
    cv = StratifiedGroupKFold(n_splits=folds, shuffle=True, random_state=SEED)
    return cv.split(x, y, groups=x.euribor3m)


def scores(y: pd.Series, probability: np.ndarray) -> dict:
    return {
        "roc": roc_auc_score(y, probability),
        "ap": average_precision_score(y, probability),
        "brier": brier_score_loss(y, probability),
        "observed": float(y.mean()),
        "predicted": float(probability.mean()),
        "rows": len(y),
    }


def compare(x: pd.DataFrame, y: pd.Series) -> dict:
    """Compare candidates only on development folds. Lower Brier scores are better."""
    models = {
        "Constant prevalence": None,
        "Logistic regression (C=0.01)": pipeline(LogisticRegression(C=0.01, max_iter=1000)),
        SELECTED: pipeline(),
        "Logistic regression (C=1)": pipeline(LogisticRegression(C=1, max_iter=1000)),
        "Gradient boosting": pipeline(
            HistGradientBoostingClassifier(
                max_iter=70, max_leaf_nodes=12, early_stopping=False, random_state=SEED
            )
        ),
    }
    folds = list(splits(x, y, 4))
    report = {}
    for name, model in models.items():
        results = []
        for train, valid in folds:
            if model is None:
                p = np.full(len(valid), y.iloc[train].mean())
            else:
                fitted = clone(model).fit(x.iloc[train], y.iloc[train])
                p = fitted.predict_proba(x.iloc[valid])[:, 1]
            results.append(scores(y.iloc[valid], p))
        report[name] = {
            key: float(np.mean([row[key] for row in results])) for key in ("roc", "ap", "brier")
        }
    return report


def threshold_counts(y: pd.Series, probability: np.ndarray) -> list[dict]:
    """Store counts only, so the interactive planner never needs row-level predictions."""
    counts = []
    for percent in range(1, 101):
        selected = probability >= percent / 100
        counts.append({"calls": int(selected.sum()), "hits": int(y[selected].sum())})
    return counts


def evaluate(data: pd.DataFrame) -> tuple[Pipeline, pd.DataFrame, dict]:
    x, y = data[FEATURES], data.y.eq("yes")
    train, test = next(splits(x, y))
    dev, labels = x.iloc[train], y.iloc[train]
    comparison = compare(dev, labels)
    fitted = pipeline().fit(dev, labels)
    p = fitted.predict_proba(x.iloc[test])[:, 1]
    actual = y.iloc[test]
    # A separate refit probes distribution shift. It never supplies the browser weights.
    boundary = int(0.8 * len(data))
    earlier = pipeline().fit(x.iloc[:boundary], y.iloc[:boundary])
    later = earlier.predict_proba(x.iloc[boundary:])[:, 1]
    return (
        fitted,
        dev,
        {
            "comparison": comparison,
            "selected": SELECTED,
            "trainRows": len(train),
            "holdout": scores(actual, p),
            "positives": int(actual.sum()),
            "baseline": scores(actual, np.full(len(test), labels.mean())),
            "thresholds": threshold_counts(actual, p),
            "later": scores(y.iloc[boundary:], later),
        },
    )
