"""SQLite records and private image/data directories (one local deployment)."""
from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3
import time


class Store:
    def __init__(self, root: Path):
        self.root = root.resolve()
        self.images = self.root / "images"
        self.staging = self.root / "staging"
        self.images.mkdir(parents=True, exist_ok=True)
        self.staging.mkdir(parents=True, exist_ok=True)
        self.db = self.root / "ekayantra.sqlite3"
        with self.connect() as db:
            db.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS experiments (
                    id TEXT PRIMARY KEY, request_key TEXT UNIQUE NOT NULL,
                    request_hash TEXT NOT NULL, record TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS tasks (
                    id TEXT PRIMARY KEY, experiment_id TEXT NOT NULL REFERENCES experiments(id),
                    record TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS rejections (
                    id INTEGER PRIMARY KEY, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    configuration TEXT NOT NULL, evidence TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS scene_requests (
                    request_key TEXT PRIMARY KEY,
                    owner TEXT NOT NULL,
                    lease_until REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS provider_checks (provider TEXT, model TEXT, succeeded INTEGER, message TEXT, checked_at TEXT, PRIMARY KEY(provider,model));
                CREATE TABLE IF NOT EXISTS evaluation_runs (
                    id TEXT PRIMARY KEY,
                    experiment_id TEXT NOT NULL REFERENCES experiments(id) ON DELETE CASCADE,
                    request_key TEXT NOT NULL,
                    status TEXT NOT NULL,
                    lease_until REAL NOT NULL,
                    record TEXT NOT NULL,
                    UNIQUE (experiment_id, request_key));
                CREATE UNIQUE INDEX IF NOT EXISTS single_active_evaluation
                    ON evaluation_runs ((1)) WHERE status IN ('queued', 'running');
            """)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.db, timeout=30)
        db.execute("PRAGMA foreign_keys=ON")
        db.row_factory = sqlite3.Row
        try:
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def provider_check(self, provider, model, succeeded, message=""):
        with self.connect() as db:
            db.execute("INSERT OR REPLACE INTO provider_checks VALUES (?,?,?,?,strftime('%Y-%m-%dT%H:%M:%fZ','now'))",
                       (provider, model, int(succeeded), message))

    def checks(self):
        with self.connect() as db:
            return {(row["provider"], row["model"]): dict(row) for row in db.execute("SELECT * FROM provider_checks")}

    def experiments(self):
        with self.connect() as db:
            return [json.loads(r[0]) for r in db.execute("SELECT record FROM experiments ORDER BY rowid DESC")]

    def tasks(self, experiment_id=None):
        with self.connect() as db:
            if experiment_id:
                rows = db.execute("SELECT record FROM tasks WHERE experiment_id=? ORDER BY rowid", (experiment_id,))
            else:
                rows = db.execute("SELECT record FROM tasks ORDER BY rowid DESC")
            return [json.loads(r[0]) for r in rows]

    def experiment(self, experiment_id):
        with self.connect() as db:
            row = db.execute("SELECT record FROM experiments WHERE id=?", (experiment_id,)).fetchone()
            return json.loads(row[0]) if row else None

    def task(self, task_id):
        with self.connect() as db:
            row = db.execute("SELECT record FROM tasks WHERE id=?", (task_id,)).fetchone()
            return json.loads(row[0]) if row else None

    @staticmethod
    def _evaluation_record(row):
        status = row["status"]
        if status in ("queued", "running") and row["lease_until"] <= time.time():
            status = "interrupted"
        return dict(json.loads(row["record"]), status=status)

    def evaluations(self, experiment_id):
        with self.connect() as db:
            return [self._evaluation_record(row) for row in db.execute(
                "SELECT * FROM evaluation_runs WHERE experiment_id=? ORDER BY rowid DESC", (experiment_id,)
            )]

    def enqueue_evaluation(self, run, request_key):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute(
                "SELECT * FROM evaluation_runs WHERE experiment_id=? AND request_key=?",
                (run["experimentId"], request_key),
            ).fetchone()
            if existing:
                return self._evaluation_record(existing), False
            db.execute("""UPDATE evaluation_runs SET status='interrupted'
                          WHERE status IN ('queued', 'running') AND lease_until<=?""", (time.time(),))
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='investigations'").fetchone():
                if db.execute("SELECT 1 FROM investigations WHERE status='running' AND lease>?",(time.time(),)).fetchone():
                    raise sqlite3.IntegrityError("An investigation is already running.")
            db.execute("INSERT INTO evaluation_runs VALUES (?, ?, ?, 'queued', ?, ?)",
                       (run["id"], run["experimentId"], request_key, time.time() + run.get("leaseSeconds", 180), json.dumps(run)))
            return dict(run, status="queued"), True

    def save_evaluation(self, run, status):
        with self.connect() as db:
            updated = db.execute(
                """UPDATE evaluation_runs SET status=?, lease_until=?, record=?
                   WHERE id=? AND status IN ('queued', 'running') AND lease_until>?""",
                (status, time.time() + run.get("leaseSeconds", 180), json.dumps(run), run["id"], time.time()),
            )
            if updated.rowcount and (run["summary"]["correct"] or run["summary"]["incorrect"]):
                db.execute("UPDATE experiments SET record=json_set(record, '$.evaluationStatus', 'evaluated') WHERE id=?",
                           (run["experimentId"],))
            return bool(updated.rowcount)

    def requeue_unattempted(self, run_id):
        """Reopen a stopped run while retaining every recorded attempt."""
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT * FROM evaluation_runs WHERE id=? AND status IN ('partial', 'failed')", (run_id,)
            ).fetchone()
            if not row:
                return None
            record = json.loads(row["record"])
            if len(record["results"]) >= record["taskCount"]:
                return None
            record.pop("finishedAt", None)
            db.execute(
                "UPDATE evaluation_runs SET status='queued', lease_until=?, record=? WHERE id=?",
                (time.time() + 180, json.dumps(record), run_id),
            )
            return record

    def delete_experiment(self, experiment_id: str) -> list[str] | None:
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute("SELECT id FROM experiments WHERE id=?", (experiment_id,)).fetchone()
            if not existing:
                return None
            active = db.execute("""SELECT 1 FROM evaluation_runs WHERE experiment_id=?
                                   AND status IN ('queued', 'running') AND lease_until>?""",
                                (experiment_id, time.time())).fetchone()
            if active:
                raise ValueError("An evaluation is running. Wait for it to finish before deleting the experiment.")
            task_rows = db.execute("SELECT id FROM tasks WHERE experiment_id=?", (experiment_id,)).fetchall()
            task_ids = [row[0] for row in task_rows]
            db.execute("DELETE FROM tasks WHERE experiment_id=?", (experiment_id,))
            db.execute("DELETE FROM experiments WHERE id=?", (experiment_id,))
        for task_id in task_ids:
            for suffix in (".png", ".explanation.png"):
                (self.images / f"{task_id}{suffix}").unlink(missing_ok=True)
        return task_ids
