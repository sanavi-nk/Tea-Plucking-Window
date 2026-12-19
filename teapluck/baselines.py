"""Baseline models for monthly green-leaf yield (kg per hectare).

All baselines are fitted on the training split only. Missing weather values
are imputed with training-set medians inside the sklearn pipeline, so no
information from validation or test rows leaks into fitting.

Run from the project root:  python -m teapluck.baselines
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from teapluck.loaders import PROJECT_ROOT, WEATHER_COLUMNS, load_merged
from teapluck.merge import LAG_COLUMNS
from teapluck.splits import Split, split_by_year

TARGET = "green_leaf_kg_per_ha"
NUMERIC_FEATURES = [*WEATHER_COLUMNS, *LAG_COLUMNS, "month_sin", "month_cos"]
FEATURES = [*NUMERIC_FEATURES, "centre"]
RESULTS_PATH = PROJECT_ROOT / "results" / "baselines_split_a.csv"


def add_season_features(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    angle = 2 * np.pi * out["month"] / 12
    out["month_sin"] = np.sin(angle)
    out["month_cos"] = np.cos(angle)
    return out


class CentreMean:
    """Predict each centre's mean training yield (global mean for unseen centres)."""

    name = "centre_mean"

    def fit(self, df: pd.DataFrame):
        self.by_centre_ = df.groupby("centre")[TARGET].mean().to_dict()
        self.global_ = float(df[TARGET].mean())
        return self

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        return np.array([self.by_centre_.get(c, self.global_) for c in df["centre"]])


class SeasonalClimatology:
    """Predict the centre's mean yield for the same calendar month.

    Falls back to the centre mean, then the all-centre mean for that month
    (unseen centres), then the global mean.
    """

    name = "seasonal_climatology"

    def fit(self, df: pd.DataFrame):
        self.by_centre_month_ = df.groupby(["centre", "month"])[TARGET].mean().to_dict()
        self.by_centre_ = df.groupby("centre")[TARGET].mean().to_dict()
        self.by_month_ = df.groupby("month")[TARGET].mean().to_dict()
        self.global_ = float(df[TARGET].mean())
        return self

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        preds = []
        for centre, month in zip(df["centre"], df["month"]):
            value = self.by_centre_month_.get(
                (centre, month),
                self.by_centre_.get(centre, self.by_month_.get(month, self.global_)),
            )
            preds.append(value)
        return np.array(preds)


class SklearnBaseline:
    """Weather + season + centre features into an sklearn regressor."""

    def __init__(self, name: str, estimator, scale: bool):
        self.name = name
        self.estimator = estimator
        self.scale = scale

    def _pipeline(self) -> Pipeline:
        numeric_steps = [("impute", SimpleImputer(strategy="median"))]
        if self.scale:
            numeric_steps.append(("scale", StandardScaler()))
        pre = ColumnTransformer(
            [
                ("num", Pipeline(numeric_steps), NUMERIC_FEATURES),
                ("centre", OneHotEncoder(handle_unknown="ignore"), ["centre"]),
            ]
        )
        return Pipeline([("pre", pre), ("model", self.estimator)])

    def fit(self, df: pd.DataFrame):
        df = add_season_features(df)
        self.pipe_ = self._pipeline().fit(df[FEATURES], df[TARGET])
        return self

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        return self.pipe_.predict(add_season_features(df)[FEATURES])


def make_baselines() -> list:
    return [
        CentreMean(),
        SeasonalClimatology(),
        SklearnBaseline("ridge_weather", Ridge(alpha=1.0), scale=True),
        SklearnBaseline(
            "random_forest_weather",
            RandomForestRegressor(n_estimators=300, random_state=0, n_jobs=-1),
            scale=False,
        ),
    ]


def score(y_true, y_pred) -> dict:
    err = np.asarray(y_true, dtype=float) - np.asarray(y_pred, dtype=float)
    return {"mae": float(np.mean(np.abs(err))), "rmse": float(np.sqrt(np.mean(err**2)))}


def evaluate_baselines(split: Split, models=None) -> pd.DataFrame:
    """Fit every model on train; score on val, test, and test without Deniyaya.

    Deniyaya has no training data (2021 only) and a flagged plucking area, so
    the headline test number is also reported without it.
    """
    models = make_baselines() if models is None else models
    train = split.train.dropna(subset=[TARGET])
    subsets = {
        "val": split.val,
        "test": split.test,
        "test_excl_Deniyaya": split.test[split.test["centre"] != "Deniyaya"],
    }
    rows = []
    for model in models:
        model.fit(train)
        for label, part in subsets.items():
            part = part.dropna(subset=[TARGET])
            rows.append(
                {
                    "model": model.name,
                    "subset": label,
                    "n": len(part),
                    **score(part[TARGET], model.predict(part)),
                }
            )
    return pd.DataFrame(rows)

def make_regularised_baselines() -> list:
    """Stronger-regularised weather models, for a fair low-label comparison.

    Hyperparameters are a small fixed grid. Choose among them on VALIDATION
    results only; report TEST for the chosen setting.
    Shrinks toward the global mean (centre indicator is penalised); see make_residual_baselines for the fair variant.
    """
    return [
        SklearnBaseline("ridge_a10", Ridge(alpha=10.0), scale=True),
        SklearnBaseline("ridge_a100", Ridge(alpha=100.0), scale=True),
        SklearnBaseline("ridge_a1000", Ridge(alpha=1000.0), scale=True),
        SklearnBaseline(
            "random_forest_leaf5",
            RandomForestRegressor(
                n_estimators=300, min_samples_leaf=5, max_features=0.5,
                random_state=0, n_jobs=-1,
            ),
            scale=False,
        ),
    ]

class CentreResidual:
    """Predict the deviation from the centre's mean training yield.

    The centre mean is added back at prediction time, so regularisation shrinks
    toward the centre mean (a strong baseline) rather than the global mean.
    Unseen centres fall back to the global training mean.
    """

    def __init__(self, name: str, inner):
        self.name = name
        self.inner = inner

    def fit(self, df: pd.DataFrame):
        self.by_centre_ = df.groupby("centre")[TARGET].mean().to_dict()
        self.global_ = float(df[TARGET].mean())
        residual = df.copy()
        residual[TARGET] = df[TARGET] - df["centre"].map(self.by_centre_)
        self.inner.fit(residual)
        return self

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        base = np.array([self.by_centre_.get(c, self.global_) for c in df["centre"]])
        return base + self.inner.predict(df)


def make_residual_baselines() -> list:
    """Weather models on centre-demeaned yield. Pick among them on VALIDATION only."""
    ridge = lambda alpha: SklearnBaseline(f"ridge_a{alpha}", Ridge(alpha=alpha), scale=True)
    return [
        CentreResidual("resid_ridge_a1", ridge(1.0)),
        CentreResidual("resid_ridge_a10", ridge(10.0)),
        CentreResidual("resid_ridge_a100", ridge(100.0)),
        CentreResidual("resid_ridge_a1000", ridge(1000.0)),
        CentreResidual(
            "resid_rf_leaf3",
            SklearnBaseline(
                "rf",
                RandomForestRegressor(
                    n_estimators=300, min_samples_leaf=3, max_features=0.5,
                    random_state=0, n_jobs=-1,
                ),
                scale=False,
            ),
        ),
    ]

if __name__ == "__main__":
    results = evaluate_baselines(split_by_year(load_merged()))
    RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    results.to_csv(RESULTS_PATH, index=False)
    print(results.round(2).to_string(index=False))
    print(f"\nSaved to {RESULTS_PATH}")