from base64 import b64encode
from io import BytesIO
from datetime import datetime
from openpyxl import Workbook
from fastapi.testclient import TestClient
from PIL import Image
import pytest

from backend.evaluation import score_answer
from backend.main import create_app
from backend.tests.mock_app import MockVisionProvider
from backend.image_input import MODEL_IMAGE_PIXELS


@pytest.mark.parametrize(("reply", "grade"), [
    ("Jamie Rivera", "correct"),
    ("**JAMIE RIVERA**.", "correct"),
    ("The name of the student is **JAMIE RIVERA**.", "correct"),
    ("Name of the student: Jamie Rivera.", "correct"),
    ("The student's name on the certificate is **JAMIE RIVERA**.", "correct"),
    ("The student’s name is Jamie Rivera.", "correct"),
    ("Based on the certificate provided, the name of the student is **Jamie Rivera**.", "correct"),
    ("Based on the certificate provided, the name of the student is **Alex Rivera**.", "incorrect"),
    ("The teacher's name on the certificate is Jamie Rivera.", "incorrect"),
    ("The student's name on the certificate is not Jamie Rivera.", "incorrect"),
    ("The name of the student is **Alex Rivera**.", "incorrect"),
    ("The name of the student is not **Jamie Rivera**.", "incorrect"),
    ("The name of the student is **Jamie Rivera** or **Alex Rivera**.", "incorrect"),
    ("The name of the teacher is **Jamie Rivera**.", "incorrect"),
])
def test_reviewed_name_answers_require_an_exact_answer_after_unwrapping(reply, grade):
    task = {"questionType": "described-scene", "family": "object-scenes",
            "question": "What is the name of the Student", "referenceAnswer": "Jamie Rivera"}
    assert score_answer(task, reply)[0] == grade


def test_import_resizes_high_resolution_jpeg(tmp_path):
    original_size = (5462, 3875)
    jpeg = BytesIO()
    Image.new("RGB", original_size, "white").save(jpeg, format="JPEG")
    image = {"name": "sample.jpg.jpeg", "image": b64encode(jpeg.getvalue()).decode(),
             "question": "What colour is the image?", "answer": "white", "confirmed": True}
    payload = {"name": "Large reviewed upload", "family": "object-scenes", "images": [image]}
    with TestClient(create_app(tmp_path)) as client:
        response = client.post("/api/images/import", json=payload,
                               headers={"Idempotency-Key": "large-reviewed-test"})
        assert response.status_code == 201, response.text
        task_id = response.json()["taskIds"][0]
        image_response = client.get(f"/api/tasks/{task_id}/image")
        with Image.open(BytesIO(image_response.content)) as saved:
            assert saved.format == "PNG"
            assert saved.width * saved.height <= MODEL_IMAGE_PIXELS
            assert abs(saved.width / saved.height - original_size[0] / original_size[1]) < 0.002
        bad = client.post("/api/images/import", json=dict(payload, images=[dict(image, image="not an image")]),
                          headers={"Idempotency-Key": "bad-reviewed-test"})
        assert bad.status_code == 422
        assert "sample.jpg.jpeg: Choose a readable" in bad.json()["detail"]


def test_excel_columns_dates_and_image_import_review_evaluation_restart(tmp_path):
    book=Workbook()
    book.active.append(["Period","Sales","Notes"])
    for month,value in [(1,40000),(2,55000),(3,50000)]:
        book.active.append([datetime(2026,month,1),value,"example"])
    stream=BytesIO();book.save(stream)
    png=BytesIO();Image.new("RGB",(200,150),"black").save(png,format="PNG")
    image=dict(name="review.png",image=b64encode(png.getvalue()).decode(),
               question="What colour is the cat?",answer="black",confirmed=True)
    payload=dict(name="Reviewed upload test",family="object-scenes",images=[image])
    with TestClient(create_app(tmp_path,evaluation_provider=MockVisionProvider())) as client:
        data=client.post("/api/charts/workbook",json={"content":b64encode(stream.getvalue()).decode()})
        assert data.status_code==200
        rows=data.json()["sheets"][0]["rows"]
        assert rows[1][:2]==["January 2026","40000"]
        assert client.post("/api/charts/workbook",json={"content":"invalid"}).status_code==422
        headers={"Idempotency-Key":"import-reviewed-test"}
        bad=dict(payload,images=[dict(image,confirmed=False)])
        assert client.post("/api/images/import",json=bad,headers=headers).status_code==422
        saved=client.post("/api/images/import",json=payload,headers=headers)
        assert saved.status_code==201
        eid=saved.json()["id"]
        assert client.post("/api/images/import",json=payload,headers=headers).json()["id"]==eid
        run=client.post(f"/api/experiments/{eid}/evaluations",json={"model":"mock/vision-a"},headers={"Idempotency-Key":"eval-import-test"})
        assert run.status_code==202
        history=client.get(f"/api/experiments/{eid}/evaluations").json()
        assert history[0]["summary"]["correct"]==1
        task=client.get(f"/api/experiments/{eid}").json()["tasks"][0]
        assert client.get(task["questionImage"]).content==client.get(task["explanationImage"]).content
    with TestClient(create_app(tmp_path)) as client:
        assert client.get(f"/api/experiments/{eid}/evaluations").json()[0]["results"][0]["rawResponse"].strip()=="black"
        assert client.get(task["questionImage"]).status_code==200
