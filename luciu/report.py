"""Computes every number and chart used in the report (web/raport.html), straight from the results."""
import html
import json
from pathlib import Path
from string import Template

import numpy as np
import pandas as pd
from scipy import stats

from . import config as c
from .rain import balance

WEB = c.ROOT / "web"
INK, SOFT, GRID, WATER, LOSS, CALM = "#12303a", "#4d666e", "#e1e9ea", "#1f6f9f", "#c2255c", "#7b8c91"


def ro(x, d=0):
    s = f"{round(x, d):,.{max(d, 0)}f}".replace(",", " ").replace(".", ",").replace(" ", ".")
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
                + _text(x(k) - 9, y(v) + 17, f"{k}: {ro(v)} ha", "end", INK, 600))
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


def bars(rows, label, unit="%", color=LOSS):
    """rows: (name, value, note). Plain page elements, so long names wrap and phones can read them."""
    top = max(r[1] for r in rows)
    out = "".join(f'<li><span class="who">{html.escape(name)}</span><span class="bar"><i style="width:{100 * v / top:.1f}%;background:{color}"></i></span>'
                  f'<span class="val"><b>{ro(v)}{unit}</b> {note}</span></li>' for name, v, note in rows)
    return f'<ul class="bars" aria-label="{label}">{out}</ul>'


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


TUNED_ON = 60


def agreement():
    """Sentinel-2 against Landsat on randomly chosen lakes. The first 60 of the list were used
    to set the black-water rule, so they do not count here."""
    ls = pd.read_parquet(c.CACHE / "check_random.parquet")
    seen = (c.CACHE / "rand_ids.txt").read_text().split()[:TUNED_ON]
    ls = ls[~ls.hylak_id.isin([int(i) for i in seen])]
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
    h.loc[(h.unknown > .05) | (h.clear_looks < 2), "area_ha"] = np.nan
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
                          same=g.verdict.apply(lambda v: (v == "stable").sum()), unclear=g.verdict.apply(lambda v: (v == "uncertain").sum()),
                          first=g.mean_2016_2018_ha.sum(), last=g.mean_2024_2026_ha.sum()))
    t["share"] = 100 * t.down / t.n
    t["net"] = 100 * (t["last"] / t["first"] - 1)
    return t


def calm_lakes():
    """How much do 25 Finnish lakes, picked by place, wander from summer to summer?"""
    ids = [int(i) for i in (c.CACHE / "fi.txt").read_text().replace(",", " ").split()]
    d = load("EU")
    d = d[d.hylak_id.isin(ids)]
    a = d[[f"ha_{y}" for y in c.YEARS]]
    off = 100 * a.sub(a.median(axis=1), axis=0).abs().div(a.median(axis=1), axis=0)
    return dict(n=len(d), typical=float(np.nanmedian(off)), p90=float(np.nanpercentile(off, 90)), jumpy=int((off.max(axis=1) > 10).sum()),
                verdicts=d.verdict.value_counts().to_dict())


def stricter(shrinking):
    """What became of the published shrinking lakes under the second method (experiments/summer-2, Romania only)."""
    folder = c.ROOT / "experiments" / "summer-2"
    r, trial = (json.loads((folder / f"{k}.json").read_text("utf-8")) for k in ("results", "calibration"))
    went, alarms = r["from_published_to_new"]["shrinking"], trial["false_alarms_at_5pct"]["the lakes' own mix"]
    assert sum(went.values()) == shrinking and r["opposite"] == 0, "the second method was compared with other verdicts"
    return dict(still=went["shrinking"], unclear=went["uncertain"], none=went.get("no verdict", 0), alarms_published=100 * alarms["published"], alarms=100 * alarms["new"])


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
        out["calm"] = calm_lakes()
        lean = eu[eu.country.isin(["SE", "FI"])]
        maybe = lean[(lean.p_value < .05) & (lean.change_pct_per_decade.abs() >= 5)].change_pct_per_decade
        out["north"] = dict(n=len(lean), clear=int(lean.verdict.isin(["shrinking", "growing"]).sum()), best_q=float(lean.q_value.min()),
                            down=int((maybe < 0).sum()), up=int((maybe > 0).sum()))
        out["eu"] = dict(n=len(eu), verdicts=eu.verdict.value_counts().to_dict(), dry=dry_count(eu),
                         countries=t.round(1).to_dict("index"))
    return out


