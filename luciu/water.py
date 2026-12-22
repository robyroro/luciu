"""Turning one satellite scene into water / dry / unknown pixels, and many scenes into one summer map."""
import numpy as np
from scipy import ndimage

DRY, WATER, UNKNOWN = 0, 1, 255

# Sentinel-2 scene classification codes
_NO_DATA = (0, 1)
_CLOUD = (8, 9, 10)
_SHADOW = 3
_WATER_CLASS = 6
_BLACK_GREEN, _BLACK_SWIR = 0.03, 0.05  # darker than this in both bands: black water, or deep shadow


def reflectance(dn, baseline):
    """Digital numbers to reflectance. Products from baseline 04.00 on carry a +1000 offset."""
    offset = 1000.0 if float(baseline) >= 4 else 0.0
    return np.clip((dn.astype("float32") - offset) / 10000.0, 0, None)


def mndwi(green, swir):
    total = green + swir
    with np.errstate(divide="ignore", invalid="ignore"):
        index = np.where(total > 0, (green - swir) / total, -1.0)
    return index.astype("float32")


def classify(green, swir, scl, threshold=0.0):
    """Label every pixel. Very dark lakes reflect so little green light that the index fails on them,
    so nearly black pixels count too when ESA's own classification calls them water.
    The limits are tight on purpose: looser ones also take in the wet, grassy edge of ordinary lakes.
    Open water is often mistaken for cloud shadow, so shadow is only discarded where nothing says water."""
    wet = (mndwi(green, swir) > threshold) | ((scl == _WATER_CLASS) & (green < _BLACK_GREEN) & (swir < _BLACK_SWIR))
    out = np.where(wet, WATER, DRY).astype("uint8")
    unknown = np.isin(scl, _NO_DATA + _CLOUD) | ((scl == _SHADOW) & ~wet)
    out[unknown] = UNKNOWN
    return out


def summer_map(labels):
    """Majority vote per pixel over all clear looks. Returns the map and the number of clear looks."""
    stack = np.asarray(labels)
    clear = (stack != UNKNOWN).sum(axis=0)
    wet = (stack == WATER).sum(axis=0)
    out = np.where(2 * wet >= np.maximum(clear, 1), WATER, DRY).astype("uint8")
    out[clear == 0] = UNKNOWN
    return out, clear


def lake_water(label_map, zone, core):
    """Water pixels inside `zone` that are connected to the lake's known footprint `core`.
    Keeps nearby ditches and ponds from being counted."""
    wet = (label_map == WATER) & zone
    parts, n = ndimage.label(wet, structure=np.ones((3, 3)))
    if not n:
        return wet
    keep = np.unique(parts[core & wet])
    return np.isin(parts, keep[keep > 0])
