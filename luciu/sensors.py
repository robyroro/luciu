"""The two satellite families, behind the same three questions: which images exist, what hides the ground, what is water."""
import numpy as np
import pandas as pd
import rasterio
import requests
from shapely.geometry import shape

from .measure import GDAL, _warped, _window, open_image
from .scenes import _post, tile_of
from .water import BLACK_GREEN, BLACK_SWIR, DRY, UNKNOWN, WATER, classify, mndwi, reflectance

BRIGHT = 2    # snow, ice or salt crust: neither surely open water nor surely dry ground
MAX_ZENITH = 70  # degrees; with the sun lower than 20 degrees above the horizon reflectance is not dependable


class Damaged(RuntimeError):
    """The file is there but unusable, today and tomorrow: go on without it."""


FLAT = 0.03  # a mirror adds the same light to every band; dry beds are brighter in short-wave infrared than in green by 0.04 or more


def doubt(labels, green, swir, called_water):
    """Pixels the index calls dry although they are darker than dry ground ever is, or although the provider calls them water and
    their spectrum is flat, as sun glint is. The provider's word alone is not enough: ESA also calls many freshly dried beds water."""
    return (labels == DRY) & ((called_water & (swir - green < FLAT)) | ((green < BLACK_GREEN) & (swir < BLACK_SWIR)))


def pages(body):
    with requests.Session() as s:
        while body:
            page = _post(s, body)
            yield from page["features"]
            nxt = [l for l in page.get("links", []) if l["rel"] == "next"]
            body = {**body, **nxt[0]["body"]} if nxt else None


def read_band(href, lake, nearest_fit=True):
    """One band on the lake's own grid. The quick aligned read is used only when both grids share their corners."""
    with rasterio.Env(**GDAL):
        try:
            d = open_image(href)
        except rasterio.errors.RasterioIOError as e:
            if "not recognized" in str(e):  # it answers, but not with an image; open_image has already tried four times
                raise Damaged(href) from e
            raise
    with rasterio.Env(**GDAL), d:
        if d.crs is None:
            raise Damaged(href)
        off = [(lake.x0 - d.bounds.left) / lake.pixel, (d.bounds.top - lake.y1) / lake.pixel]
        aligned = nearest_fit and d.crs.to_epsg() == lake.epsg and lake.pixel >= d.res[0] and np.allclose(off, np.round(off), atol=1e-6)
        return _window(d, lake) if aligned else _warped(d, lake)


class Sentinel2:
    name, collection, pixel = "sentinel-2", "sentinel-2-l2a", 20
    method, cells = "s2-month-4", "sentinel-2"
    ties = (WATER,)

    @staticmethod
    def search(box, start, end, max_cloud):
        rows = []
        for f in pages({"collections": ["sentinel-2-l2a"], "bbox": box, "limit": 1000, "datetime": f"{start}T00:00:00Z/{end}T23:59:59Z",
                        "query": {"eo:cloud_cover": {"lt": max_cloud}}, "fields": {"include": [
                            "id", "geometry", "links", "assets.B03.href", "assets.B11.href", "assets.SCL.href", "properties.datetime",
                            "properties.eo:cloud_cover", "properties.s2:mgrs_tile", "properties.s2:processing_baseline",
                            "properties.s2:mean_solar_zenith", "properties.grid:code", "properties.view:sun_elevation"]}}):
            p, a = f["properties"], f["assets"]
            rows.append(dict(id=f["id"], date=p["datetime"][:10], look=f["id"].split("_")[2], tile=tile_of(f), cloud=p["eo:cloud_cover"],
                             zenith=p.get("s2:mean_solar_zenith", 90 - p.get("view:sun_elevation", np.nan)), baseline=p["s2:processing_baseline"], geometry=shape(f["geometry"]),
                             green=a["B03"]["href"], swir=a["B11"]["href"], quality=a["SCL"]["href"]))
        d = pd.DataFrame(rows, columns=["id", "date", "look", "tile", "cloud", "zenith", "baseline", "geometry", "green", "swir", "quality"])
        return d.sort_values(["baseline", "id"]).drop_duplicates(["tile", "look"], keep="last").reset_index(drop=True)

    @staticmethod
    def quality(item, lake):
        return read_band(item.quality, lake)

    @staticmethod
    def veil(scl):
        """What the quality layer alone says is hidden. Shadow is left open: dark water is often mistaken for it."""
        return np.where(np.isin(scl, (0, 1, 8, 9, 10)), UNKNOWN, np.where(scl == 11, BRIGHT, DRY)).astype("uint8")

    @staticmethod
    def labels(item, lake, scl):
        """The published rule for water, plus one thing it never needed in summer: ice is bright in green and dark in
        short-wave infrared, exactly like water. So what ESA's classification calls snow or ice is set apart. That class also takes in
        the white crust of salt lakes, in any season. Returns the labels and where they are in doubt."""
        return Sentinel2.judge(read_band(item.green, lake), read_band(item.swir, lake), item.baseline, scl)

    @staticmethod
    def judge(g, w, baseline, scl):
        """`labels` for bands already read."""
        scl = np.where((w == 0) | (g == 0), 0, scl)
        green, swir = reflectance(g, baseline), reflectance(w, baseline)
        out = classify(green, swir, scl)
        out[(scl == 11)] = BRIGHT
        return out, doubt(out, green, swir, scl == 6)


