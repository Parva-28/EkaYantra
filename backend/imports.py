"""Reviewed image imports and bounded spreadsheet parsing."""
from base64 import b64decode
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
from itertools import islice
import json
from uuid import uuid4
from zipfile import ZipFile

from openpyxl import load_workbook
from .image_input import MAX_UPLOAD_PIXELS, decode_image_png


def spreadsheet(encoded):
    raw = b64decode(encoded, validate=True)
    if len(raw) > 4_000_000:
        raise ValueError("Choose an Excel workbook smaller than 4 MB.")
    with ZipFile(BytesIO(raw)) as archive:
        if sum(f.file_size for f in archive.infolist()) > 24_000_000:
            raise ValueError("The expanded workbook is too large.")
    workbook = load_workbook(BytesIO(raw), read_only=True, data_only=True, keep_links=False)
    try:
        sheets = []
        for sheet in list(workbook)[:12]:
            rows = []
            for row in islice(sheet.iter_rows(max_col=20, values_only=True), 202):
                values = [v.strftime("%B %Y") if isinstance(v, datetime) else str(v) if v is not None else "" for v in row]
                if any(values):
                    rows.append(values)
            if rows:
                # Every row is padded to max_col, so drop the empty columns after the last one holding data.
                width = max(i + 1 for values in rows for i, value in enumerate(values) if value)
                sheets.append(dict(name=sheet.title, rows=[values[:width] for values in rows]))
        if not sheets:
            raise ValueError("The workbook has no readable data. Save formula results in Excel before importing.")
        return {"sheets": sheets}
    finally:
        workbook.close()


def import_images(store, body, key):
    payload = body.model_dump()
    digest = sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    moved = []
    try:
        with store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute("SELECT request_hash,record FROM experiments WHERE request_key=?", (key,)).fetchone()
            if existing:
                if existing["request_hash"] != digest:
                    raise ValueError("This submission was already saved with different images.")
                return json.loads(existing["record"])
            eid = uuid4().hex
            tasks = []
            now = datetime.now(timezone.utc).isoformat()
            for item in body.images:
                try:
                    png = decode_image_png(item.image, max_input_pixels=MAX_UPLOAD_PIXELS)
                except ValueError as error:
                    raise ValueError(f"{item.name}: {error}") from None
                tid = uuid4().hex
                path = store.images / f"{tid}.png"
                path.write_bytes(png)
                moved.append(path)
                image_url = f"/api/tasks/{tid}/image"
                tasks.append(dict(id=tid, experimentId=eid, title=item.name, family=body.family,
                    questionType="described-scene", difficulty="medium", seed="", source="User-uploaded image",
                    verificationStatus="human-verified", reviewedAt=now, question=item.question,
                    referenceAnswer=item.answer, answer=item.answer, explanation=f"Reviewer confirmed: {item.answer}",
                    assumptions="Answer using only the visible image.", diagram={}, configuration={"mode":"uploaded-images"},
                    questionImage=image_url, modelInputImage=image_url, explanationImage=f"/api/tasks/{tid}/explanation",
                    imageSha256=sha256(png).hexdigest(), reviewedImageSha256=sha256(png).hexdigest()))
            record = dict(id=eid,name=body.name,family=body.family,questionType="described-scene",difficulty="medium",
                seed="",taskCount=len(tasks),taskIds=[t["id"] for t in tasks],origin="generated",mode="uploaded-images",
                verificationStatus="human-verified",evaluationStatus="not-evaluated",createdAt=now,
                source="User-uploaded images")
            db.execute("INSERT INTO experiments VALUES (?,?,?,?)",(eid,key,digest,json.dumps(record)))
            for task in tasks:
                db.execute("INSERT INTO tasks VALUES (?,?,?)",(task["id"],eid,json.dumps(task)))
            return record
    except BaseException:
        for path in moved:
            path.unlink(missing_ok=True)
        raise
