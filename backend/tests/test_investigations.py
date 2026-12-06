from base64 import b64decode
from io import BytesIO
import json
import time
from types import SimpleNamespace

from fastapi.testclient import TestClient
from PIL import Image
import pytest

from backend.main import create_app
from backend.storage import Store
from backend.tests.mock_app import MockVisionProvider
from backend.tests.test_controlled_benchmark import CONFIG
from backend.investigations import neutral, plan, start, execute, resume, runs, route_grade

class BlindFixture(MockVisionProvider):
    def predict(self, client, model, prompt, png):
        with Image.open(BytesIO(png)) as image:
            hidden=image.getextrema()[0][0]==image.getextrema()[0][1]
        return self.response(model, "I cannot tell from this image" if hidden else "Yes")


def setup(tmp_path):
    provider=BlindFixture()
    client=TestClient(create_app(tmp_path,evaluation_provider=provider))
    eid=client.post("/api/experiments/generate",json=CONFIG,headers={"Idempotency-Key":"investigation-fixture"}).json()["id"]
    return client, Store(tmp_path),eid,provider


def test_neutral_dimensions_metadata_and_balanced_plan(tmp_path):
    client,store,eid,provider=setup(tmp_path)
    p=plan(store,eid,"blind","mock/vision-a",provider)
    assert p["requests"]==16 and p["reused"]==0
    route = plan(store,eid,"route","mock/vision-a",provider,scope="failed-links")
    assert route["requests"]==8
    assert {i["task"]["comparison"]["variant"] for i in route["items"]}=={"essential-failure","backup-failure"}
    original=(store.images/(p["items"][0]["taskId"]+".png")).read_bytes()
    image=Image.open(BytesIO(neutral(original)))
    assert image.size==Image.open(BytesIO(original)).size
    assert not image.info
    assert all(a==b for a,b in image.getextrema())
    run,created=start(store,eid,SimpleNamespace(kind="blind",model="mock/vision-a"),"blind-fixture-key",provider)
    assert created
    assert start(store,eid,SimpleNamespace(kind="blind",model="mock/vision-a"),"blind-fixture-key",provider)[1] is False
    execute(store,provider,run)
    saved=runs(store,eid)[0]
    assert sum(i["result"]["status"]=="abstained" for i in saved["items"])==8
    assert sum(i["result"]["status"]=="correct" for i in saved["items"])==4
    assert plan(store,eid,"blind","mock/vision-a",provider)["requests"]==8
    assert plan(store,eid,"blind","mock/vision-b",provider)["requests"]==16
    with store.connect() as db:
        data=json.loads(db.execute("SELECT record FROM investigations").fetchone()[0])
        next(i for i in data["items"] if i["condition"]=="visible")["signature"]="mismatch"
        db.execute("UPDATE investigations SET record=?",(json.dumps(data),))
    assert plan(store,eid,"blind","mock/vision-a",provider)["requests"]==9


def test_resume_preserves_inflight_and_completed(tmp_path):
    _,store,eid,provider=setup(tmp_path)
    run,_=start(store,eid,SimpleNamespace(kind="blind",model="mock/vision-a"),"resume-fixture",provider)
    run["items"][0]["result"]={"status":"correct","rawResponse":"Yes"}
    run["items"][1]["inFlight"]=True
    with store.connect() as db:
        db.execute("UPDATE investigations SET record=?,lease=?",(json.dumps(run),time.time()-1))
    resumed=resume(store,eid,run["id"])
    assert resumed["items"][0]["result"]["rawResponse"]=="Yes"
    assert resumed["items"][1]["result"]["status"]=="error"
    execute(store,provider,resumed)
    assert len([i for i in runs(store,eid)[0]["items"] if i.get("result")])==16


