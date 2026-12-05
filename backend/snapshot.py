"""Portable copy of saved synthetic studies, used to seed a fresh install or Docker volume.

    python -m backend.snapshot   # rewrite backend/seed from backend/data
"""
from contextlib import closing
import json
from pathlib import Path
import shutil
import sqlite3
from tempfile import TemporaryDirectory

from .investigations import initialize, runs
from .storage import Store

ROOT = Path(__file__).resolve().parent
DB_NAME = "ekayantra.sqlite3"
# Uploaded images can contain a person's own files, so only generated studies are shared.
EXCLUDED_MODES = {"uploaded-images"}


def shareable_ids(store):
    # Oldest first, so the copy keeps the original rowid order the app sorts by.
    return [record["id"] for record in reversed(store.experiments())
            if record.get("origin") == "generated" and record.get("mode") not in EXCLUDED_MODES]


def write_snapshot(store, target, experiment_ids):
    """Write a standalone database and the matching PNGs for the given experiments into target."""
    target = Path(target)
    if target.exists():
        shutil.rmtree(target)
    with TemporaryDirectory() as tmp:
        snapshot = Store(Path(tmp) / "data")
        with snapshot.connect() as db:
            initialize(db)
            for eid in experiment_ids:
                db.execute("INSERT INTO experiments VALUES(?,?,?,?)",
                           (eid, "snapshot-" + eid, "snapshot", json.dumps(store.experiment(eid))))
                for task in store.tasks(eid):
                    db.execute("INSERT INTO tasks VALUES(?,?,?)", (task["id"], eid, json.dumps(task)))
                for run in reversed(store.evaluations(eid)):
                    db.execute("INSERT INTO evaluation_runs VALUES(?,?,?,?,?,?)",
                               (run["id"], eid, "snapshot-" + run["id"], run["status"], 0, json.dumps(run)))
                for run in reversed(runs(store, eid)):
                    db.execute("INSERT INTO investigations VALUES(?,?,?,?,?,?)",
                               (run["id"], eid, "snapshot-" + run["id"], run["status"], 0, json.dumps(run)))
        (target / "images").mkdir(parents=True)
        # SQLite's backup consolidates WAL pages into one self-contained file.
        with snapshot.connect() as original, closing(sqlite3.connect(target / DB_NAME)) as copy:
            original.backup(copy)
    copied = 0
    for eid in experiment_ids:
        for task in store.tasks(eid):
            for suffix in (".png", ".explanation.png"):
                source = store.images / (task["id"] + suffix)
                if source.is_file():
                    shutil.copyfile(source, target / "images" / source.name)
                    copied += 1
    return copied


def seed_if_empty(data_dir, seed_dir):
    """Copy the seed into data_dir when data_dir has no database yet."""
    data_dir, seed_dir = Path(data_dir), Path(seed_dir)
    if (data_dir / DB_NAME).exists() or not (seed_dir / DB_NAME).is_file():
        return False
    (data_dir / "images").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(seed_dir / DB_NAME, data_dir / DB_NAME)
    for image in (seed_dir / "images").glob("*.png"):
        shutil.copyfile(image, data_dir / "images" / image.name)
    return True


def main():
    store = Store(ROOT / "data")
    ids = shareable_ids(store)
    copied = write_snapshot(store, ROOT / "seed", ids)
    print(f"Wrote {len(ids)} experiments and {copied} images to {ROOT / 'seed'}")


if __name__ == "__main__":
    main()
