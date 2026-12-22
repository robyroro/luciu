import numpy as np
from luciu.water import DRY, UNKNOWN, WATER, classify, lake_water, reflectance, summer_map


def test_offset_only_for_new_products():
    dn = np.array([1500])
    assert reflectance(dn, "02.12")[0] == np.float32(0.15)
    assert np.isclose(reflectance(dn, "05.12")[0], 0.05)


def test_same_ground_same_label_across_baselines():
    scl = np.array([6])
    old = classify(reflectance(np.array([500]), "02.12"), reflectance(np.array([200]), "02.12"), scl)
    new = classify(reflectance(np.array([1500]), "05.12"), reflectance(np.array([1200]), "05.12"), scl)
    assert old[0] == new[0] == WATER


def test_clouds_unknown_but_dark_water_kept():
    green, swir = np.array([.08, .08, .05]), np.array([.02, .02, .2])
    assert classify(green, swir, np.array([9, 3, 3])).tolist() == [UNKNOWN, WATER, UNKNOWN]


def test_summer_map_ignores_clouds():
    looks = [[[WATER, UNKNOWN, DRY]], [[UNKNOWN, UNKNOWN, DRY]], [[WATER, UNKNOWN, WATER]]]
    labels, clear = summer_map(looks)
    assert labels.tolist() == [[WATER, UNKNOWN, DRY]]
    assert clear.tolist() == [[2, 0, 3]]


def test_detached_pond_not_counted():
    m = np.zeros((5, 9), "uint8")
    m[1:4, 1:4] = WATER
    m[2, 7] = WATER
    core = np.zeros_like(m, bool)
    core[2, 2] = True
    assert lake_water(m, np.ones_like(core), core).sum() == 9


def test_dry_lake_is_zero():
    m = np.zeros((4, 4), "uint8")
    assert lake_water(m, np.ones((4, 4), bool), np.ones((4, 4), bool)).sum() == 0


def test_black_water_is_water_but_bright_ground_is_not():
    # black water, the same pixel not called water, a sandy bank, a grassy edge
    green, swir = np.array([.010, .010, .10, .05]), np.array([.014, .014, .25, .06])
    assert classify(green, swir, np.array([6, 5, 6, 6])).tolist() == [WATER, DRY, DRY, DRY]
