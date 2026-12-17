import pandas as pd
import pytest

from teapluck.loaders import load_merged
from teapluck.splits import split_by_year, split_summary

KEYS = ["centre", "year", "month"]


def test_split_a_sizes():
    s = split_by_year(load_merged())
    assert (len(s.train), len(s.val), len(s.test)) == (96, 24, 48)


def test_years_are_chronological():
    s = split_by_year(load_merged())
    assert s.train["year"].max() < s.val["year"].min()
    assert s.val["year"].max() < s.test["year"].min()


def test_every_row_lands_in_exactly_one_split():
    s = split_by_year(load_merged())
    combined = pd.concat([s.train, s.val, s.test])
    assert len(combined) == 168
    assert not combined.duplicated(KEYS).any()


def test_known_coverage_gaps():
    summary = split_summary(split_by_year(load_merged()))
    assert summary.loc["Deniyaya"].tolist() == [0, 0, 12]    # 2021 only: cold start
    assert summary.loc["Kottawa (Galle)", "val"] == 0         # 2020 not reported
    assert summary.loc["Hantane (Kandy)", "train"] == 24      # starts in 2018


def test_overlapping_years_rejected():
    with pytest.raises(ValueError):
        split_by_year(load_merged(), (2017, 2018, 2019), (2019,), (2021,))


def test_non_chronological_rejected():
    with pytest.raises(ValueError):
        split_by_year(load_merged(), (2017, 2018, 2021), (2020,), (2019,))


def test_unassigned_years_rejected():
    with pytest.raises(ValueError):
        split_by_year(load_merged(), (2017, 2018), (2019,), (2021,))   # 2020 left out