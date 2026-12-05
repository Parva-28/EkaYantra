import json

from fastapi.testclient import TestClient

from backend.main import create_app
from backend.service import generate_experiment
from backend.snapshot import DB_NAME, seed_if_empty, shareable_ids, write_snapshot
from backend.storage import Store


def _generated(store, seed):
    config = dict(family="bar-pie-charts", questionType="bar-comparison", difficulty="medium",
                  taskCount=1, seed=seed, name=f"Snapshot {seed}")
    return generate_experiment(store, config, f"snapshot-test-{seed}")


def test_snapshot_excludes_uploads_and_seeds_only_an_empty_data_dir(tmp_path, monkeypatch):
    source = Store(tmp_path / "source")
    first, second = _generated(source, "a"), _generated(source, "b")
    upload = dict(first, id="upload-1", mode="uploaded-images", origin="generated")
    with source.connect() as db:
        db.execute("INSERT INTO experiments VALUES(?,?,?,?)", ("upload-1", "upload", "x", json.dumps(upload)))

    ids = shareable_ids(source)
    assert ids == [first["id"], second["id"]]
    copied = write_snapshot(source, tmp_path / "seed", ids)
    assert copied == 4  # clean and proof PNG for each task

    target = tmp_path / "fresh"
    monkeypatch.setenv("EKAYANTRA_SEED_DIR", str(tmp_path / "seed"))
    with TestClient(create_app(target)) as client:
        listed = [item["id"] for item in client.get("/api/experiments").json()]
        assert listed == [second["id"], first["id"]]
        task = client.get(f"/api/experiments/{first['id']}").json()["tasks"][0]
        assert client.get(f"/api/tasks/{task['id']}/image").status_code == 200

    assert not seed_if_empty(target, tmp_path / "seed")
    assert (target / DB_NAME).is_file()
