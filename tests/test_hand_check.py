"""The hand check, on made-up pictures and made-up people."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from luciu.sensors import BRIGHT
from luciu.water import DRY, UNKNOWN, WATER

HERE = Path(__file__).parents[1] / "experiments" / "hand-check"


def script(name):
    spec = importlib.util.spec_from_file_location("hand_check_" + name, HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


draw, results = script("draw"), script("results")


def see(green, red, nir, swir, scl, zenith=30, warm=20.0):
    a = [np.full(100, v, float) for v in (green, red, nir, swir)]
    return draw.condition(*a, np.full(100, scl), zenith, lambda: warm)


def test_each_condition_is_recognised():
    assert see(.4, .4, .4, .05, 11) == "salty" and see(.4, .4, .4, .05, 11, warm=-8.0) == "frozen"
    assert see(.4, .4, .4, .05, 11, warm=3.0) is None and see(.4, .4, .4, .05, 11, warm=None) is None
    assert see(.10, .10, .10, .10, 6) == "glinting"
    assert see(.10, .10, .10, .10, 6, zenith=60) != "glinting" and see(.10, .05, .25, .10, 6) != "glinting"  # low sun; plants
    assert see(.12, .12, .05, .01, 6) == "turbid" and see(.03, .02, .01, .01, 6) is None and see(.08, .1, .2, .3, 5) == "dry"


def test_squares_come_from_both_sides_never_from_unseen_pixels_and_stand_for_the_whole_zone():
    zone = np.ones((40, 40), bool)
    zone[:, 30:] = False
    labels = np.full((40, 40), DRY, "uint8")
    labels[:10], labels[10:14], labels[14:18] = WATER, UNKNOWN, BRIGHT
    counts = set()
    for seed in range(40):
        got = draw.points(labels, zone, np.random.default_rng(seed))
        wet = [p for p in got if p["method"] == "water"]
        counts.add(len(wet))
        assert len(got) == 6 and sum(p["share"] for p in got) == pytest.approx(1) and sum(p["share"] for p in wet) == pytest.approx(10 / 36)
        assert all(zone[p["row"], p["col"]] and labels[p["row"], p["col"]] != UNKNOWN for p in got) and len({(p["row"], p["col"]) for p in got}) == 6
        assert all((labels[p["row"], p["col"]] == WATER) == (p["method"] == "water") for p in got)
    assert counts == {2, 3, 4}
    assert {p["method"] for p in draw.points(np.zeros((40, 40), "uint8"), zone, np.random.default_rng(0))} == {"other"}


def test_the_pool_repeats_itself_and_leaves_out_what_was_used(monkeypatch):
    monkeypatch.setattr(draw, "LIMIT", 2)
    rng, n = np.random.default_rng(1), 60_000
    lat = rng.uniform(-59, 71, n)
    table = pd.DataFrame(dict(hylak_id=np.arange(n), south=lat, north=lat, lake_area=10 ** rng.uniform(-1, 2.2, n), country=rng.choice([*draw.SALT, "Romania", "Canada"], n)))
    a, b = draw.pool(table, {5, 6}, 1), draw.pool(table, {5, 6}, 1)
    assert list(a.hylak_id) == list(b.hylak_id) and a.hylak_id.is_unique and not {5, 6} & set(a.hylak_id)
    assert "Romania" not in set(a.country) and a.lake_area.max() < 100


def people(**answers):
    return pd.Series(answers["a"], index=pd.MultiIndex.from_tuples([("001", i + 1) for i in range(len(answers["a"]))], names=["image", "point"]))


def test_people_who_differ_settle_it_together_and_land_or_ice_is_no_dispute():
    a, b = people(a=["water", "land", "water", "unclear", "water"]), people(a=["water", "ice", "salt", "water", "water"])
    assert results.agreement(a, b) == dict(squares=5, both_could_tell=4, same_pct=75.0, kappa=0.5)
    truth, disputed = results.settle(a, b)
    assert [i for _, i in disputed] == [3, 4]
    with pytest.raises(SystemExit):
        results.settle(a, b, people(a=["water"])[:1])
    settled = pd.Series(["salt", "unclear"], index=disputed)
    assert results.settle(a, b, settled)[0].tolist() == ["water", "land", "salt", "unclear", "water"]


def test_errors_are_shares_of_area_not_of_squares():
    d = pd.DataFrame([("1", "water", "water", .1), ("1", "water", "land", .1), ("1", "other", "land", .4), ("1", "other", "water", .4), ("2", "other", "unclear", 1.0)],
                     columns=["image", "method", "truth", "share"]).assign(usable=True, condition="dry")
    e = results.errors(d, draws=50)
    assert e["commission_pct"] == 50 and e["omission_pct"] == 80 and e["unclear"] == 1 and e["images"] == 1 and e["squares"] == 4
    assert results.report(d)["taken_for_water"] == {"land": 1} and results.report(d)["not_usable"]["images"] == 0


def test_the_page_tells_nobody_what_the_method_said():
    page = (HERE / "page" / "index.html").read_text("utf-8")
    assert "http" not in page and "condition" not in page and "method" not in page
    assert all(f'"{k}"' in page for k in results.ANSWERS)


def test_the_interval_holds_the_truth_about_as_often_as_it_says():
    rng, hits = np.random.default_rng(3), 0
    for seed in range(100):
        rows = [(str(i), "water", "land" if rng.random() < .1 else "water", .25) for i in range(60) for _ in range(4)]
        low, high = results.errors(pd.DataFrame(rows, columns=["image", "method", "truth", "share"]), draws=300, seed=seed)["commission_pct_95"]
        hits += low <= 10 <= high
    assert hits >= 86
