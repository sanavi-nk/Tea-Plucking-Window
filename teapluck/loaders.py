"""Load and validate the TRI datasets used in the plucking-window project.

Raw tables live in data/raw/tri_reports/ (hand-extracted from the TRI annual
reports, 2017-2021, page-checked). The merged table in data/processed/ is
derived from them. Loaders validate the schema and keys and apply only the
documented data-quality fixes; they never invent or impute values.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_TRI_REPORTS = PROJECT_ROOT / "data" / "raw" / "tri_reports"
PROCESSED = PROJECT_ROOT / "data" / "processed"

AGROMET_PATH = RAW_TRI_REPORTS / "tri_agromet_monthly_2017_2021.csv"
GREEN_LEAF_PATH = RAW_TRI_REPORTS / "tri_centre_monthly_green_leaf_2017_2021.csv"
MERGED_PATH = PROCESSED / "tri_leaf_weather_merged_2017_2021.csv"

WEATHER_COLUMNS = [
    "tmax_c", "tmin_c", "tmean_c", "rh_0830_pct", "rh_1530_pct",
    "sunshine_h_per_day", "rainfall_mm", "wet_days", "evap_mm_month",
]
LEAF_COLUMNS = [
    "green_leaf_kg", "price_rs_per_kg", "plucking_area_ha", "green_leaf_kg_per_ha",
]

# Documented in data/TRI_annual_reports_2017_2021_data_index.md:
# Kandy June Tmin for 2017-2019 (27.3, 26.6, 28.0 C) is almost certainly a typo.
_KANDY_PATTERN = r"kandy|hantane"
_KANDY_TYPO_YEARS = (2017, 2018, 2019)


class DataValidationError(ValueError):
    """Raised when a dataset does not match the expected structure."""


def _load(path, default, required, numeric, keys):
    path = Path(path) if path is not None else default
    if not path.is_file():
        raise FileNotFoundError(f"Dataset not found: {path}")

    df = pd.read_csv(path)

    missing = [c for c in required if c not in df.columns]
    if missing:
        raise DataValidationError(f"{path.name}: missing columns {missing}")

    for col in numeric:
        df[col] = pd.to_numeric(df[col], errors="raise")

    if df[["year", "month"]].isna().any().any():
        raise DataValidationError(f"{path.name}: year/month contain blanks")
    df["year"] = df["year"].astype(int)
    df["month"] = df["month"].astype(int)
    if not df["month"].between(1, 12).all():
        raise DataValidationError(f"{path.name}: month outside 1-12")

    dup = df.duplicated(subset=keys, keep=False)
    if dup.any():
        raise DataValidationError(
            f"{path.name}: {int(dup.sum())} rows share a duplicate key {keys}"
        )

    df["date"] = pd.to_datetime({"year": df["year"], "month": df["month"], "day": 1})
    return df.sort_values([keys[0], "date"]).reset_index(drop=True)


def load_agromet(path=None) -> pd.DataFrame:
    """Monthly weather for the TRI agro-met stations (one row per station-month)."""
    required = [
        "station", "region", "elevation_m", "year", "month", *WEATHER_COLUMNS,
        "evap_as_reported", "qc_flag", "pdf_page",
    ]
    numeric = ["year", "month", "elevation_m", *WEATHER_COLUMNS]
    df = _load(path, AGROMET_PATH, required, numeric, ["station", "year", "month"])
    return _blank_kandy_june_tmin(df)


def load_green_leaf(path=None) -> pd.DataFrame:
    """Monthly green-leaf harvest for the TRI centres' plucking fields."""
    required = [
        "year", "centre", "month", *LEAF_COLUMNS, "income_rs", "pdf_page",
    ]
    numeric = ["year", "month", *LEAF_COLUMNS, "income_rs"]
    return _load(path, GREEN_LEAF_PATH, required, numeric, ["centre", "year", "month"])


def load_merged(path=None) -> pd.DataFrame:
    """Harvest joined to same-site weather for the same month and previous month.

    NOTE: this is read as-is. It is rebuilt from the cleaned raw tables in a
    later commit so the documented QC fixes apply here too.
    """
    lag_columns = [f"{c}_lag1" for c in WEATHER_COLUMNS]
    required = ["year", "centre", "month", *LEAF_COLUMNS, *WEATHER_COLUMNS, *lag_columns]
    numeric = ["year", "month", *LEAF_COLUMNS, *WEATHER_COLUMNS, *lag_columns]
    return _load(path, MERGED_PATH, required, numeric, ["centre", "year", "month"])


def _blank_kandy_june_tmin(df: pd.DataFrame) -> pd.DataFrame:
    """Set the known-typo Kandy June Tmin values to missing (NaN)."""
    place = df["station"].astype(str) + " " + df["region"].astype(str)
    mask = (
        place.str.contains(_KANDY_PATTERN, case=False, regex=True)
        & (df["month"] == 6)
        & df["year"].isin(_KANDY_TYPO_YEARS)
    )
    df.loc[mask, "tmin_c"] = float("nan")
    return df