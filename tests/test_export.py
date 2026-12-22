import numpy as np
from luciu.export import outline, record_low, pack


def test_record_low_needs_to_beat_the_past():
    past = [50.0] * 31
    assert record_low(past + [50] * 9 + [10, 40]) == 2025
    assert record_low([50.0] * 30 + [5.0] + [50] * 9 + [10, 40]) is None
    assert record_low([50.0] * 24 + [0.0] + [50.0] * 6 + [50] * 6 + [0, 0, 0, 0, 40]) is None  # dry before as well
    assert record_low([None] * 31 + [50] * 9 + [10, 40]) is None


def test_outline_keeps_area_and_place():
    m = np.zeros((60, 60), bool)
    m[10:50, 10:50] = True
    g = outline(m, 32635, 500000.0, 5000000.0, 20, 10)
    xs = [x for x, _ in g["coordinates"][0][0]]
    assert g["type"] == "MultiPolygon" and 27.0 < min(xs) < max(xs) < 27.02


def test_outline_of_dry_lake():
    assert outline(np.zeros((5, 5), bool), 32635, 0, 0, 20, 10) is None


def test_packed_outline_can_be_rebuilt():
    ring = [[27.3, 45.2], [27.30012, 45.2], [27.30012, 45.20034], [27.3, 45.2]]
    first = pack(dict(type="MultiPolygon", coordinates=[[ring]]))[0][0]
    back = np.array(first).reshape(-1, 2).cumsum(axis=0) / 1e5
    assert np.allclose(back, ring)
