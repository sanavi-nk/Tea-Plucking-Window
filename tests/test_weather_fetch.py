import json

import pandas as pd
import pytest

from teapluck.loaders import DataValidationError
from teapluck.weather_fetch import (
    API_URL, DAILY_VARIABLES, WEATHER_COLUMNS, estate_centroid, fetch_daily_weather,
    load_estate_location, load_weather, parse_response,
)

# Fixture coordinates are invented (near the real estate's region, not the estate).
POINTS = [(6.5000, 80.5000), (6.5010, 80.5011), (6.4990, 80.4990)]


def _payload(rows=5, **overrides):
    daily = {"time": [f"2025-01-{d:02d}" for d in range(1, rows + 1)]}
    base = {
        "temperature_2m_max": 28.0, "temperature_2m_min": 18.0,
        "precipitation_sum": 4.0, "sunshine_duration": 36000.0,
        "shortwave_radiation_sum": 18.0, "et0_fao_evapotranspiration": 3.5,
    }
    for api_name, value in base.items():
        daily[api_name] = [value] * rows
    daily.update(overrides)
    return {"latitude": 6.5, "longitude": 80.5, "elevation": 640.0, "daily": daily}


class FakeResponse:
    def __init__(self, payload, status=200):
        self._payload, self.status_code = payload, status

    def json(self):
        return self._payload


def test_centroid_and_spread_are_computed_in_metres():
    lat, lon, spread = estate_centroid(POINTS)
    assert lat == pytest.approx(6.5, abs=1e-3) and lon == pytest.approx(80.4999, abs=1e-3)
    assert 0 < spread < 300


def test_points_outside_sri_lanka_or_swapped_are_rejected():
    with pytest.raises(DataValidationError):
        estate_centroid([(80.5, 6.5)])                  # lat/lon swapped
    with pytest.raises(DataValidationError):
        estate_centroid([(6.5, 80.5), (7.5, 80.5)])      # blocks > 5 km apart


def test_location_file_is_read_and_missing_file_explains_format(tmp_path):
    path = tmp_path / "loc.json"
    with pytest.raises(DataValidationError, match="points"):
        load_estate_location(path)
    path.write_text(json.dumps({"points": [list(p) for p in POINTS]}))
    assert load_estate_location(path)[0] == pytest.approx(6.5, abs=1e-3)


def test_parse_converts_units_and_derives_mean_temperature():
    df = parse_response(_payload())
    assert list(df.columns) == ["date"] + WEATHER_COLUMNS
    assert (df["sunshine_h_per_day"] == 10.0).all()
    assert (df["tmean_approx_c"] == 23.0).all()
    assert df["date"].is_monotonic_increasing


def test_unavailable_tail_is_trimmed():
    payload = _payload(rows=5)
    for name in DAILY_VARIABLES:
        payload["daily"][name][-2:] = [None, None]
    assert len(parse_response(payload)) == 3


def test_gap_inside_series_is_rejected():
    payload = _payload(rows=5)
    payload["daily"]["precipitation_sum"][2] = None
    with pytest.raises(DataValidationError, match="gaps"):
        parse_response(payload)


def test_variable_with_no_data_suggests_another_model():
    payload = _payload(rows=5)
    payload["daily"]["sunshine_duration"] = [None] * 5
    with pytest.raises(DataValidationError, match="era5"):
        parse_response(payload)


def test_api_error_and_length_mismatch_are_rejected():
    with pytest.raises(DataValidationError, match="bad things"):
        parse_response({"error": True, "reason": "bad things"})
    payload = _payload(rows=5)
    payload["daily"]["et0_fao_evapotranspiration"] = [1.0]
    with pytest.raises(DataValidationError):
        parse_response(payload)


def test_fetch_sends_expected_request_and_reports_metadata():
    seen = {}

    def fake_get(url, params, timeout):
        seen.update(url=url, params=params)
        return FakeResponse(_payload())

    df, meta = fetch_daily_weather(6.5, 80.5, "2025-01-01", "2025-01-05", get=fake_get)
    assert seen["url"] == API_URL
    assert seen["params"]["models"] == "era5_land"
    assert seen["params"]["timezone"] == "Asia/Colombo"
    assert set(seen["params"]["daily"].split(",")) == set(DAILY_VARIABLES)
    assert meta["rows"] == 5 and meta["elevation_m"] == 640.0 and meta["grid_cell_offset_m"] == 0


def test_cached_weather_round_trips_and_rejects_duplicate_dates(tmp_path):
    df = parse_response(_payload())
    path = tmp_path / "w.csv"
    df.to_csv(path, index=False)
    assert len(load_weather(path)) == 5
    pd.concat([df, df.iloc[[0]]]).to_csv(path, index=False)
    with pytest.raises(DataValidationError):
        load_weather(path)