"""Statistics on yearly areas."""
import numpy as np
from scipy import stats

SHRINKING, GROWING, STABLE, UNCERTAIN = "shrinking", "growing", "stable", "uncertain"


def mann_kendall_p(values):
    """Two-sided p-value of the Mann-Kendall trend test (normal approximation, tie corrected)."""
    x = np.asarray(values, float)
    n = len(x)
    s = sum(np.sign(x[j] - x[i]) for i in range(n - 1) for j in range(i + 1, n))
    _, ties = np.unique(x, return_counts=True)
    var = (n * (n - 1) * (2 * n + 5) - (ties * (ties - 1) * (2 * ties + 5)).sum()) / 18
    if var <= 0 or s == 0:
        return 1.0
    return float(2 * stats.norm.sf(abs(s - np.sign(s)) / np.sqrt(var)))


def trend(years, areas):
    """Change per decade in % of the lake's usual full size (80th percentile), with a 95% interval (Theil-Sen).
    The usual size is used rather than the median because a lake that dried out has a median near zero."""
    years, areas = np.asarray(years, float), np.asarray(areas, float)
    if len(areas) < 8:
        return None
    ref = np.percentile(areas, 80)
    if ref <= 0:
        return dict(change=0.0, low=0.0, high=0.0, p=1.0)
    slope, _, low, high = stats.theilslopes(areas, years, 0.95)
    k = 10 * 100 / ref
    change, low, high = (max(v * k, -100.0) for v in (slope, low, high))
    return dict(change=change, low=low, high=high, p=mann_kendall_p(areas))


def benjamini_hochberg(p):
    """Adjusted p-values: with hundreds of lakes some would look significant by luck."""
    p = np.asarray(p, float)
    order = np.argsort(p)
    ranked = p[order] * len(p) / np.arange(1, len(p) + 1)
    adjusted = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty_like(p)
    out[order] = np.minimum(adjusted, 1)
    return out


def verdict(change, low, high, q, min_change=5.0, stable_band=10.0, alpha=0.10):
    if q <= alpha and abs(change) >= min_change:
        return SHRINKING if change < 0 else GROWING
    if low >= -stable_band and high <= stable_band:
        return STABLE
    return UNCERTAIN
