"""Frozen visual investigations with per-attempt persistence and explicit resume."""
from base64 import b64encode
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
import json
import random
import re
import time
from uuid import uuid4

import httpx
from PIL import Image, ImageDraw
from .comparison import CONTROLLED_MODE, input_fingerprint
from .evaluation import LocalVision, OpenRouter, ProviderError, read_question_png
from .families.networks import independent_bfs, render_network_question

SCORER = "visual-investigations-v1"
ROUTE_SCORER = "visual-route-v2"


def initialize(db):
    db.execute("""CREATE TABLE IF NOT EXISTS investigations(
      id TEXT PRIMARY KEY, experiment_id TEXT REFERENCES experiments(id) ON DELETE CASCADE,
      request_key TEXT UNIQUE, status TEXT, lease REAL, record TEXT)""")
    db.execute("""CREATE UNIQUE INDEX IF NOT EXISTS one_investigation
      ON investigations((1)) WHERE status='running'""")


def runs(store, eid):
    with store.connect() as db:
        initialize(db)
        records = []
        for row in db.execute("SELECT * FROM investigations WHERE experiment_id=? ORDER BY rowid DESC",(eid,)):
            item = json.loads(row["record"])
            item["status"] = "interrupted" if row["status"]=="running" and row["lease"]<time.time() else row["status"]
            records.append(item)
        return records


def eligible(store, eid, kind, scope=None):
    record = store.experiment(eid)
    if not record:
        raise ValueError("Experiment not found.")
    tasks = store.tasks(eid)
    if kind == "blind":
        if record.get("mode") != CONTROLLED_MODE:
            raise ValueError("Image-hidden comparison needs a frozen Controlled Network Benchmark with variant roles.")
        if input_fingerprint(record,tasks) != record.get("inputFingerprint"):
            raise ValueError("Frozen task inputs have changed.")
        tasks = [t for t in tasks if t.get("comparison",{}).get("variant") in ("essential-failure","backup-failure")]
        groups={}
        for task in tasks:
            meta=task["comparison"]
            groups.setdefault(meta["setIndex"],[]).append(meta["variant"])
        if len(groups)!=4 or any(sorted(group)!=["backup-failure","essential-failure"] for group in groups.values()):
            raise ValueError("Each frozen set must contain one essential failure and one backup failure.")
        if len(tasks)!=8 or sorted(t["referenceAnswer"] for t in tasks)!=["No"]*4+["Yes"]*4:
            raise ValueError("This feature needs four frozen sets with eight balanced failure diagrams.")
    else:
        tasks = [t for t in tasks if t["family"]=="network-diagrams" and t["questionType"] in ("reachability","failover-route")]
        if not tasks:
            raise ValueError("Route checks support saved reachability tasks with visible source and destination labels.")
    if scope == "failed-links":
        tasks = [task for task in tasks if task.get("comparison", {}).get("variant")
                 in ("essential-failure", "backup-failure")]
        if not tasks:
            raise ValueError("This scope requires a Controlled Network Benchmark with saved failure variants.")
    for task in tasks:
        if task["referenceAnswer"] != ("Yes" if independent_bfs(task["diagram"])["reachable"] else "No"):
            raise ValueError("The reference answer disagrees with the saved graph.")
        read_question_png(store,task)
    return tasks


def neutral(png):
    with Image.open(BytesIO(png)) as original:
        image = Image.new("RGB", original.size, "#b8b8b8")
    out = BytesIO()
    image.save(out,format="PNG")
    return out.getvalue()


def verdict(text):
    if re.search(r"can't tell|cannot tell|can not tell|unable to (?:tell|determine)|cannot determine|insufficient|don't know",text,re.I):
        return None,"abstained"
    match = re.match(r"\s*(?:\*\*)?(yes|no)\b",text,re.I)
    return (match[1].title(),"scorable") if match else (None,"unscorable")


