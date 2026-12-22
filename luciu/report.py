"""Computes every number and chart used in the report (web/raport.html), straight from the results."""
import json

import numpy as np
import pandas as pd
from scipy import stats

from . import config as c
from .rain import balance

WEB = c.ROOT / "web"
INK, SOFT, GRID, WATER, LOSS, CALM = "#12303a", "#4d666e", "#e1e9ea", "#1f6f9f", "#c2255c", "#7b8c91"


def ro(x, d=0):
    s = f"{x:,.{d}f}".replace(",", " ").replace(".", ",").replace(" ", ".")
    return s.replace("-", "−")


def lakes_de(n):
    r = n % 100
    return f"{ro(n)}{' de' if n >= 20 and (r == 0 or r >= 20) else ''} lacuri"


# ---------- charts ----------

def _text(x, y, s, anchor="middle", color=SOFT, weight=400):
    return f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" fill="{color}" font-weight="{weight}">{s}</text>'


def _svg(w, h, body, label):
    return f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{label}">{body}</svg>'


def _ticks(top, n=4):
    mag = 10 ** np.floor(np.log10(top))
    step = next(s * mag for s in (.1, .2, .25, .5, 1, 2, 5) if top / (s * mag) <= n)
    return np.arange(0, top + step * .001, step)


def line_chart(years, values, label, mark=None, w=720, h=250):
    left, right, base, head = 58, 12, h - 28, 14
    top = np.nanmax(values) * 1.06
    x = lambda y: left + (y - years[0]) * (w - left - right) / (years[-1] - years[0])
    y = lambda v: base - v / top * (base - head)
    out = "".join(f'<line x1="{left}" x2="{w}" y1="{y(t):.1f}" y2="{y(t):.1f}" stroke="{GRID if t else SOFT}"/>'
                  + _text(left - 8, y(t) + 4, ro(t), "end") for t in _ticks(top))
    out += "".join(_text(x(k), h - 8, k) for k in range(years[0] + (-years[0]) % 5, years[-1] + 1, 5))
    d, pen = "", "M"
    for k, v in zip(years, values):
        if np.isnan(v):
            pen = "M"
            continue
        d, pen = d + f"{pen}{x(k):.1f} {y(v):.1f}", "L"
    out += f'<path d="{d}" fill="none" stroke="{WATER}" stroke-width="2.5" stroke-linejoin="round"/>'
    out += "".join(f'<circle cx="{x(k):.1f}" cy="{y(v):.1f}" r="9" fill="transparent"><title>{k}: {ro(v)} ha</title></circle>'
                   for k, v in zip(years, values) if not np.isnan(v))
    for k in mark or []:
        v = values[list(years).index(k)]
        out += (f'<circle cx="{x(k):.1f}" cy="{y(v):.1f}" r="5" fill="{LOSS}" stroke="#fff" stroke-width="2"/>'
                + _text(x(k) - 9, y(v) - 9, f"{k}: {ro(v)} ha", "end", INK, 600))
    return _svg(w, h, out, label)


def balance_chart(years, values, label, w=720, h=190):
    """Bars around the 1991–2020 mean: dry years down, wet years up."""
    left, right, mid = 58, 12, h / 2 - 8
    top = np.nanmax(np.abs(values)) * 1.08
    step = (w - left - right) / len(years)
    y = lambda v: mid - v / top * (mid - 8)
    out = "".join(f'<line x1="{left}" x2="{w}" y1="{y(t):.1f}" y2="{y(t):.1f}" stroke="{SOFT if t == 0 else GRID}"/>'
                  + _text(left - 8, y(t) + 4, ("+" if t > 0 else "") + ro(t), "end") for t in (-200, 0, 200))
    for i, (k, v) in enumerate(zip(years, values)):
        x = left + i * step + 1.5
        a, b = sorted((y(0), y(v)))
        out += (f'<rect x="{x:.1f}" y="{a:.1f}" width="{step - 3:.1f}" height="{max(b - a, .5):.1f}" rx="1.5" '
                f'fill="{WATER if v >= 0 else LOSS}"><title>{k}: {"+" if v > 0 else ""}{ro(v)} mm</title></rect>')
        if k % 5 == 0:
            out += _text(x + step / 2, h - 8, k)
    return _svg(w, h, out, label)