CLASSES = [("în scădere", "shrinking", LOSS), ("în creștere", "growing", WATER), ("stabile", "stable", CALM), ("neclar", "uncertain", "#d3dcde")]
COUNTRY = dict(AT="Austria", BE="Belgia", BG="Bulgaria", HR="Croația", CY="Cipru", CZ="Cehia", DK="Danemarca", EE="Estonia",
               FI="Finlanda", FR="Franța", DE="Germania", GR="Grecia", HU="Ungaria", IE="Irlanda", IT="Italia", LV="Letonia",
               LT="Lituania", LU="Luxemburg", MT="Malta", NL="Țările de Jos", PL="Polonia", PT="Portugalia", RO="România",
               SK="Slovacia", SI="Slovenia", ES="Spania", SE="Suedia")


def losses(d, n=12, where=False):
    top = d[d.verdict == "shrinking"].nlargest(n, "loss")
    note = lambda r: f"din {ro(r.mean_2016_2018_ha)}" + (f", {COUNTRY[r.country]}" if where else ", cu baraj" if r.managed_as == "reservoir" else "")
    return bars([(name_of(r), r.loss, note(r)) for _, r in top.iterrows()], "Cele mai mari pierderi de suprafață, în hectare", " ha")


def eu_part(e, eu, north):
    assert north["clear"] == 0, "the paragraph about Sweden and Finland no longer holds"
    t = pd.DataFrame(e["countries"]).T.astype(float)
    big = t[t.n >= 20].sort_values("share", ascending=False)
    v = [(name, e["verdicts"].get(k, 0), color) for name, k, color in CLASSES]
    dammed = int((eu[eu.verdict == "shrinking"].nlargest(14, "loss").managed_as == "reservoir").sum())
    rows = "".join(f"<tr><td>{COUNTRY[k]}</td><td>{ro(r.n)}</td><td>{ro(r.down)}</td><td>{ro(r.up)}</td><td>{'+' if r.net > 0 else ''}{ro(r.net, 1)}%</td></tr>"
                   for k, r in t.sort_values("n", ascending=False).iterrows())
    return f"""<h2>Uniunea Europeană</h2>
<p>Pentru toată UE am măsurat doar lacurile de peste un kilometru pătrat: {lakes_de(e['n'])}. {ro(e['dry'])} au rămas aproape fără apă la vedere în cel puțin o vară: secate, golite sau acoperite de plante.</p>
<figure>{parts(v, "Verdictul pentru lacurile din UE")}<figcaption>{key(v)}</figcaption></figure>
<h3>Unde scad cele mai multe</h3>
<figure>{bars([(COUNTRY[k], r.share, f"{ro(r.down)} din {ro(r.n)}") for k, r in big.iterrows()], "Procentul lacurilor în scădere, pe țări")}<figcaption>Procentul lacurilor cu scădere clară, în țările cu cel puțin 20 de lacuri măsurate. Pragul e mai strict unde sunt mai multe lacuri, deci comparați țările cu prudență.</figcaption></figure>
<p><strong>De ce apare zero la Suedia și Finlanda.</strong> Acolo am testat {lakes_de(north['n'])}. Când verifici atâtea deodată, unele par să scadă doar din întâmplare, așa că pragul devine foarte strict. Cu numai unsprezece veri, niciun lac nu l-a trecut. Zero nu înseamnă însă că totul e neschimbat: după un prag obișnuit, {ro(north['down'])} par să scadă și doar {ro(north['up'])} par să crească. Nu putem spune care dintre ele scad cu adevărat.</p>
<p>Scăderile nu apar peste tot. În Danemarca, {ro(t.same.DK)} din {ro(t.n.DK)} lacuri sunt stabile, iar în Germania {ro(t.same.DE)} din {ro(t.n.DE)}. În Spania, {ro(t.unclear.ES)} din {ro(t.n.ES)} sunt „neclare”: majoritatea sunt lacuri de acumulare, care urcă și coboară mult de la un an la altul. Acolo o listă scurtă de scăderi nu înseamnă că apa e la adăpost.</p>
<h3>Cele mai mari pierderi din UE</h3>
<figure>{losses(eu, 14, True)}<figcaption>Hectare pierdute: media verilor 2024–2026 față de media verilor 2016–2018. {dammed} din cele 14 au un baraj cunoscut, deci nivelul poate depinde și de cât se consumă.</figcaption></figure>
<h3>Pe țări</h3>
<div class="scroll"><table><thead><tr><th>Țara</th><th>Lacuri</th><th>În scădere</th><th>În creștere</th><th>Suprafața totală</th></tr></thead><tbody>{rows}</tbody></table></div>
<p class="note">Suprafața totală: ultimele trei veri față de primele trei.</p>"""