def graph_task(directed=False,disconnected=False):
    nodes=[dict(id=n,label=n,x=i*100,y=200) for i,n in enumerate("ABCD")]
    edges=[dict(id=str(i),**{"from":a,"to":b},status=status) for i,(a,b,status) in enumerate([
        ("A","B","active"),("B","D","failed" if disconnected else "active"),
        ("A","C","active"),("C","D","failed" if disconnected else "active"),
        ("B","C","failed")])]
    return {"diagram":dict(nodes=nodes,edges=edges,source="A",target="D",directed=directed,questionType="reachability")}


def test_route_acceptance_cases():
    task=graph_task()
    assert route_grade(task,"Yes. A -> C -> D")["routeStatus"]=="valid"
    reply = "Yes, there is a connection.\n\nOne working route is:\nA -> C -> D"
    assert route_grade(task,reply)["routeStatus"]=="valid"
    assert route_grade(task,"Yes. A -> B -> C -> D")["invalidHop"]==["B","C"]
    assert route_grade(graph_task(True),"Yes. A -> C -> A -> B -> D")["invalidHop"]==["C","A"]
    assert route_grade(task,"Yes")["routeStatus"]=="missing"
    assert route_grade(graph_task(disconnected=True),"No")["status"]=="correct"
    assert route_grade(task,"Yes A -> Mystery -> D")["routeStatus"]=="malformed"
    assert route_grade(task,"I cannot tell")["status"]=="abstained"
    assert route_grade(task,"Yes A -> C -> A -> B -> D")["routeStatus"]=="valid"


from backend.challenge import challenge_html


def test_challenge_self_contained_and_no_leaking_titles(tmp_path):
    client,store,eid,provider=setup(tmp_path)
    html=client.get(f"/api/experiments/{eid}/challenge").text
    assert "data:image/png;base64," in html
    assert "Network A" in html
    assert "fetch(" not in html
    assert "essential-failure" not in html


def _challenge_data(html):
    import json
    start = html.index('type="application/json">') + len('type="application/json">')
    return json.loads(html[start:html.index("</script>", start)])


def test_challenge_offers_rounds_from_other_image_families(tmp_path):
    client,store,eid,provider=setup(tmp_path)
    for family, kind in (("geometry-grids", "grid-area"), ("lab-reports", "lab-range")):
        config = {"name": "Challenge " + family, "family": family, "questionType": kind,
                  "difficulty": "medium", "taskCount": 4, "seed": "challenge"}
        assert client.post("/api/experiments/generate", json=config,
                           headers={"Idempotency-Key": "challenge-" + family}).status_code == 200
    data = _challenge_data(client.get(f"/api/experiments/{eid}/challenge").text)
    assert data["pairs"]
    families = {r["family"] for r in data["families"]}
    assert {"geometry-grids", "lab-reports"} <= families
    lab = next(r for r in data["families"] if r["family"] == "lab-reports")
    assert lab["options"] == ["Below", "Within", "Above"] and lab["answer"] in lab["options"]
    assert lab["image"] == f"/api/tasks/{lab['image'].split('/')[3]}/image"
    grid = next(r for r in data["families"] if r["family"] == "geometry-grids")
    assert grid["options"] == [] and grid["answer"]
    offline = _challenge_data(challenge_html(store, dict(experiment=store.experiment(eid), tasks=store.tasks(eid), evaluations=[])))
    assert all(r["image"].startswith("data:image/png;base64,") for r in offline["families"])


def test_challenge_names_models_for_readers_and_dates_each_saved_run(tmp_path):
    client,store,eid,provider=setup(tmp_path)
    tasks=store.tasks(eid)
    report=dict(experiment=store.experiment(eid),tasks=tasks,evaluations=[dict(
        model="nvidia/nemotron-3.5-super-vl:free",provider="OpenRouter",createdAt="2026-12-04T10:00:00+00:00",
        results=[dict(taskId=t["id"],status="correct",rawResponse=t["referenceAnswer"]) for t in tasks])])
    html=challenge_html(store,report)
    assert '"model": "Nemotron 3.5 Super VL (120B)"' in html
    assert '"savedOn": "2026-12-04"' in html
    assert "Both diagrams were not answered correctly" not in html
