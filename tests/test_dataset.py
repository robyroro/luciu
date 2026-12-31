import json

import pandas as pd
import pytest

from luciu import dataset

HERE = (dataset.c.ROOT / "dataset" / "README.md").exists()
pytestmark = pytest.mark.skipif(not HERE, reason="the published tables are not part of the package")


def test_the_folder_describes_itself_and_notices_a_changed_file(tmp_path):
    files = dataset.build(tmp_path / "out")
    assert dataset.verify(tmp_path / "out") and (tmp_path / "out" / "README.md").exists()
    for f in files:
        d = pd.read_parquet(tmp_path / "out" / f["path"])
        assert len(d) == f["rows"] and list(d.columns) == f["columns"]
    (tmp_path / "out" / files[0]["path"]).write_bytes(b"changed")
    assert not dataset.verify(tmp_path / "out")


def test_tables_with_openstreetmap_names_carry_their_licence_and_no_lake_is_twice():
    t = dataset.tables()
    assert "name" in t["summer_trends"][0] and t["summer_trends"][2] == t["summer_areas"][2] == "ODbL-1.0"
    assert t["summer_trends"][0].hylak_id.is_unique
    for name in ("monthly_observations", "monthly_anomalies"):
        assert t[name][2] == "CC-BY-4.0" and not {"name", "dam", "nearest_settlement"} & set(t[name][0])
    areas = t["summer_areas"][0]
    assert areas.open_water_area_ha.isna().any() and not areas.duplicated(["hylak_id", "summer"]).any()


def test_a_folder_with_other_things_is_left_alone(tmp_path):
    (tmp_path / "mine.txt").write_text("keep")
    with pytest.raises(SystemExit):
        dataset.build(tmp_path)
    assert [p.name for p in tmp_path.iterdir()] == ["mine.txt"]
