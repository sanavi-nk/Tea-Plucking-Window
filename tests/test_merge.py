import numpy as np

from teapluck.loaders import load_merged
from teapluck.merge import MERGED_COLUMNS, build_merged

KEYS = ["centre", "year", "month"]


def _indexed(df):
    return df.set_index(KEYS).sort_index()


def test_rebuilt_has_expected_shape():
    df = build_merged()
    assert list(df.columns) == MERGED_COLUMNS
    assert len(df) == 168
    assert not df.duplicated(KEYS).any()


def test_rebuild_matches_published_merged_except_kandy_fix():
    rebuilt = _indexed(build_merged())
    existing = _indexed(load_merged())
    assert rebuilt.index.equals(existing.index)

    skip = KEYS + ["pdf_page", "tmin_c", "tmin_c_lag1"]
    for col in [c for c in MERGED_COLUMNS if c not in skip]:
        np.testing.assert_allclose(
            rebuilt[col], existing[col], rtol=1e-9, equal_nan=True, err_msg=col
        )
    assert (rebuilt["pdf_page"].astype(str) == existing["pdf_page"].astype(str)).all()

    # The only permitted differences: the documented Kandy June Tmin typo,
    # which also appears as July's previous-month value.
    for col, month in {"tmin_c": 6, "tmin_c_lag1": 7}.items():
        differs = ~np.isclose(rebuilt[col], existing[col], equal_nan=True)
        changed = rebuilt.index[differs]
        for centre, year, m in changed:
            assert centre == "Hantane (Kandy)" and m == month and year in (2017, 2018, 2019)
        assert rebuilt.loc[changed, col].isna().all()


def test_kandy_june_tmin_blanked_in_rebuilt():
    df = _indexed(build_merged())
    for year in (2018, 2019):
        assert np.isnan(df.loc[("Hantane (Kandy)", year, 6), "tmin_c"])
        assert np.isnan(df.loc[("Hantane (Kandy)", year, 7), "tmin_c_lag1"])