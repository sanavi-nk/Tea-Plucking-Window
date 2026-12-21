"""Daily weather for the estate from the Open-Meteo historical (ERA5-family) API.

Why gridded reanalysis: no on-site station record exists for the RTS period.
It is validated against the TRI station tables before use (see the validation
step), so it is a proxy, not ground truth.

Privacy: the estate coordinates are NOT stored in the repository. They are read
from data/raw/rts/estate_location.json (git-ignored). Weather output goes to
data/raw/weather/ (git-ignored) and is reproducible by re-running this module.

Run from the project root:
    python -m teapluck.weather_fetch --start 2000-01-01
Attribution: Open-Meteo (Zippenfenig, 2023); ERA5 / ERA5-Land (Copernicus
Climate Change Service).
"""
from __future__ import annotations

import argparse
import json
import math
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import requests

from teapluck.loaders import PROJECT_ROOT, DataValidationError

API_URL = "https://archive-api.open-meteo.com/v1/archive"
DEFAULT_MODELS = "era5_land"
TIMEZONE = "Asia/Colombo"
AVAILABILITY_LAG_DAYS = 6          # ERA5 products trail real time by ~5 days

LOCATION_PATH = PROJECT_ROOT / "data" / "raw" / "rts" / "estate_location.json"
WEATHER_DIR = PROJECT_ROOT / "data" / "raw" / "weather"
WEATHER_PATH = WEATHER_DIR / "estate_daily_weather.csv"
META_PATH = WEATHER_DIR / "estate_daily_weather.meta.json"

# API variable -> our column. Only variables documented for the daily API.
DAILY_VARIABLES = {
    "temperature_2m_max": "tmax_c",
    "temperature_2m_min": "tmin_c",
    "precipitation_sum": "rainfall_mm",
    "sunshine_duration": "sunshine_s",
    "shortwave_radiation_sum": "radiation_mj_m2",
    "et0_fao_evapotranspiration": "evap_mm",
}
WEATHER_COLUMNS = [
    "tmax_c", "tmin_c", "tmean_approx_c", "rainfall_mm",
    "sunshine_h_per_day", "radiation_mj_m2", "evap_mm",
]

SRI_LANKA_LAT = (5.8, 9.9)
SRI_LANKA_LON = (79.4, 82.0)
MAX_ESTATE_SPREAD_M = 5000


