"""The page counts the years behind a verdict itself. The count must be the one the verdict was made with."""
import json
import shutil
import subprocess

import pandas as pd
import pytest

from luciu import anomaly, publish

PAGE = publish.WEB.parent
SCRIPT = """
import { readFileSync } from 'node:fs';
import { basis, basisRange, sentences } from './monthly.js';
import { T, fmt } from './i18n.js';
const w = JSON.parse(readFileSync(process.argv[2], 'utf-8')); const out = { months: [], lakes: {}, summer: {} };
for (const l of w.lakes) {
  l.y0 = +w.first.slice(0, 4); l.min = w.min_years; out.lakes[l.id] = basisRange(l);
  l.a.forEach((_, i) => out.months.push([l.id, i, l.e[i], basis(l, i), ...['ro', 'en'].map((g) => sentences(l, i, T[g], (x) => fmt(g, x)))]));
}
for (const g of ['ro', 'en']) out.summer[g] = T[g].basis(10, 2016, 2026);
console.log(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    if not (PAGE / "monthly.js").exists() or not shutil.which("node"):
        pytest.skip("needs the website and Node.js")
    folder = tmp_path_factory.mktemp("page")
    for f in PAGE.glob("*.js"):
        shutil.copyfile(f, folder / f.name)
    (folder / "package.json").write_text('{"type": "module"}')
    (folder / "ask.js").write_text(SCRIPT, "utf-8")
    r = subprocess.run(["node", "ask.js", str(publish.WEB / "world.json")], cwd=folder, capture_output=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


@pytest.fixture(scope="module")
def published():
    d = pd.read_csv(publish.WEB / "world" / "anomalies.csv")
    first = json.loads((publish.WEB / "world.json").read_text("utf-8"))["first"]
    d["id"] = d.waterbody_id.str.split(":").str[1].astype(int)
    d["i"] = (d.observation_period.str[:4].astype(int) - int(first[:4])) * 12 + d.observation_period.str[5:].astype(int) - int(first[5:])
    return d


def test_the_page_shows_the_years_the_verdict_was_made_with(page, published):
    want = published.set_index(["id", "i"])
    judged = 0
    for lake, i, letter, years, ro, en in page["months"]:
        if letter == "-":
            assert years == 0 and ro[1] == en[1] == ""  # no verdict, so nothing to rest on
            continue
        judged += 1
        assert years == want.earlier_years[lake, i] >= anomaly.MIN_YEARS
        assert ro[1] == f"Bazat pe {years} ani dinainte{', minimul cerut' if years == anomaly.MIN_YEARS else ''}."
        assert en[1] == f"Based on {years} earlier years{', the minimum required' if years == anomaly.MIN_YEARS else ''}."
        assert ro[2] and en[2] and "undefined" not in " ".join(ro + en)
    assert judged == (published.status != anomaly.UNKNOWN).sum() > 0


def test_a_lake_on_the_map_shows_the_years_behind_its_colour(page, published):
    for lake, g in published.groupby("id"):
        odd, usual = g[g.status.isin([anomaly.LOW, anomaly.HIGH])], g[g.status == anomaly.NORMAL]
        k = odd if len(odd) else usual
        assert page["lakes"][str(lake)] == ([k.earlier_years.min(), k.earlier_years.max()] if len(k) else None)


def test_summer_verdicts_name_their_summers(page):
    assert page["summer"] == dict(ro="Bazat pe 10 veri măsurate între 2016 și 2026.", en="Based on 10 measured summers between 2016 and 2026.")
