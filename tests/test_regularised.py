import numpy as np
import pytest

from teapluck.baselines import TARGET, make_regularised_baselines
from teapluck.label_fraction import run_label_fraction
from teapluck.loaders import load_merged
from teapluck.splits import split_by_year


@pytest.fixture(scope="module")
def split():
    return split_by_year(load_merged())


@pytest.mark.parametrize("index", range(4))
def test_regularised_models_predict_finite_values_without_test_labels(split, index):
    model = make_regularised_baselines()[index].fit(split.train.dropna(subset=[TARGET]))
    preds = model.predict(split.test)
    blanked = split.test.copy()
    blanked[TARGET] = 0.0
    assert np.isfinite(preds).all()
    assert np.allclose(preds, model.predict(blanked))


def test_harness_accepts_a_model_factory(split):
    runs = run_label_fraction(
        split, fractions=(1.0,), seeds=range(1), model_factory=make_regularised_baselines
    )
    assert len(runs) == 8                       # 1 run x 4 models x 2 subsets
    assert set(runs["model"]) == {
        "ridge_a10", "ridge_a100", "ridge_a1000", "random_forest_leaf5"
    }