def _metres(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (math.sin((p2 - p1) / 2) ** 2
         + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 2 * 6371000 * math.asin(math.sqrt(a))


def estate_centroid(points: list[tuple[float, float]]) -> tuple[float, float, float]:
    """Mean of block coordinates -> (lat, lon, max distance from centroid in m)."""
    if not points:
        raise DataValidationError("no estate coordinates given")
    for lat, lon in points:
        if not (SRI_LANKA_LAT[0] <= lat <= SRI_LANKA_LAT[1]
                and SRI_LANKA_LON[0] <= lon <= SRI_LANKA_LON[1]):
            raise DataValidationError(
                f"({lat}, {lon}) is outside Sri Lanka: check N/E order and typos"
            )
    lat = sum(p[0] for p in points) / len(points)
    lon = sum(p[1] for p in points) / len(points)
    spread = max(_metres(lat, lon, p[0], p[1]) for p in points)
    if spread > MAX_ESTATE_SPREAD_M:
        raise DataValidationError(f"block points spread over {spread:.0f} m: typo?")
    return lat, lon, spread


def load_estate_location(path: Path = LOCATION_PATH) -> tuple[float, float, float]:
    if not Path(path).exists():
        raise DataValidationError(
            f"{path} not found. Create it as JSON: "
            '{"points": [[lat, lon], [lat, lon], ...]} (decimal degrees, N/E)'
        )
    points = [tuple(map(float, p)) for p in json.loads(Path(path).read_text())["points"]]
    return estate_centroid(points)


def parse_response(payload: dict) -> pd.DataFrame:
    if payload.get("error"):
        raise DataValidationError(f"Open-Meteo error: {payload.get('reason')}")
    daily = payload.get("daily")
    if not daily or "time" not in daily:
        raise DataValidationError("response has no daily block")
    missing = [v for v in DAILY_VARIABLES if v not in daily]
    if missing:
        raise DataValidationError(f"response lacks variables: {missing}")
    n = len(daily["time"])
    if any(len(daily[v]) != n for v in DAILY_VARIABLES):
        raise DataValidationError("daily arrays differ in length")

    df = pd.DataFrame({"date": pd.to_datetime(daily["time"])})
    for api_name, col in DAILY_VARIABLES.items():
        df[col] = pd.to_numeric(pd.Series(daily[api_name]), errors="coerce")

    raw_cols = list(DAILY_VARIABLES.values())
    empty = [c for c in raw_cols if df[c].isna().all()]
    if empty:
        raise DataValidationError(
            f"no data returned for {empty}: try another model (e.g. --models era5)"
        )
    complete = df[raw_cols].notna().all(axis=1)       # trim not-yet-available tail
    df = df.loc[: complete[::-1].idxmax()].reset_index(drop=True)
    if df[raw_cols].isna().any().any():
        raise DataValidationError("gaps inside the returned weather series")

    df["sunshine_h_per_day"] = df["sunshine_s"] / 3600.0
    df["tmean_approx_c"] = (df["tmax_c"] + df["tmin_c"]) / 2.0   # not a true 24h mean
    return df[["date"] + WEATHER_COLUMNS]


def fetch_daily_weather(lat, lon, start, end, models=DEFAULT_MODELS, get=requests.get):
    params = {
        "latitude": round(lat, 4), "longitude": round(lon, 4),
        "start_date": start, "end_date": end,
        "daily": ",".join(DAILY_VARIABLES), "timezone": TIMEZONE, "models": models,
    }
    resp = get(API_URL, params=params, timeout=120)
    try:
        payload = resp.json()
    except ValueError:
        raise DataValidationError(f"non-JSON response (HTTP {resp.status_code})")
    if resp.status_code != 200 and not payload.get("error"):
        raise DataValidationError(f"HTTP {resp.status_code}")
    df = parse_response(payload)
    grid_lat, grid_lon = payload.get("latitude"), payload.get("longitude")
    meta = {
        "models": models, "requested_start": start, "requested_end": end,
        "first_date": str(df["date"].min().date()), "last_date": str(df["date"].max().date()),
        "rows": len(df), "elevation_m": payload.get("elevation"),
        "grid_cell_offset_m": (
            round(_metres(lat, lon, grid_lat, grid_lon)) if grid_lat is not None else None
        ),
        "source": "Open-Meteo archive API; ERA5/ERA5-Land (Copernicus C3S)",
        "retrieved": str(date.today()),
    }
    return df, meta


def load_weather(path: Path = WEATHER_PATH) -> pd.DataFrame:
    df = pd.read_csv(path, parse_dates=["date"])
    missing = [c for c in ["date"] + WEATHER_COLUMNS if c not in df.columns]
    if missing:
        raise DataValidationError(f"weather file missing columns: {missing}")
    if df["date"].duplicated().any():
        raise DataValidationError("duplicate dates in weather file")
    return df.sort_values("date").reset_index(drop=True)


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--start", default="2000-01-01")
    parser.add_argument("--end", default=str(date.today() - timedelta(days=AVAILABILITY_LAG_DAYS)))
    parser.add_argument("--models", default=DEFAULT_MODELS)
    args = parser.parse_args(argv)

    lat, lon, spread = load_estate_location()
    df, meta = fetch_daily_weather(lat, lon, args.start, args.end, args.models)
    WEATHER_DIR.mkdir(parents=True, exist_ok=True)
    df.to_csv(WEATHER_PATH, index=False)
    META_PATH.write_text(json.dumps(meta, indent=2))
    print(f"estate block spread: {spread:.0f} m (all blocks share one grid cell)")
    print(f"saved {meta['rows']} days {meta['first_date']} -> {meta['last_date']}")
    print(f"model {meta['models']}, grid-cell offset {meta['grid_cell_offset_m']} m, "
          f"grid elevation {meta['elevation_m']} m")
    print(df.describe().round(1).T[["mean", "min", "max"]].to_string())


if __name__ == "__main__":
    main()