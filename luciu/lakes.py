"""Lake outlines from HydroLAKES."""
import pyogrio

from .config import CACHE, EU, RAW

SHP = RAW / "hl" / "HydroLAKES_polys_v10_shp" / "HydroLAKES_polys_v10.shp"
HYDROLAKES = "HydroLAKES 1.0"
COLUMNS = ["Hylak_id", "Lake_name", "Country", "Lake_type", "Lake_area", "Elevation"]


def european_lakes():
    path = CACHE / "lakes_europe.parquet"
    if path.exists():
        import geopandas as gpd
        return gpd.read_parquet(path)
    lakes = pyogrio.read_dataframe(SHP, bbox=(-11, 34, 35, 71), columns=COLUMNS)
    lakes.columns = [c.lower() if c != "geometry" else c for c in lakes.columns]
    path.parent.mkdir(parents=True, exist_ok=True)
    lakes.to_parquet(path)
    return lakes


def country_lakes(code, min_km2):
    lakes = european_lakes()
    return lakes[(lakes.country == EU[code]) & (lakes.lake_area >= min_km2)].reset_index(drop=True)
