"""Does the real catalogue still answer as the program expects? Not run by default: `python -m pytest -m live`.

One lake of about 2 km2, one month, one try, at most eight images for each satellite: some tens of megabytes."""
import geopandas as gpd
import pytest
from shapely.geometry import Point

from luciu import observations as obs, observe, sensors

pytestmark = pytest.mark.live
SMALL = observe.Rules(looks=2, candidates=4, max_cloud=40)


@pytest.fixture(scope="module")
def lake():
    """A circle inside Lake Razim, Romania: always open water."""
    spot = gpd.GeoSeries([Point(28.97, 44.88)], crs=4326).to_crs(32635).buffer(800).to_crs(4326)
    return gpd.GeoDataFrame(dict(waterbody_id=["outline:live-test"], outline_source=["test"], buffer_m=[0.0]), geometry=spot.values, crs=4326)


YEAR = {"landsat-7": 2001, "landsat-5": 2007}  # before the stripes, and while it still flew


@pytest.mark.parametrize("sensor", list(sensors.SENSORS))
def test_one_month_of_one_lake(lake, sensor, tmp_path):
    d = observe.run(tmp_path, lake, lake, [YEAR.get(sensor, 2024)], [8], sensor, SMALL, threads=2, say=lambda *_: None)
    r = d.iloc[0]
    assert len(d) == 1 and r.quality_status in (obs.GOOD, obs.SINGLE), r.to_dict()
    assert r.open_water_area_ha == pytest.approx(201, rel=0.05) and r.scene_ids and all(f"{YEAR.get(sensor, 2024)}-08" in k for k in r.observation_dates)
