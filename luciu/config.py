import os
from pathlib import Path

# the project folder; for an installed package, the folder it is run from
_HERE = Path(__file__).resolve().parent.parent
ROOT = Path(os.environ.get("LUCIU_HOME") or (_HERE if (_HERE / "web").exists() else Path.cwd()))
RAW = ROOT / "data" / "raw"
CACHE = ROOT / "data" / "cache"
OUT = ROOT / "data"

YEARS = range(2016, 2027)
MONTHS = (7, 8, 9)
LOOKS_PER_MONTH = 3      # clearest images used per lake and month
MAX_TILE_CLOUD = 70      # %
PIXEL = 20               # metres
BUFFER = 120             # metres around the known outline where water is still counted
MAX_UNKNOWN = 0.05       # share of the zone that may be hidden for a single-date area

EU = {
    "AT": "Austria", "BE": "Belgium", "BG": "Bulgaria", "HR": "Croatia", "CY": "Cyprus",
    "CZ": "Czech Republic", "DK": "Denmark", "EE": "Estonia", "FI": "Finland", "FR": "France",
    "DE": "Germany", "GR": "Greece", "HU": "Hungary", "IE": "Ireland", "IT": "Italy",
    "LV": "Latvia", "LT": "Lithuania", "LU": "Luxembourg", "MT": "Malta", "NL": "Netherlands",
    "PL": "Poland", "PT": "Portugal", "RO": "Romania", "SK": "Slovakia", "SI": "Slovenia",
    "ES": "Spain", "SE": "Sweden",
}
