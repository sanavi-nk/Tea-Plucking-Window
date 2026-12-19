import numpy as np
import pytest

from teapluck.baselines import TARGET, make_residual_baselines
from teapluck.label_fraction import run_label_fraction
from teapluck.loaders import load_merged
from teapluck.splits import split_by_year


@pytest.fixture(scope="module")
def split():
    return split_by_year(load_merged())


@pytest.mark.parametrize("index", range(5))
def test_residual_models_keep_centre_levels_and_ignore_test_labels(split, index):
    model = make_residual_baselines()[index].fit(split.train.dropna(subset=[TARGET]))
    val = split.val
    preds = model.predict(val)
    assert np.isfinite(preds).all()

    # Hantane's yield level is far below Passara's; shrinkage must not erase that.
    hantane = preds[(val["centre"] == "Hantane (Kandy)").to_numpy()]
    passara = preds[(val["centre"] == "Passara").to_numpy()]
    assert hantane.mean() < 0.6 * passara.mean()

    blanked = val.copy()
    blanked[TARGET] = 0.0
    assert np.allclose(preds, model.predict(blanked))


def test_harness_runs_with_residual_factory(split):
    runs = run_label_fraction(
        split, fractions=(1.0,), seeds=range(1), model_factory=make_residual_baselines
    )
    assert len(runs) == 10                      # 1 run x 5 models x 2 subsets
    assert np.isfinite(runs[["mae", "rmse"]]).all().all()