def build():
    d, f = load("RO"), facts()
    s, k, v = f["steppe"], f["check"], f["verdicts"]
    total, rain, _ = steppe()
    pairs, _ = agreement()
    lowest = total.dropna().sort_values()
    before = lowest[lowest.index < 2022]
    down = v["shrinking"]
    strict = stricter(down)
    classes = [(name, v.get(key_, 0), color) for name, key_, color in CLASSES]
    ground = [("în mare parte verde", f["green"], "#5d8a66"), ("amestecat", f["mixed"], "#d3dcde"), ("în mare parte gol", f["bare"], "#b8895a")]
    last4 = [y for y in lowest.index[:4]]
    eu = load("EU") if "eu" in f else None
    nuntasi = d.set_index("hylak_id").loc[171404]
    days = pd.concat(map(pd.read_parquet, (c.CACHE / "RO").glob("*.dates.parquet")))
    nuntasi_day = float(days[(days.hylak_id == 171404) & (days.date.astype(str) == "20200929")].area_ha.iloc[0])
    calm = f.get("calm") or dict(n=0, typical=0, p90=0, jumpy=0)
    calm_note = "Niciunul nu s-a abătut cu peste 10%." if not calm["jumpy"] else f"{'Un lac s-a abătut' if calm['jumpy'] == 1 else str(calm['jumpy']) + ' lacuri s-au abătut'} cu peste 10% într-o vară."
    summary = [
        f"Din {lakes_de(f['ro_n'])} măsurate în România, <strong>la {ro(down)} suprafața de apă a scăzut clar</strong>. La {ro(v['growing'])} a crescut. O metodă mai strictă confirmă scăderea la <strong>{ro(strict['still'])}</strong>; la aproape toate celelalte, unsprezece veri nu ajung ca să fim siguri.",
        f"{ro(f['dry'])} au rămas aproape fără apă la vedere în cel puțin o vară: secate, golite sau acoperite de plante.",
        f"Cea mai puternică scădere e între Buzău și Brăila. Verile {min(last4)}–{max(last4)} au fost acolo <strong>cele mai sărace în apă din 1985 încoace</strong>. În 2026 apa a revenit în parte.",
        f"La {ro(f['green'])} dintre lacurile în scădere, locul apei e acum verde. Acolo poate fi vorba de stuf, nu neapărat de secetă.",
    ]
    if eu is not None:
        summary.append(f"În UE, din {lakes_de(f['eu']['n'])} de peste un kilometru pătrat, {ro(f['eu']['verdicts']['shrinking'])} sunt în scădere clară și {ro(f['eu']['verdicts']['growing'])} în creștere.")
    values = dict(
        summary="\n".join(f"<li>{x}</li>" for x in summary), eleven="unsprezece",
        ro_all=ro(len(pd.read_parquet(c.CACHE / "result_RO.parquet", columns=["hylak_id"]))), ro_n=ro(f["ro_n"]),
        ro_parts=parts(classes, "Verdictul pentru lacurile din România"), ro_parts_key=key(classes),
        down=ro(down), strict_still=ro(strict["still"]),
        strict_text=f"""<p>După o vară secetoasă vine adesea încă una. Testul folosit pentru hartă judecă fiecare vară ca și cum nu ar avea legătură cu cea dinainte, așa că poate lua câțiva ani uscați la rând drept o scădere de durată. Într&#8288;-&#8288;o simulare cu lacuri ca ale noastre, vede o tendință falsă în circa {ro(strict['alarms_published'])}% din cazuri, nu în 5%, cât ne propunem.</p>
<p>Am măsurat din nou aceleași lacuri și am ținut cont de asemănarea dintre veri. Așa, alarmele false coboară la circa {ro(strict['alarms'])}%. Din cele {ro(down)} de lacuri, <strong>{ro(strict['still'])} rămân clar în scădere</strong>, {ro(strict['unclear'])} devin neclare și {ro(strict['none'])} rămân fără verdict. Niciunul nu trece la creștere.</p>
<p><strong>Asta nu înseamnă că celelalte lacuri sunt bine.</strong> Testul strict ratează și multe scăderi reale. Numărul adevărat e probabil undeva între cele două, dar nu îl știm. Harta, tabelele și restul raportului folosesc în continuare prima metodă. <a href="https://github.com/robyroro/luciu/blob/main/experiments/summer-2/RESULTS.md">Rezultatele complete</a> sunt în engleză.</p>""",
        ground_parts=parts(ground, "Ce a rămas în locul apei"), ground_parts_key=key(ground),
        dams=f"Dintre lacurile în scădere, {ro(f['dammed'])} au un baraj cunoscut. Acolo nivelul poate fi coborât și intenționat, pentru lucrări sau consum.",
        losses=losses(d), steppe_n=s["of"],
        steppe_text=f"""<p>Aici sunt lacuri sărate și puțin adânci, ca Balta Albă și Balta Amara. Le-am urmărit împreună, înapoi până în 1985, cu un al doilea satelit. Am luat toate lacurile de peste 50 de hectare din zonă, nu doar pe cele care au scăzut.</p>
<p>Cele mai mici patru suprafețe din toată perioada sunt exact în {', '.join(map(str, sorted(last4)[:-1]))} și {max(last4)}. Minimul a fost în {int(lowest.index[0])}: {ro(lowest.iloc[0])} de hectare. Înainte de 2022, cel mai mic nivel fusese în {int(before.index[0])}, cu {ro(before.iloc[0])}.</p>""",
        steppe_line=line_chart(list(total.index), total.to_numpy(), "Suprafața lacurilor din câmpia Buzău–Brăila, 1985–2026", [int(before.index[0]), int(lowest.index[0])]),
        steppe_rain=balance_chart(list(rain.index), rain.anomaly.to_numpy(), "Balanța apei față de medie, pe ani"),
        steppe_after=f"""<p>Ne-am aștepta ca ploaia să explice totul, dar <strong>datele nu arată asta clar</strong>. Legătura dintre suprafața lacurilor și balanța ultimilor trei ani e slabă (corelație {ro(s['rho'], 2)}, iar din întâmplare se poate ajunge la {ro(s['chance_max'], 2)}). Anii 2000–2002 au fost mai uscați, și totuși lacurile au păstrat mai multă apă decât în 2022–2025.</p>
<p>Două explicații rămân deschise: apa subterană, canalele și pompările s&#8288;-&#8288;au schimbat, sau datele globale de ploaie sunt prea grosiere pentru o zonă atât de mică. Pentru un răspuns ar trebui măsurători locale ale pânzei freatice.</p>""",
        eu_section=eu_part(f["eu"], eu, f["north"]) if eu is not None else "", eu_csv=', <a href="data/EU.csv" download>UE (CSV)</a>' if eu is not None else "",
        scatter=scatter(pairs.s2.to_numpy(), pairs.ls.to_numpy(), "Sentinel-2 față de Landsat"),
        checks=f"""<p><strong>Alt satelit.</strong> Am ales la întâmplare 150 de lacuri din România și le-am măsurat din nou cu Landsat, alt satelit și alt mod de a recunoaște norii. Pe 60 le-am folosit ca să reglăm metoda. Cifrele de aici vin doar de la celelalte {ro(k['lakes'])}. La lacurile de peste 10 hectare, diferența tipică este de {ro(k['median_diff'], 1)}% din suprafața lacului, iar la nouă din zece măsurători e sub {ro(k['p90_diff'])}%. Dintre lacurile cu o schimbare de cel puțin 5%, {ro(k['same_sign'])} din {ro(k['clear'])} merg în aceeași direcție la ambii sateliți.</p>
<p><strong>Lacuri care n&#8288;-&#8288;ar trebui să se schimbe.</strong> Ne-am uitat la {ro(calm['n'])} de lacuri alese dintr&#8288;-&#8288;o zonă din Finlanda. Abaterea tipică a unei veri e de {ro(calm['typical'], 1)}%, iar nouă din zece sunt sub {ro(calm['p90'], 1)}%. {calm_note}</p>
<p><strong>O secare cunoscută.</strong> Lacul Nuntași a secat la sfârșitul verii 2020. În datele noastre avea {ro(nuntasi_day)} hectare pe 29 septembrie 2020, din circa {ro(nuntasi.usual_ha, -1)}. Harta verii tipice arată {ro(nuntasi.ha_2020)}, pentru că la începutul verii lacul era încă aproape plin. De aceea arătăm la fiecare lac și cea mai mică suprafață confirmată de două imagini din aceeași vară.</p>
<p><strong>Verificare cu ochiul.</strong> Am suprapus contururile peste imagini la 22 de lacuri din România și 27 din alte țări. Așa am găsit un lac foarte închis la culoare măsurat greșit și am corectat metoda. Am mai văzut că un lac suedez iese mult prea mic într-o vară cu ceață și că unele lacuri nordice „fără apă” sunt de fapt acoperite de plante. Nu am desenat contururi de mână, deci nu avem o eroare calculată față de teren.</p>
<p>Voiam să comparăm și cu harta globală a apei făcută de Comisia Europeană (JRC), dar serverul ei nu era disponibil.</p>""",
        english=f"""<p>We measured the summer extent of open water in {ro(f['ro_n'])} Romanian lakes (over 10 ha) from Sentinel-2 images, 2016–2026. It clearly fell in {ro(down)} and grew in {ro(v['growing'])}. A stricter method, which allows for dry years that follow one another, confirms {ro(strict['still'])} of the {ro(down)}; for nearly all the others eleven summers are too few to be sure, which does not mean they are well. {ro(f['dry'])} lakes had almost no open water in at least one summer (dried out, emptied or overgrown). In {ro(f['green'])} of the shrinking lakes the lost area is now green, which may mean reeds rather than drought.</p>
<p>In the plain between Buzău and Brăila, the {s['of']} lakes over 50 ha together held less water in {min(last4)}–{max(last4)} than in any other year with enough images since 1985. A three-year rainfall balance does not explain this well, so the cause stays open.</p>"""
        + (f"<p>Across the EU we measured {f['eu']['n']:,} lakes over 1 km²: {f['eu']['verdicts']['shrinking']:,} are shrinking and {f['eu']['verdicts']['growing']:,} are growing.</p>" if eu is not None else "")
        + "<p>The data show change in area, not its cause, and say nothing about depth. The interactive map is available in English.</p>")
    page = Template(Path(__file__).with_name("raport.tmpl.html").read_text("utf-8")).substitute(values)
    (WEB / "raport.html").write_text(page, "utf-8")
    print(json.dumps(f, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    build()
