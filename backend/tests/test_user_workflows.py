from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile
import json

import pytest
from fastapi.testclient import TestClient

from backend.evaluation import score_answer
from backend.main import create_app
from backend.tests.mock_app import MockVisionProvider, MockSceneProvider

HEADERS = {"Idempotency-Key": "user-test-2026"}
SALES = {"title": "Monthly sales", "unit": "INR", "questionType": "largest-increase", "rows": [
    {"period": "March 2026", "amount": "50,000"}, {"period": "January 2026", "amount": "₹40,000"},
    {"period": "February 2026", "amount": "55,000"}]}
OVAL = {"left": .3, "top": .14, "right": .79, "bottom": .91}


def test_user_chart_preview_save_grade_and_reopen(tmp_path):
    with TestClient(create_app(tmp_path, MockVisionProvider())) as client:
        for kind, expected in [("highest-sales","February 2026"),("lowest-sales","January 2026"),("largest-increase","February 2026")]:
            preview = client.post("/api/charts/preview", json={**SALES, "questionType":kind}).json()
            assert preview["referenceAnswer"] == preview["answerVerification"]["independentAnswer"] == expected
        assert "15,000" in preview["explanation"]
        assert client.get("/api/tasks").json() == []
        saved = client.post("/api/charts/save", json=SALES, headers=HEADERS).json()
        assert client.post("/api/charts/save", json=SALES, headers=HEADERS).json()["id"] == saved["id"]
        path = "/api/experiments/" + saved["id"]
        task, = client.get(path).json()["tasks"]
        assert task["source"] == "User-provided data" and task["layoutValidation"]["passed"]
        assert [r["period"] for r in task["diagram"]["rows"]] == ["January 2026","February 2026","March 2026"]
        png = client.get(task["questionImage"]).content
        assert sha256(png).hexdigest() == task["imageSha256"] == preview["imageSha256"]
        assert client.get(task["explanationImage"]).content != png
        for model in ("mock/vision-a","mock/vision-b"):
            assert client.post(path+"/evaluations", json={"model":model}, headers={"Idempotency-Key":model}).status_code == 202
        runs = client.get(path+"/evaluations").json()
        assert [r["results"][0]["status"] for r in runs] == ["incorrect","correct"]
        assert runs[1]["results"][0]["imageSha256"] == task["imageSha256"]
        assert client.get(task["questionImage"],params={"expected_hash":task["imageSha256"]}).content == png
        assert client.get(task["questionImage"],params={"expected_hash":"different"}).status_code == 409
        assert runs[1]["results"][0]["parsedAnswer"] == "february 2026"
        with ZipFile(BytesIO(client.get(path+"/benchmark").content)) as z:
            row = json.loads(z.read("tasks.jsonl"))
            assert z.read(row["image"]) == png and "referenceAnswer" not in row
        assert client.get(path+"/export").json()["tasks"][0]["referenceAnswer"] == "February 2026"
    with TestClient(create_app(tmp_path)) as client:
        assert client.get(path+"/evaluations").json() == runs
        assert client.get("/api/tasks").json()[0]["id"] == task["id"]


@pytest.mark.parametrize("periods,amounts,kind,expected",[
    (["Jan 2026","2026-01"],["1","2"],"highest-sales","duplicate"),
    (["","Feb 2026"],["1","2"],"highest-sales","period"),
    (["Jan 2026","Feb 2026"],["1,2,3","4"],"highest-sales","grouping"),
    (["Jan 2026","Feb 2026"],["1.001","4"],"highest-sales","decimal"),
    (["Jan 2026","Feb 2026"],["1","1.00"],"lowest-sales","tie"),
    (["Jan 2026","Feb 2026"],["3","2"],"largest-increase","No displayed"),
    (["Jan 2026"],["1"],"highest-sales","at least 2"),
])
def test_sales_validation(tmp_path,periods,amounts,kind,expected):
    with TestClient(create_app(tmp_path)) as c:
        res = c.post("/api/charts/preview",json={"rows":[{"period":p,"amount":a} for p,a in zip(periods,amounts)],"questionType":kind})
        assert res.status_code == 422 and expected in res.text


def test_nonconsecutive_periods_and_ambiguous_month(tmp_path):
    rows = [dict(period=p, amount=v) for p,v in [("Dec 2025","1,00,000.20"),("Feb 2026","100000.30"),("Feb 2027","100000.35")]]
    with TestClient(create_app(tmp_path)) as c:
        task = c.post("/api/charts/preview",json={"rows":rows,"questionType":"largest-increase"}).json()
        assert "preceding displayed period" in task["question"] and "0.10" in task["explanation"]
        assert score_answer(task,"Feb")[0] == "unscorable"
        assert score_answer(task,"Feb 2026")[0] == "correct"


def test_cat_proof_and_revision(tmp_path):
    with TestClient(create_app(tmp_path,MockVisionProvider(),MockSceneProvider())) as c:
        e = c.post("/api/scenes/generate",headers=HEADERS,json={"prompt":"A cat in the window"}).json()
        path = "/api/experiments/"+e["id"]
        draft, = c.get(path).json()["tasks"]
        original = c.get(draft["questionImage"]).content
        review = dict(question="What colour is the cat?",referenceAnswer="black",confirmed=True,annotation=OVAL)
        invalid = dict(OVAL,right=0.29)
        assert c.put(path+"/scene-review",json={**review,"annotation":invalid}).status_code == 422
        task, = c.put(path+"/scene-review",json=review).json()["tasks"]
        assert task["explanation"] == "Here is the cat. Its fur is black."
        assert score_answer(task, "The cat's fur is black.")[0] == "correct"
        assert score_answer(task, "The cat is not black.")[0] == "incorrect"
        assert task["annotation"] == OVAL and task["reviewedImageSha256"] == sha256(original).hexdigest()
        assert c.get(task["explanationImage"]).content != original == c.get(task["modelInputImage"]).content
        assert c.post(path+"/evaluations",json={"model":"mock/vision-a"},headers=HEADERS).status_code == 202
        assert c.get(path+"/evaluations").json()[0]["summary"]["correct"] == 1
        revision = c.post(path+"/scene-revision",headers=HEADERS).json()
        assert revision["id"] != e["id"] and revision["verificationStatus"] == "needs-review"
        newpath = "/api/experiments/"+revision["id"]
        assert c.post(newpath+"/evaluations",json={"model":"mock/vision-a"},headers=HEADERS).status_code == 409
        copied, = c.get(newpath).json()["tasks"]
        assert c.get(copied["questionImage"]).content == original and "annotation" not in copied
        assert c.get(path+"/evaluations").json()[0]["results"][0]["expectedAnswer"] == "black"

