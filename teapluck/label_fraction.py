"""Label-scarcity experiment for RQ2: how does performance fall as labels drop?

Training labels are subsampled (stratified by centre, at least MIN_PER_CENTRE
rows per centre) from the TRAINING split only. Validation and test rows are
never subsampled. Deniyaya is excluded from evaluation: it has no training
data and its plucking area (0.12 ha) is flagged as suspect, which inflates
kg/ha by 5-16x.

Run from the project root:  python -m teapluck.label_fraction
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from teapluck.baselines import TARGET, make_baselines, make_regularised_baselines, make_residual_baselines, score
from teapluck.loaders import PROJECT_ROOT, load_merged
from teapluck.splits import Split, split_by_year

FRACTIONS = (1.0, 0.5, 0.25, 0.1, 0.05)
N_SEEDS = 20
MIN_PER_CENTRE = 2
EXCLUDED_CENTRES = ("Deniyaya",)
RESULTS_DIR = PROJECT_ROOT / "results"


def subsample_labels(train, fraction, seed, min_per_centre=MIN_PER_CENTRE) -> pd.DataFrame:
    """Keep `fraction` of the labelled rows, stratified by centre."""
    if not 0 < fraction <= 1:
        raise ValueError("fraction must be in (0, 1]")
    if fraction == 1.0:
        return train.copy().reset_index(drop=True)

    rng = np.random.default_rng(seed)
    parts = []
    for _, group in train.groupby("centre"):
        k = min(len(group), max(min_per_centre, round(fraction * len(group))))
        chosen = np.sort(rng.choice(len(group), size=k, replace=False))
        parts.append(group.iloc[chosen])
    return pd.concat(parts).reset_index(drop=True)


def evaluation_parts(split: Split) -> dict:
    test = split.test[~split.test["centre"].isin(EXCLUDED_CENTRES)]
    return {"val": split.val, "test": test}


def run_label_fraction(split, fractions=FRACTIONS, seeds=range(N_SEEDS), model_factory=make_baselines
) -> pd.DataFrame:
    train = split.train.dropna(subset=[TARGET])
    parts = evaluation_parts(split)
    rows = []
    for fraction in fractions:
        run_seeds = (0,) if fraction == 1.0 else tuple(seeds)   # 100% is deterministic
        for seed in run_seeds:
            subset = subsample_labels(train, fraction, seed)
            for model in model_factory():
                model.fit(subset)
                for label, part in parts.items():
                    part = part.dropna(subset=[TARGET])
                    rows.append(
                        {
                            "model": model.name,
                            "fraction": fraction,
                            "seed": seed,
                            "n_train": len(subset),
                            "subset": label,
                            **score(part[TARGET], model.predict(part)),
                        }
                    )
    return pd.DataFrame(rows)


def summarise(runs: pd.DataFrame) -> pd.DataFrame:
    summary = (
        runs.groupby(["model", "subset", "fraction"])
        .agg(
            runs=("seed", "count"),
            n_train=("n_train", "mean"),
            mae_mean=("mae", "mean"),
            mae_std=("mae", "std"),
            rmse_mean=("rmse", "mean"),
        )
        .reset_index()
    )
    full = summary[summary["fraction"] == 1.0].set_index(["model", "subset"])["mae_mean"]
    summary["mae_vs_full"] = [
        row.mae_mean / full[(row.model, row.subset)] for row in summary.itertuples()
    ]
    return summary

if __name__ == "__main__":
    import sys

    options = {
        "--regularised": (make_regularised_baselines, "_regularised"),
        "--residual": (make_residual_baselines, "_residual"),
    }
    factory, suffix = make_baselines, ""
    for flag, (maker, tag) in options.items():
        if flag in sys.argv:
            factory, suffix = maker, tag

    runs = run_label_fraction(split_by_year(load_merged()), model_factory=factory)
    summary = summarise(runs)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    runs.to_csv(RESULTS_DIR / f"label_fraction_split_a{suffix}_runs.csv", index=False)
    summary.to_csv(RESULTS_DIR / f"label_fraction_split_a{suffix}_summary.csv", index=False)
    for subset in ("val", "test"):
        table = summary[summary["subset"] == subset].pivot(
            index="fraction", columns="model", values="mae_mean"
        )
        print(f"\nMean MAE by label fraction ({subset}):")
        print(table.sort_index(ascending=False).round(1).to_string())