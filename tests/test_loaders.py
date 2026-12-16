import numpy as np
import pandas as pd
import pytest

from teapluck.loaders import (
    DataValidationError,
    load_agromet,
    load_green_leaf,
    load_merged,
)


def test_agromet_shape_and_keys():
    df = load_agromet()
    assert len(df) == 348                      # 6 stations x 5 years x 12, minus Deniyaya 2020
    assert df["station"].nunique() == 6
    assert df["year"].between(2017, 2021).all()
    assert not df.duplicated(["station", "year", "month"]).any()


def test_deniyaya_has_no_2020():
    df = load_agromet()
    den = df[df["station"].str.contains("Deniyaya", case=False, na=False)]
    assert len(den) > 0
    assert 2020 not in set(den["year"])


def test_agromet_physical_ranges():
    df = load_agromet()
    assert (df["rainfall_mm"].dropna() >= 0).all()
    assert df["wet_days"].dropna().between(0, 31).all()
    assert df["rh_0830_pct"].dropna().between(0, 100).all()
    assert df["rh_1530_pct"].dropna().between(0, 100).all()


def test_kandy_june_tmin_typo_is_blanked():
    df = load_agromet()
    place = df["station"].astype(str) + " " + df["region"].astype(str)
    kandy = place.str.contains("kandy|hantane", case=False, regex=True)
    assert kandy.any(), "no Kandy/Hantane station found - check the station names"
    typo = kandy & (df["month"] == 6) & df["year"].isin([2017, 2018, 2019])
    assert typo.sum() == 3
    assert df.loc[typo, "tmin_c"].isna().all()


def test_green_leaf_shape_and_derived_yield():
    df = load_green_leaf()
    assert len(df) == 168
    assert not df.duplicated(["centre", "year", "month"]).any()
    assert (df["green_leaf_kg"].dropna() >= 0).all()
    ok = df[["green_leaf_kg", "plucking_area_ha", "green_leaf_kg_per_ha"]].notna().all(axis=1)
    expected = df.loc[ok, "green_leaf_kg"] / df.loc[ok, "plucking_area_ha"]
    assert np.allclose(expected, df.loc[ok, "green_leaf_kg_per_ha"], rtol=0.01)


def test_merged_shape_and_keys():
    df = load_merged()
    assert len(df) == 168
    assert not df.duplicated(["centre", "year", "month"]).any()


def test_merged_lag_columns_match_previous_month():
    df = load_merged().sort_values(["centre", "date"]).reset_index(drop=True)
    t = df["year"] * 12 + df["month"]
    prev = df.groupby("centre")[["tmax_c", "rainfall_mm"]].shift(1)
    consecutive = (t - t.groupby(df["centre"]).shift(1)) == 1
    for col in ["tmax_c", "rainfall_mm"]:
        ok = consecutive & prev[col].notna() & df[f"{col}_lag1"].notna()
        assert ok.sum() > 100
        assert np.allclose(df.loc[ok, f"{col}_lag1"], prev.loc[ok, col])


def test_missing_file_raises():
    with pytest.raises(FileNotFoundError):
        load_agromet("does_not_exist.csv")


def test_wrong_schema_raises(tmp_path):
    bad = tmp_path / "bad.csv"
    bad.write_text("year,month\n2017,1\n")
    with pytest.raises(DataValidationError):
        load_green_leaf(bad)