import numpy as np
import pandas as pd

from luciu.analyse import confirmed_low
from luciu.trends import benjamini_hochberg, mann_kendall_p, trend, verdict

Y = np.arange(2016, 2027)


def test_steady_loss_measured():
    t = trend(Y, 100 - 2.0 * (Y - 2016))
    assert np.isclose(t["change"], -20 / 96 * 100)
    assert t["p"] < 0.001
    assert verdict(t["change"], t["low"], t["high"], t["p"]) == "shrinking"


def test_dried_lake_loses_at_most_everything():
    t = trend(Y, [274, 286, 213, 136, 7, 183, 0, 0, 0, 0, 80])
    assert -100 <= t["change"] < -50


def test_flat_is_stable_and_noise_is_uncertain():
    t = trend(Y, np.full(11, 50.0))
    assert verdict(t["change"], t["low"], t["high"], t["p"]) == "stable"
    t = trend(Y, [50, 90, 20, 80, 30, 95, 25, 70, 40, 85, 45])
    assert verdict(t["change"], t["low"], t["high"], t["p"]) == "uncertain"


def test_one_dry_year_is_not_a_trend():
    a = np.full(11, 100.0) + np.tile([0, 1], 6)[:11]
    a[4] = 0
    t = trend(Y, a)
    assert abs(t["change"]) < 5


def test_false_alarm_rate():
    rng = np.random.default_rng(1)
    p = [mann_kendall_p(rng.normal(size=11)) for _ in range(2000)]
    assert 0.02 < np.mean(np.array(p) < 0.05) < 0.07


def test_bh_monotone_and_bounded():
    q = benjamini_hochberg([0.01, 0.04, 0.03, 0.9])
    assert np.allclose(q, [0.04, 0.0533333, 0.0533333, 0.9])


def test_short_series_rejected():
    assert trend(Y[:5], [1, 2, 3, 4, 5]) is None


def test_one_hazy_image_is_not_a_low():
    dates = pd.DataFrame([(1, 2020, "20200701", 100.0), (1, 2020, "20200801", 5.0), (1, 2020, "20200901", 98.0),
                          (2, 2021, "20210701", 40.0), (2, 2021, "20210801", 30.0), (2, 2022, "20220801", 1.0)],
                         columns=["hylak_id", "year", "date", "area_ha"])
    low = confirmed_low(dates)
    assert low.area_ha.to_dict() == {1: 98.0, 2: 40.0}
    assert low.date[1] == "20200901"