def bars(rows, label, unit="%", w=720, color=LOSS):
    """rows: (name, value, note)"""
    row, left = 27, 150
    top = max(r[1] for r in rows)
    out = ""
    for i, (name, v, note) in enumerate(rows):
        y, bw = i * row + 4, max(v / top * (w - left - 170), 1)
        out += (_text(left - 10, y + 14, name, "end", INK)
                + f'<path d="M{left} {y}h{bw - 3 if bw > 3 else bw:.1f}q3 0 3 3v12q0 3 -3 3h{-(bw - 3 if bw > 3 else bw):.1f}z" fill="{color}"/>'
                + _text(left + bw + 10, y + 14, f'<tspan fill="{INK}" font-weight="600">{ro(v)}{unit}</tspan> {note}', "start"))
    return _svg(w, len(rows) * row + 6, out, label)


def parts(rows, label, w=720):
    """One bar split into named parts."""
    total = sum(r[1] for r in rows)
    x, out = 0, ""
    for name, v, color in rows:
        bw = v / total * w
        out += f'<rect x="{x:.1f}" y="0" width="{max(bw - 2, 1):.1f}" height="38" fill="{color}"><title>{name}: {ro(v)}</title></rect>'
        x += bw
    return _svg(w, 38, out, label)


def scatter(a, b, label, w=420, h=400):
    left, base, lo = 58, h - 44, 0
    hi = np.log10(max(a.max(), b.max())) * 1.02
    k = lambda v: (np.log10(np.maximum(v, 1)) - lo) / (hi - lo)
    x, y = lambda v: left + k(v) * (w - left - 10), lambda v: base - k(v) * (base - 10)
    out = ""
    for t in (1, 10, 100, 1000, 10000):
        if np.log10(t) <= hi:
            out += (f'<line x1="{x(t):.1f}" x2="{x(t):.1f}" y1="10" y2="{base}" stroke="{GRID}"/><line x1="{left}" x2="{w - 10}" y1="{y(t):.1f}" y2="{y(t):.1f}" stroke="{GRID}"/>'
                    + _text(x(t), base + 17, ro(t)) + _text(left - 8, y(t) + 4, ro(t), "end"))
    out += f'<line x1="{left}" y1="{base}" x2="{w - 10}" y2="10" stroke="{SOFT}"/>'
    out += "".join(f'<circle cx="{x(p):.1f}" cy="{y(q):.1f}" r="2.6" fill="{WATER}" fill-opacity=".35"/>' for p, q in zip(a, b))
    out += _text((left + w) / 2, h - 6, "Sentinel-2, hectare") + f'<g transform="translate(13 {base / 2}) rotate(-90)">{_text(0, 0, "Landsat, hectare")}</g>'
    return _svg(w, h, out, label)


# ---------- numbers ----------

def load(code):
    d = pd.read_csv(WEB / "data" / f"{code}.csv")
    d["loss"] = d.mean_2016_2018_ha - d.mean_2024_2026_ha
    return d


def dry_count(d):
    a = d[[f"ha_{y}" for y in c.YEARS]]
    return int((a.lt(0.1 * d.usual_ha, axis=0)).any(axis=1).sum())


def agreement():
    """Sentinel-2 against Landsat on randomly chosen lakes."""
    ls = pd.read_parquet(c.CACHE / "check_random.parquet")
    ls = ls[(ls.unknown <= .05) & (ls.clear_looks >= 2)]
    s2 = load("RO").set_index("hylak_id")
    rows = []
    for hid, g in ls.groupby("hylak_id"):
        if hid not in s2.index:
            continue
        g = g.set_index("year").area_ha
        mine = pd.Series([s2.at[hid, f"ha_{y}"] for y in g.index], index=g.index)
        rows.append(pd.DataFrame(dict(id=hid, year=g.index, s2=mine.values, ls=g.values, usual=s2.at[hid, "usual_ha"])))
    d = pd.concat(rows).dropna()
    big = d[d.usual >= 10]
    # does each satellite see the same direction of change?
    t = d.groupby("id").apply(lambda g: pd.Series(dict(
        a=100 * stats.theilslopes(g.s2, g.year)[0] * 10 / g.usual.iloc[0], b=100 * stats.theilslopes(g.ls, g.year)[0] * 10 / g.usual.iloc[0]))
        if len(g) >= 8 else pd.Series(dict(a=np.nan, b=np.nan))).dropna()
    clear = t[t.a.abs() >= 5]
    step = big.assign(r=(big.s2 - big.ls) / big.usual, new=big.year >= 2022).groupby("new").r.median()
    return d, dict(lakes=int(d.id.nunique()), pairs=len(d), r=float(np.corrcoef(d.s2, d.ls)[0, 1]),
                   median_diff=float(100 * ((big.s2 - big.ls).abs() / big.usual).median()),
                   p90_diff=float(100 * ((big.s2 - big.ls).abs() / big.usual).quantile(.9)),
                   same_sign=int((np.sign(clear.a) == np.sign(clear.b)).sum()), clear=len(clear),
                   trend_r=float(np.corrcoef(t.a, t.b)[0, 1]),
                   bias_before=float(100 * step[False]), bias_after=float(100 * step[True]))