class Landsat:
    """Landsat 8 and 9. Same index as above, but another satellite, another atmospheric correction and another cloud mask."""
    name, collection, pixel = "landsat-8-9", "landsat-c2-l2", 30
    method, cells = "landsat-month-4", "landsat-8-9"
    platforms = ("landsat-8", "landsat-9")
    ties = (WATER,)

    @classmethod
    def search(cls, box, start, end, max_cloud):
        rows = []
        for f in pages({"collections": ["landsat-c2-l2"], "bbox": box, "limit": 1000, "datetime": f"{start}T00:00:00Z/{end}T23:59:59Z",
                        "query": {"eo:cloud_cover": {"lt": max_cloud}, "platform": {"in": list(cls.platforms)}}, "fields": {"include": [
                            "id", "geometry", "links", "assets.green.href", "assets.swir16.href", "assets.qa_pixel.href",
                            "properties.datetime", "properties.eo:cloud_cover", "properties.view:sun_elevation"]}}):
            p, a = f["properties"], f["assets"]
            path = f["id"].split("_")[2][:3]
            rows.append(dict(id=f["id"], date=p["datetime"][:10], look=p["datetime"][:10] + "_" + path, tile=f["id"].split("_")[2], cloud=p["eo:cloud_cover"],
                             zenith=90 - p.get("view:sun_elevation", np.nan), geometry=shape(f["geometry"]),
                             green=a["green"]["href"], swir=a["swir16"]["href"], quality=a["qa_pixel"]["href"]))
        d = pd.DataFrame(rows, columns=["id", "date", "look", "tile", "cloud", "zenith", "geometry", "green", "swir", "quality"])
        return d.sort_values("id").drop_duplicates(["tile", "look"], keep="last").reset_index(drop=True)

    @staticmethod
    def quality(item, lake):
        return read_band(item.quality, lake, False)

    @staticmethod
    def veil(qa):
        hidden = ((qa & 0b1111) > 0) | (qa == 0)
        return np.where(hidden, UNKNOWN, np.where((qa & 32) > 0, BRIGHT, DRY)).astype("uint8")

    @staticmethod
    def labels(item, lake, qa):
        g, w = read_band(item.green, lake, False), read_band(item.swir, lake, False)
        green, swir = (np.clip(x * 0.0000275 - 0.2, 0, None) for x in (g, w))
        wet = (mndwi(green, swir) > 0) | (((qa & 128) > 0) & (swir < 0.08))
        out = np.where(wet, WATER, DRY).astype("uint8")
        out[((qa & 16) > 0) & ~wet] = UNKNOWN
        veil = Landsat.veil(qa)
        out[veil == BRIGHT] = BRIGHT
        out[(veil == UNKNOWN) | (g == 0) | (w == 0)] = UNKNOWN
        return out, doubt(out, green, swir, (qa & 128) > 0)


class Landsat7(Landsat):
    """Only for the test in experiments/landsat-history/OLDER.md. Since May 2003 a fifth of every image is missing in stripes, which count as unseen."""
    name = cells = "landsat-7"
    method, platforms = "landsat-7-month-4", ("landsat-7",)


class Landsat5(Landsat):
    """Only for the same test. It never flew together with Sentinel-2."""
    name = cells = "landsat-5"
    method, platforms = "landsat-5-month-4", ("landsat-5",)


SENSORS = {s.name: s for s in (Sentinel2, Landsat, Landsat7, Landsat5)}


class Sentinel2Half(Sentinel2):
    """Method 5 reads the same images in the same way. Only a pixel that is water in exactly half of its clear looks is treated differently:
    `ties` says how such pixels are read, and the area is the mean of the readings. Method 4 has one reading, all water; here they count half."""
    method = cells = "s2-month-5"
    ties = (WATER, DRY)


class LandsatHalf(Landsat):
    method = cells = "landsat-month-5"
    ties = (WATER, DRY)


METHODS = {4: SENSORS, 5: {s.name: s for s in (Sentinel2Half, LandsatHalf)}}
CURRENT = 4  # 5 is written and tested, but not yet checked on lakes nobody has looked at
