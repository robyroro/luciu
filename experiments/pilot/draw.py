"""How the pilot's random lakes were drawn: one natural lake and one reservoir per continent, 1 to 100 km², fixed seed.
Run it again and it prints the same ids. Nothing was replaced after looking at the results."""
from luciu.catalog import index, pick

SEED = 20261231

if __name__ == "__main__":
    table = index()
    for continent in sorted(table.continent.unique()):
        for kind in ("lake", "reservoir"):
            r = pick(table, continents=[continent], kinds=[kind], min_km2=1, max_km2=100).sort_values("hylak_id").sample(1, random_state=SEED).iloc[0]
            print(f"{r.hylak_id:8d}  {continent:14s} {kind:10s} {r.lake_area:7.2f} km2  {(r.south + r.north) / 2:7.2f} {(r.west + r.east) / 2:8.2f}  {r.country}, {r.lake_name}")
    far_north = pick(table, bounds=(-180, 66.6, 180, 72), min_km2=1, max_km2=100).sort_values("hylak_id").sample(1, random_state=SEED).iloc[0]
    print(f"{far_north.hylak_id:8d}  above the Arctic Circle, {far_north.lake_area} km2, {far_north.south:.2f} {far_north.west:.2f} {far_north.country}")