STEPPE = (27.0, 45.1, 27.75, 45.35)  # west, south, east, north


def steppe(min_ha=50):
    """Every lake over 50 ha in the Buzău–Brăila plain together, since 1985.
    Picked by place and size, not by how much they shrank."""
    d = pd.DataFrame(json.loads((WEB / "data" / "RO.json").read_text("utf-8")))
    w, s, e, n = STEPPE
    d = d[d.x.between(w, e) & d.y.between(s, n) & (d.u >= min_ha)].set_index("id")
    h = pd.concat(map(pd.read_parquet, sorted(c.CACHE.glob("history_*.parquet")))).drop_duplicates(["hylak_id", "year"])
    h = h[h.hylak_id.isin(d.index)].copy()
    h.loc[(h.unknown > .05) | (h.clear_looks < 1), "area_ha"] = np.nan
    t = h.pivot(index="year", columns="hylak_id", values="area_ha")
    missing = (t.isna() * d.u.reindex(t.columns)).sum(axis=1) / d.u.reindex(t.columns).sum()
    # small gaps are bridged from the years around them, years missing over a tenth of the water are dropped
    total = t.interpolate(limit_area="inside").sum(axis=1).where(missing <= .1)
    b = balance(27.3, 45.2)
    b["anomaly"] = b.balance - b.balance.loc[1991:2020].mean()
    joint = pd.DataFrame(dict(area=total, wet=b.balance.rolling(3).mean())).dropna()
    rho = stats.spearmanr(joint.area, joint.wet)[0]
    # both series drift slowly, so the plain p-value lies: shift one against the other to see what chance gives
    a, q = joint.area.to_numpy(), joint.wet.to_numpy()
    chance = [stats.spearmanr(np.roll(a, k), q)[0] for k in range(3, len(a) - 2)]
    return total, b, dict(rho=float(rho), chance_max=float(max(chance)), n=len(joint), lakes=t.shape[1], of=len(d))


def key(rows):
    return '<span class="key">' + "".join(
        f'<span><i style="background:{color}"></i>{name}: <b>{ro(v)}</b></span>' for name, v, color in rows) + "</span>"


def name_of(r):
    if isinstance(r["name"], str):
        return r["name"]
    return f"lac la {r.nearest_settlement}"


def country_table(eu):
    g = eu.groupby("country")
    t = pd.DataFrame(dict(n=g.size(), down=g.verdict.apply(lambda v: (v == "shrinking").sum()),
                          up=g.verdict.apply(lambda v: (v == "growing").sum()),
                          first=g.mean_2016_2018_ha.sum(), last=g.mean_2024_2026_ha.sum()))
    t["share"] = 100 * t.down / t.n
    t["net"] = 100 * (t["last"] / t["first"] - 1)
    return t


def facts():
    """Every number the text needs, in one place."""
    d = load("RO")
    v = d.verdict.value_counts()
    down = d[d.verdict == "shrinking"]
    g = down.green_share_of_changed_area
    _, check = agreement()
    total, rain, s = steppe()
    out = dict(ro_n=len(d), verdicts=v.to_dict(), dry=dry_count(d), green=int((g > .6).sum()), bare=int((g < .25).sum()),
               mixed=int(((g >= .25) & (g <= .6)).sum()), dammed=int((down.managed_as == "reservoir").sum()),
               lost=float(down.loss.sum()), area_first=float(d.mean_2016_2018_ha.sum()), area_last=float(d.mean_2024_2026_ha.sum()),
               check=check, steppe=s, low_year=int(total.idxmin()), low=float(total.min()),
               steppe_years={int(k): None if np.isnan(x) else round(float(x)) for k, x in total.items()},
               rain={int(k): round(float(x)) for k, x in rain.anomaly.items()})
    if (WEB / "data" / "EU.csv").exists():
        eu = load("EU")
        t = country_table(eu)
        out["eu"] = dict(n=len(eu), verdicts=eu.verdict.value_counts().to_dict(), dry=dry_count(eu),
                         countries=t.round(1).to_dict("index"))
    return out


if __name__ == "__main__":
    print(json.dumps(facts(), indent=1, ensure_ascii=False))