def route_grade(task, raw, *, scoring_version=ROUTE_SCORER):
    answer,state = verdict(raw)
    graph = task["diagram"]
    truth = "Yes" if independent_bfs(graph)["reachable"] else "No"
    result = dict(verdict=answer, status=state, routeStatus="not-applicable", route=[], explanation="")
    if state!="scorable":
        return result
    result["status"] = "correct" if answer==truth else "incorrect"
    if answer=="No":
        result["explanation"]="Correct No · route not applicable." if truth=="No" else "Incorrect verdict. An active route exists."
        return result
    # Delimiters and labels are parsed separately from the Yes/No verdict.
    tail = re.sub(r"^\s*(?:\*\*)?yes\b(?:\*\*)?[\s.,:;-]*","",raw,flags=re.I)
    tail = re.sub(r"^(?:route|path)\s*:\s*","",tail,flags=re.I).strip()
    if not tail:
        result.update(routeStatus="missing",explanation="Correct Yes · route missing." if truth=="Yes" else "Incorrect verdict · route missing.")
        return result
    if scoring_version == ROUTE_SCORER:
        # Typical replies begin with a sentence and put the path on its own line.
        arrow = r"(?:→|->|⇒|=>)"
        path_lines = [line.strip() for line in tail.splitlines() if re.search(arrow,line)]
        if len(path_lines) == 1:
            tail = re.sub(r"^.*?:\s*(?=[^:]*"+arrow+r")","",path_lines[0])
    tokens = [s.strip(" .\n\t*[]") for s in re.split(r"\s*(?:→|->|⇒|=>|,|;|\bto\b)\s*",tail,flags=re.I)]
    labels = {}
    for node in graph["nodes"]:
        labels.setdefault(" ".join(node["label"].casefold().split()),[]).append(node["id"])
    ids = []
    for token in tokens:
        matches=labels.get(" ".join(token.casefold().split()),[])
        if len(matches)!=1:
            result.update(routeStatus="malformed",explanation=f"Unknown or ambiguous node label: {token or '(empty)'}.")
            return result
        ids.append(matches[0])
    result["route"]=ids
    if len(ids)<2 or ids[0]!=graph["source"] or ids[-1]!=graph["target"]:
        result.update(routeStatus="invalid",explanation="The route must start at the source and end at the destination.")
        return result
    by_id={n["id"]:n["label"] for n in graph["nodes"]}
    for a,b in zip(ids,ids[1:]):
        edges=[e for e in graph["edges"] if (e["from"],e["to"])==(a,b) or not graph.get("directed",False) and (e["from"],e["to"])==(b,a)]
        reason = "That link does not exist in this direction." if not edges else "That link is marked failed." if not any(e["status"]=="active" for e in edges) else None
        if reason:
            result.update(routeStatus="invalid",invalidHop=[a,b],explanation=f"The reply uses {by_id[a]} → {by_id[b]}. {reason}")
            return result
    result.update(routeStatus="valid",explanation="Correct Yes. Valid route. Every hop exists, is active and permits travel in the claimed direction.")
    return result


def plan(store,eid,kind,model,provider,scope=None):
    tasks=eligible(store,eid,kind,scope)
    settings=provider.request_settings() if isinstance(provider,OpenRouter) else {"temperature":0,"maxOutputTokens":128}
    provider_name=provider.options()["provider"]
    scoring_version = ROUTE_SCORER if kind == "route" else SCORER
    previous=runs(store,eid)
    items=[]
    for task in tasks:
        graph=task["diagram"]
        labels={n["id"]:n["label"] for n in graph["nodes"]}
        prompt = task["question"]+"\n\nReply with Yes or No only."
        if kind=="route":
            prompt=f"Can {labels[graph['source']]} reach {labels[graph['target']]} using active links? Answer Yes or No. If Yes, list one working route from {labels[graph['source']]} to {labels[graph['target']]} in order. Use the node labels shown in the diagram. Separate nodes with ->."
        for condition in (("visible","hidden") if kind=="blind" else ("route",)):
            png=read_question_png(store,task)
            if condition=="hidden":
                png=neutral(png)
            item=dict(taskId=task["id"],condition=condition,imageSha256=sha256(png).hexdigest(),prompt=prompt,
                      task=deepcopy(task),scoringVersion=scoring_version)
            item["signature"]=sha256(json.dumps([model,provider_name,settings,prompt,item["imageSha256"],scoring_version],sort_keys=True).encode()).hexdigest()
            # Older records omit the exact prompt and cannot establish a provenance match.
            item["reused"]=next((dict(row["result"],reusedFrom=r["id"]) for r in previous for row in r["items"]
                if condition=="visible" and row["signature"]==item["signature"] and row.get("result",{}).get("status") in ("correct","incorrect","abstained","unscorable")),None)
            items.append(item)
    random.Random(eid+model+kind).shuffle(items)
    return dict(kind=kind,scope=scope,model=model,provider=provider_name,settings=settings,items=items,
                requests=sum(i["reused"] is None for i in items),reused=sum(i["reused"] is not None for i in items),
                scoringVersion=scoring_version)


def start(store,eid,body,key,provider):
    scope = getattr(body, "scope", None)
    prepared=plan(store,eid,body.kind,body.model,provider,scope)
    with store.connect() as db:
        initialize(db)
        db.execute("BEGIN IMMEDIATE")
        old=db.execute("SELECT record FROM investigations WHERE request_key=?",(key,)).fetchone()
        if old:
            saved=json.loads(old[0])
            if saved["model"]!=body.model or saved["kind"]!=body.kind or saved["experimentId"]!=eid or saved.get("scope")!=scope:
                raise ValueError("This submission key belongs to another investigation.")
            return saved,False
        db.execute("UPDATE investigations SET status='interrupted' WHERE status='running' AND lease<?",(time.time(),))
        if db.execute("SELECT 1 FROM evaluation_runs WHERE status IN ('queued','running') AND lease_until>?",(time.time(),)).fetchone():
            raise ValueError("Wait for the active evaluation before starting an investigation.")
        run=dict(prepared,id=uuid4().hex,experimentId=eid,status="running")
        for item in run["items"]:
            if item["reused"] is not None:
                item["result"]=item["reused"]
        db.execute("INSERT INTO investigations VALUES(?,?,?,'running',?,?)",(run["id"],eid,key,time.time()+300,json.dumps(run)))
    return run,True


