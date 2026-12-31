"""Files that survive interruptions, and caches that know which settings they were made with."""
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
import re
import tempfile
import time
from pathlib import Path

import shapely

SCHEMA = 1  # layout of the cache folders; raise it when files change meaning


def brief(error):
    """An error in a few words, without the signed part of web addresses."""
    return re.sub(r"\?\S*", "", f"{type(error).__name__}: {error}")[:300]


class StaleCache(RuntimeError):
    """The cache was made with other settings than the ones asked for now."""


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@contextmanager
def atomic(path):
    """Write to a neighbour file and move it into place, so a reader never sees half a file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(prefix=".", suffix=path.suffix, dir=path.parent)
    os.close(handle)
    part = Path(name)
    try:
        yield part
        for i in range(6):
            try:
                os.replace(part, path)
                break
            except PermissionError:  # Windows, while another program holds the old file open
                if i == 5:
                    raise
                time.sleep(0.1 * 2 ** i)
    finally:
        part.unlink(missing_ok=True)


def write_json(path, value, **kw):
    with atomic(path) as t:
        t.write_text(json.dumps(value, ensure_ascii=False, default=str, **kw), "utf-8", newline="\n")


def fingerprint(value):
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def outlines_digest(lakes):
    """Changes when a lake is added, removed or redrawn; does not depend on the order of the rows."""
    h = hashlib.sha256()
    ids = lakes.hylak_id.astype(int) if "hylak_id" in lakes else lakes.waterbody_id  # own outlines have no HydroLAKES number
    for hid, wkb in sorted(zip(ids, shapely.to_wkb(shapely.normalize(lakes.geometry.values)))):
        h.update(str(hid).encode() + wkb)
    return h.hexdigest()[:16]


class Job:
    """A cache folder with a manifest: the settings, the state of each task, and a log.

    status is `running` while work goes on or after a crash, `incomplete` when some tasks failed, `complete` otherwise."""

    def __init__(self, folder, settings, adopt=False):
        self.folder, self.path = Path(folder), Path(folder) / "manifest.json"
        self.folder.mkdir(parents=True, exist_ok=True)
        settings = json.loads(json.dumps(settings, default=str))
        if self.path.exists():
            self.data = json.loads(self.path.read_text("utf-8"))
            old = self.data["settings"]
            changed = sorted(k for k in {*old, *settings} if old.get(k) != settings.get(k))
            if self.data["schema"] != SCHEMA:
                changed.insert(0, "schema")
            if changed:
                raise StaleCache(f"{self.folder} was made with other settings ({', '.join(changed)}). "
                                 "Choose another --tag, or remove the folder to start over.")
        elif any(self.folder.iterdir()) and not adopt:
            raise StaleCache(f"{self.folder} has no manifest, so its settings are unknown. Pass --adopt if you know it was made "
                             "with these settings, or choose another --tag.")
        else:
            self.data = dict(schema=SCHEMA, fingerprint=fingerprint(settings), settings=settings, created=now(), adopted=bool(
                adopt and any(self.folder.iterdir())), tasks={})
        self.save("running")

    def save(self, status=None):
        self.data["status"] = status or self.data["status"]
        self.data["updated"] = now()
        self.saved = time.time()
        write_json(self.path, self.data, indent=1)

    def task(self, name, **state):
        self.data["tasks"][str(name)] = state
        self.log("task", name=name, **state)
        if time.time() - self.saved > 5:  # the log has every task at once; the manifest follows, so long jobs do not rewrite it all day
            self.save()

    def finish(self):
        bad = [k for k, t in self.data["tasks"].items() if t.get("status") == "failed"]
        self.save("incomplete" if bad else "complete")
        self.log(self.data["status"], failed=bad)
        return bad

    def log(self, event, **fields):
        with open(self.folder / "log.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(dict(time=now(), event=event, **fields), ensure_ascii=False, default=str) + "\n")
