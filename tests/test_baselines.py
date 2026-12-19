import numpy as np
import pytest

from teapluck.baselines import (
    TARGET,
    CentreMean,
    SeasonalClimatology,
    evaluate_baselines,
    make_baselines,
)
from teapluck.loaders import load_merged
from teapluck.splits import split_by_year


@pytest.fixture(scope="module")
def split():
    return split_by_year(load_merged())


def test_centre_mean_uses_training_mean_and_global_fallback(split):
    train = split.train.dropna(subset=[TARGET])
    model = CentreMean().fit(train)
    passara = split.test[split.test["centre"] == "Passara"]
    expected = train.loc[train["centre"] == "Passara", TARGET].mean()
    assert np.allclose(model.predict(passara), expected)
    deniyaya = split.test[split.test["centre"] == "Deniyaya"]       # unseen centre
    assert np.allclose(model.predict(deniyaya), train[TARGET].mean())


def test_climatology_matches_manual_group_mean(split):
    train = split.train.dropna(subset=[TARGET])
    model = SeasonalClimatology().fit(train)
    rows = split.test[(split.test["centre"] == "Passara") & (split.test["month"] == 1)]
    manual = train[(train["centre"] == "Passara") & (train["month"] == 1)][TARGET].mean()
    assert np.allclose(model.predict(rows), manual)


@pytest.mark.parametrize("index", range(4))
def test_predictions_are_finite_for_every_split_including_unseen_centre(split, index):
    model = make_baselines()[index].fit(split.train.dropna(subset=[TARGET]))
    for part in (split.val, split.test):
        preds = model.predict(part)
        assert len(preds) == len(part)
        assert np.isfinite(preds).all()


@pytest.mark.parametrize("index", range(4))
def test_predictions_do_not_depend_on_test_labels(split, index):
    model = make_baselines()[index].fit(split.train.dropna(subset=[TARGET]))
    with_labels = model.predict(split.test)
    blanked = split.test.copy()
    blanked[TARGET] = 0.0
    assert np.allclose(with_labels, model.predict(blanked))


def test_evaluation_table_is_complete_and_sane(split):
    res = evaluate_baselines(split)
    assert len(res) == 12                                   # 4 models x 3 subsets
    assert set(res["subset"]) == {"val", "test", "test_excl_Deniyaya"}
    assert np.isfinite(res[["mae", "rmse"]]).all().all()
    assert (res["mae"] >= 0).all()
    assert (res["rmse"] >= res["mae"] - 1e-9).all()         # RMSE >= MAE always