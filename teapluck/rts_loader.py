"""Loader for the RTS daily green-leaf collection records (Hidellana factory).

Raw file: data/raw/rts/daily_tea_collections.xlsx  (git-ignored, confidential).

Receipts are aggregated to ONE ROW PER DAY (optionally per day and field once
field numbers arrive). Personal and commercial columns (collector, company,
route, supplier) are dropped on load and never leave this function.

Caveat: moisture_deduction_kg reflects a changing recording practice (zero on
every day in 2020-2022), so it is kept for transparency but is NOT a weather
label.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from teapluck.loaders import PROJECT_ROOT, DataValidationError

RTS_PATH = PROJECT_ROOT / "data" / "raw" / "rts" / "daily_tea_collections.xlsx"

REQUIRED_COLUMNS = [
    "Collecting Date", "Receipt Number", "Gross Weight", "Bag Deduction",
    "Moisture Deduction", "Other Deduction", "Net Weight",
]
_RENAME = {
    "Gross Weight": "gross_kg",
    "Bag Deduction": "bag_deduction_kg",
    "Moisture Deduction": "moisture_deduction_kg",
    "Other Deduction": "other_deduction_kg",
    "Net Weight": "net_kg",
}
SUM_COLUMNS = list(_RENAME.values())


def load_rts_daily(path: Path = RTS_PATH, by: str | None = None) -> pd.DataFrame:
    """One row per day (or per day and `by` column, e.g. a field id)."""
    raw = pd.read_excel(path)
    raw.columns = [str(c).strip() for c in raw.columns]

    missing = [c for c in REQUIRED_COLUMNS if c not in raw.columns]
    if missing:
        raise DataValidationError(f"RTS file is missing columns: {missing}")
    if by is not None and by not in raw.columns:
        raise DataValidationError(f"grouping column {by!r} not in RTS file")

    raw["Collecting Date"] = pd.to_datetime(raw["Collecting Date"], errors="coerce")
    if raw["Collecting Date"].isna().any():
        raise DataValidationError("unparseable Collecting Date values")
    for col in ["Gross Weight", "Bag Deduction", "Moisture Deduction",
                "Other Deduction", "Net Weight"]:
        raw[col] = pd.to_numeric(raw[col], errors="raise")
        if (raw[col] < 0).any():
            raise DataValidationError(f"negative values in {col}")
    if raw["Receipt Number"].duplicated().any():
        raise DataValidationError("duplicate receipt numbers")
    expected = (raw["Gross Weight"] - raw["Bag Deduction"]
                - raw["Moisture Deduction"] - raw["Other Deduction"])
    if (expected != raw["Net Weight"]).any():
        raise DataValidationError("net weight != gross minus deductions")

    raw = raw.rename(columns=_RENAME)
    raw["date"] = raw["Collecting Date"].dt.normalize()
    keys = ["date"] + ([by] if by else [])
    keep = keys + SUM_COLUMNS + ["Receipt Number"]
    grouped = raw[keep].groupby(keys, as_index=False).agg(
        {**{c: "sum" for c in SUM_COLUMNS}, "Receipt Number": "count"}
    ).rename(columns={"Receipt Number": "receipts"})
    return grouped.sort_values(keys).reset_index(drop=True)


def calendar_frame(daily: pd.DataFrame) -> pd.DataFrame:
    """Reindex an estate-level daily frame onto the full calendar.

    Missing days stay NaN (never filled with zero: closures are not zero yield).
    `observed` marks real records; `is_sunday` explains most gaps.
    """
    if daily["date"].duplicated().any():
        raise DataValidationError("calendar_frame needs one row per date")
    full = pd.date_range(daily["date"].min(), daily["date"].max(), freq="D")
    out = daily.set_index("date").reindex(full).rename_axis("date").reset_index()
    out["observed"] = out["net_kg"].notna()
    out["is_sunday"] = out["date"].dt.day_of_week == 6
    return out
