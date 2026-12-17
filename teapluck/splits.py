"""Time-aware train/validation/test split ("Split A").

Train 2017-2019, validate 2020, test 2021. Splitting by whole years keeps
future months out of training. The function refuses overlapping, unordered
or unassigned years rather than silently dropping rows.

Run from the project root:  python -m teapluck.splits
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from teapluck.loaders import load_merged

TRAIN_YEARS = (2017, 2018, 2019)
VAL_YEARS = (2020,)
TEST_YEARS = (2021,)


@dataclass(frozen=True)
class Split:
    train: pd.DataFrame
    val: pd.DataFrame
    test: pd.DataFrame


def split_by_year(
    df: pd.DataFrame,
    train_years=TRAIN_YEARS,
    val_years=VAL_YEARS,
    test_years=TEST_YEARS,
) -> Split:
    if "year" not in df.columns:
        raise ValueError("dataframe needs a 'year' column")

    years = [*train_years, *val_years, *test_years]
    if len(set(years)) != len(years):
        raise ValueError("a year appears in more than one split")
    if not (max(train_years) < min(val_years) and max(val_years) < min(test_years)):
        raise ValueError("splits must be chronological: train < validation < test")

    unassigned = sorted(set(df["year"]) - set(years))
    if unassigned:
        raise ValueError(f"years not assigned to any split: {unassigned}")

    def part(ys):
        return df[df["year"].isin(ys)].reset_index(drop=True)

    return Split(train=part(train_years), val=part(val_years), test=part(test_years))


def split_summary(split: Split) -> pd.DataFrame:
    """Row counts per centre and split (useful evidence for the IPD)."""
    parts = {"train": split.train, "val": split.val, "test": split.test}
    counts = pd.concat(
        {name: df.groupby("centre").size() for name, df in parts.items()}, axis=1
    )
    return counts.fillna(0).astype(int)


if __name__ == "__main__":
    s = split_by_year(load_merged())
    print(split_summary(s))