def save(store,run,status):
    run["status"]=status
    with store.connect() as db:
        db.execute("UPDATE investigations SET record=?,status=?,lease=? WHERE id=?",(json.dumps(run),status,time.time()+300,run["id"]))


def execute(store,provider,run):
    if isinstance(provider,OpenRouter):
        provider.max_output_tokens=run["settings"]["maxOutputTokens"]
    with httpx.Client(timeout=130,trust_env=not isinstance(provider,LocalVision)) as client:
        for item in run["items"]:
            if item.get("result"):
                continue
            item["inFlight"]=True
            save(store,run,"running")
            start_time=time.monotonic()
            stop=False
            try:
                png=read_question_png(store,item["task"])
                if item["condition"]=="hidden":
                    png=neutral(png)
                if sha256(png).hexdigest()!=item["imageSha256"]:
                    raise OSError("Frozen image has changed.")
                response=provider.predict(client,run["model"],item["prompt"],png)
                raw=response.get("rawResponse") or response.get("prediction","")
                if run["kind"]=="route":
                    result=route_grade(item["task"],raw,scoring_version=item["scoringVersion"])
                else:
                    answer,state=verdict(raw)
                    result=dict(verdict=answer,status=("correct" if answer==item["task"]["referenceAnswer"] else "incorrect") if state=="scorable" else state)
                if response.get("providerStatus")=="incomplete" and (
                    item["scoringVersion"]!=ROUTE_SCORER or result.get("verdict") is None
                ):
                    result.update(status="unscorable")
                item["result"]=dict(response,**result)
            except (ProviderError,OSError) as error:
                item["result"]=dict(status="error",error=str(error))
                stop=True
            item["result"]["latencyMs"]=round((time.monotonic()-start_time)*1000)
            item.pop("inFlight",None)
            save(store,run,"running")
            if stop:
                break
    save(store,run,"completed" if all(i.get("result") for i in run["items"]) else "partial")


def resume(store,eid,rid):
    with store.connect() as db:
        initialize(db)
        db.execute("BEGIN IMMEDIATE")
        row=db.execute("SELECT * FROM investigations WHERE id=? AND experiment_id=?",(rid,eid)).fetchone()
        if not row or row["status"]=="completed" or row["status"]=="running" and row["lease"]>time.time():
            raise ValueError("This run is complete or already active.")
        run=json.loads(row["record"])
        for item in run["items"]:
            if item.pop("inFlight",False) and not item.get("result"):
                item["result"]=dict(status="error",error="Interrupted during a request. Outcome unknown. Request retained as attempted and will not be repeated.")
        run["status"]="running"
        db.execute("UPDATE investigations SET status='running',lease=?,record=? WHERE id=?",(time.time()+300,json.dumps(run),rid))
    return run


def route_image(store,item):
    graph=item["task"]["diagram"]
    image=Image.open(BytesIO(read_question_png(store,item["task"]))).convert("RGB")
    draw=ImageDraw.Draw(image)
    nodes={n["id"]:n for n in graph["nodes"]}
    result=item["result"]
    for a,b in zip(result.get("route",[]),result.get("route",[])[1:]):
        u,v=nodes[a],nodes[b]
        bad=result.get("invalidHop")==[a,b]
        # Dashed magenta means a model-proposed hop absent or illegal in the graph.
        color="#cc167b" if bad else "#16834f"
        absent = bad and not any({e["from"],e["to"]}=={a,b} for e in graph["edges"])
        if absent:
            for step in range(0,20,2):
                t1,t2=step/20,(step+1)/20
                draw.line((u["x"]+(v["x"]-u["x"])*t1,u["y"]+(v["y"]-u["y"])*t1,
                           u["x"]+(v["x"]-u["x"])*t2,u["y"]+(v["y"]-u["y"])*t2),fill=color,width=6)
        else:
            draw.line((u["x"],u["y"],v["x"],v["y"]),fill=color,width=6)
        if bad:
            x,y=(u["x"]+v["x"])/2,(u["y"]+v["y"])/2
            if not any({e["from"],e["to"]}=={a,b} for e in graph["edges"]):
                draw.text((x+16,y),"Proposed hop (no edge)",fill="#cc167b")
            draw.line((x-12,y-12,x+12,y+12),fill="#c12020",width=5)
            draw.line((x-12,y+12,x+12,y-12),fill="#c12020",width=5)
            break
    out=BytesIO();image.save(out,format="PNG")
    return out.getvalue()
