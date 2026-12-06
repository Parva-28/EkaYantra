"""The Judge's Challenge: network pairs from the frozen benchmark, plus rounds from every image family.

The website serves it with image links; judge ZIPs embed every image so the page works offline.
"""
from base64 import b64encode
from collections import defaultdict
from hashlib import sha256
import json
from .comparison import CONTROLLED_MODE, input_fingerprint
from .evaluation import read_question_png
from .families import applied_visuals, technical_sheets
from .judge_summary import short

NETWORK = "network-diagrams"
OTHER_LABELS = {"financial-charts": "Financial charts", "object-scenes": "Object scenes",
                "bar-pie-charts": "Bar & pie charts", "table-grids": "Tables & schedules",
                "flowcharts": "Flowcharts & logic", "river-gauges": "River water levels",
                "geometry-grids": "Grids & geometry"}
FIXED_CHOICES = {"lab-range": ["Below", "Within", "Above"], "trend": ["Higher", "Lower"],
                 "phantom-region": ["A", "B"]}


def family_label(family):
    for catalog in (applied_visuals.CATALOG, technical_sheets.CATALOG):
        if family in catalog:
            return catalog[family][0]
    return OTHER_LABELS.get(family, family.replace("-", " ").capitalize())


def answer_options(task):
    """Buttons for answers drawn from a closed set; an empty list means the judge types the answer."""
    answer, spec, kind = str(task["referenceAnswer"]), task.get("diagram") or {}, task["questionType"]
    if answer in ("Yes", "No"):
        options = ["Yes", "No"]
    elif kind in FIXED_CHOICES:
        options = FIXED_CHOICES[kind]
    elif kind == "comparison":
        options = [series["name"] for series in spec.get("series", [])]
    elif spec.get("source") == "User-provided data":
        options = [row["period"] for row in spec.get("rows", [])]
    elif kind in ("bar-comparison", "pie-share"):
        options = list(spec.get("categories", []))
    elif kind == "circuit-trace":
        options = sorted({path["ref"] for path in spec.get("paths", [])})
    elif kind == "inventory-shortage":
        options = [row["sku"] for row in spec.get("rows", [])]
    elif kind == "row-aggregate":
        options = list(spec.get("rowHeaders", []))
    elif kind in ("relative-position", "occlusion"):
        options = sorted({f"{o['color']} {o['shape'].capitalize()}" for o in spec.get("objects", [])})
    elif kind == "grid-symmetry":
        options = sorted({cell for row in spec.get("matrix", []) for cell in row if cell != "?"})
    elif kind == "decision-trace":
        options = [node["label"] for node in spec.get("nodes", []) if node.get("kind") == "outcome"]
    elif kind == "first-overload":
        options = [str(8 + hour) for hour in range(len(spec.get("values", [])))]
    elif answer in spec.get("labels", []):
        options = sorted(spec["labels"])
    elif "constructionTarget" in spec and answer in "ABC" and len(answer) == 1:
        options = ["A", "B", "C"]
    else:
        options = []
    return options if answer in options else []


def _run_meta(run):
    """Who answered, or None for test runs that should never be shown to judges."""
    if "mock" in run["provider"].lower() or run["model"].startswith(("mock/", "test/")):
        return None
    return dict(model=short(run["model"].removesuffix(":free")), savedOn=run.get("createdAt", "")[:10],
                origin="Real · local" if run["model"].startswith("local/") else "Real · hosted")


def _saved_replies(store, task, cache):
    experiment_id = task.get("experimentId")
    if experiment_id not in cache:
        cache[experiment_id] = store.evaluations(experiment_id) if experiment_id else []
    replies = []
    for run in cache[experiment_id]:
        meta = _run_meta(run)
        row = next((r for r in run.get("results", []) if r["taskId"] == task["id"]), None)
        if meta and row:
            replies.append(dict(meta, raw=row.get("rawResponse") or row.get("error") or "No reply saved.",
                                status=row["status"]))
    return replies


def _pick(tasks, count):
    """A stable spread: one task per question type first, preferring tasks that models answered."""
    ordered = sorted(tasks, key=lambda t: (not t["_replies"], sha256(t["id"].encode()).hexdigest()))
    chosen, kinds = [], set()
    for task in ordered:
        if task["questionType"] not in kinds:
            chosen.append(task)
            kinds.add(task["questionType"])
    chosen += [task for task in ordered if task not in chosen]
    return chosen[:count]


def family_rounds(store, inline, per_family):
    """Verified single-image rounds from every family other than networks."""
    images = store.images
    by_family, cache = defaultdict(list), {}
    for task in store.tasks():
        if (task["family"] == NETWORK or task.get("verificationStatus") != "verified"
                or task["questionType"] == "described-scene" or not (images / f"{task['id']}.png").exists()):
            continue
        by_family[task["family"]].append(dict(task, _replies=_saved_replies(store, task, cache)))

    def link(task, suffix, route):
        path = images / f"{task['id']}{suffix}"
        if not path.exists():
            return None
        if inline:
            return "data:image/png;base64," + b64encode(path.read_bytes()).decode()
        return f"/api/tasks/{task['id']}/{route}"

    rounds = []
    for family in sorted(by_family, key=family_label):
        for task in _pick(by_family[family], per_family):
            rounds.append(dict(family=family, label=family_label(family), question=task["question"],
                               answer=str(task["referenceAnswer"]), options=answer_options(task),
                               explanation=task.get("explanation", ""), models=task["_replies"],
                               image=link(task, ".png", "image"), proof=link(task, ".explanation.png", "explanation")))
    return rounds


def challenge_html(store, report, inline=True, per_family=2):
    tasks = report["tasks"]
    experiment=report["experiment"]
    if experiment.get("mode")!=CONTROLLED_MODE or input_fingerprint(experiment,tasks)!=experiment.get("inputFingerprint"):
        return "<html lang=en><p>This challenge needs a frozen Controlled Network Benchmark with stored failure roles.</p></html>"
    groups={}
    for task in tasks:
        meta=task.get("comparison",{})
        if meta.get("variant") in ("essential-failure","backup-failure"):
            groups.setdefault(meta["setIndex"],[]).append(task)
    pairs=[]
    for index,group in sorted(groups.items()):
        if len(group)!=2 or {t["referenceAnswer"] for t in group}!={"Yes","No"}:
            continue
        group.sort(key=lambda t:t["comparison"]["variant"])
        if index%2:
            group.reverse()
        choices=[]
        for task in group:
            graph=task["diagram"]
            labels={n["id"]:n["label"] for n in graph["nodes"]}
            path=task.get("answerVerification",{}).get("networkx",{}).get("path",[])
            explanation=task["explanation"]
            if path:
                explanation+=" Working route: "+" → ".join(labels[n] for n in path)+"."
            choices.append(dict(id=task["id"],answer=task["referenceAnswer"],explanation=explanation,
                image="data:image/png;base64,"+b64encode(read_question_png(store,task)).decode(),
                proof="data:image/png;base64,"+b64encode((store.images/(task["id"]+".explanation.png")).read_bytes()).decode()))
        models=[]
        for run in report.get("evaluations",[]):
            meta=_run_meta(run)
            if not meta:
                continue
            rows=[next((r for r in run["results"] if r["taskId"]==choice["id"]),None) for choice in choices]
            if not any(rows):
                continue
            models.append(dict(meta,
                replies=[dict(raw=r.get("rawResponse") or r.get("error") or "No reply saved.",status=r["status"]) if r else dict(raw="No reply saved.",status="missing") for r in rows],
                passed=all(r and r["status"]=="correct" for r in rows)))
        pairs.append(dict(choices=choices,models=models,destination=labels[graph["target"]]))
    data=dict(pairs=pairs,families=family_rounds(store,inline,per_family))
    payload=json.dumps(data,ensure_ascii=False).replace("<","\\u003c")
    return TEMPLATE.replace("__DATA__",payload)


TEMPLATE="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Judge’s Challenge · EkaYantra</title>
<style>
*{box-sizing:border-box}body{margin:0;padding:clamp(16px,3vw,36px);background:#eef4fc;color:#0f1b33;font:16px/1.5 system-ui}
h1{font-size:30px;letter-spacing:-.04em;margin:0}h2{font-size:21px}button{cursor:pointer;border:1px solid #cfdff5;border-radius:999px;padding:10px 18px;font:inherit;background:#fff;color:#0f1b33}
button:focus-visible{outline:3px solid #1d4ed8;outline-offset:3px}button[aria-pressed=true]{outline:3px solid #1d4ed8;background:#dcebff}
.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:20px}article{background:#fff;border:1px solid #dbe6f5;border-radius:18px;padding:18px;min-width:0}img{width:100%;height:auto}pre{white-space:pre-wrap;overflow-wrap:anywhere}
.actions{display:flex;gap:12px;flex-wrap:wrap;margin:12px 0}.primary{background:#1e3a8a;color:white;border-color:transparent}dialog{width:min(1100px,96vw);border:1px solid #cfdff5;border-radius:18px}dialog::backdrop{background:#081228c0}
#outcome{font-weight:600}.reply{border-top:1px solid #dbe6f5;padding:12px 0}small{display:block;color:#55627a}@media(max-width:650px){.grid{grid-template-columns:1fr}}
.modes{display:flex;flex-wrap:wrap;gap:8px;margin:16px 0 6px}.modes button{padding:6px 14px;font-size:14px}.modes .shuffle{color:#1d4ed8;font-weight:600}
.single{max-width:820px}.answers{display:flex;flex-wrap:wrap;gap:8px;margin-top:14px;align-items:center}.kind{color:#55627a;font-size:14px;margin:0 0 6px}
input{font:inherit;padding:10px 14px;border:1px solid #cfdff5;border-radius:12px;min-width:220px;background:#fff;color:#0f1b33}
[data-theme=dark] input{background:#131d31;color:#edf2fb;border-color:#2a3a59}[data-theme=dark] .kind{color:#aebbd4}[data-theme=dark] .modes .shuffle{color:#93c0ff}
/* Follows the website's theme; the diagrams keep their own white background. */
[data-theme=dark]{color-scheme:dark}[data-theme=dark] body{background:#0b1220;color:#edf2fb}[data-theme=dark] :is(article,button,dialog){background:#131d31;color:#edf2fb;border-color:#2a3a59}
[data-theme=dark] button[aria-pressed=true]{background:#1e3054;outline-color:#93c0ff}[data-theme=dark] .primary{background:#2556c9;color:white}[data-theme=dark] .reply{border-color:#2a3a59}[data-theme=dark] small{color:#aebbd4}
</style>
<script>
function theme(){try{document.documentElement.dataset.theme=localStorage.getItem('ekayantra-theme')==='dark'?'dark':'light'}catch{}}
theme();addEventListener('storage',theme);
</script><h1>Judge’s Challenge</h1><p>Pick an image family, answer from the image alone, then reveal the verified proof and what the models said.</p>
<div id="modes" class="modes" role="group" aria-label="Image family"></div>
<p id="question"></p><p id="howto"></p>
<div id="choices" class="grid"></div><p id="outcome" aria-live="polite"></p><div class="actions"><button class="primary" id="reveal" disabled>Reveal proof</button><button id="next">Try another pair</button></div>
<section id="proof" hidden></section><dialog id="zoom" aria-label="Enlarged image"><form method="dialog"><button>Close</button></form><img id="large" alt="Enlarged image"></dialog>
<script id="pairs" type="application/json">__DATA__</script>
<script>
const data=JSON.parse(document.getElementById('pairs').textContent),pairs=data.pairs,rounds=data.families||[];
const groups={};rounds.forEach(r=>(groups[r.family]=groups[r.family]||{label:r.label,items:[]}).items.push(r));
const modes=[...(pairs.length?[['network','Network pairs']]:[]),...Object.entries(groups).map(([id,g])=>[id,g.label])];
let mode=modes.length?modes[0][0]:'network',round=0,choice=null,typed='';const place={};
const el=id=>document.getElementById(id);
function text(tag,value){const node=document.createElement(tag);node.textContent=value;return node}
function enlarge(src){el('large').src=src;const zoom=el('zoom'),frame=window.frameElement;
// Inside the website the frame is as tall as its content, so keep the dialog in the part of it that is on screen.
if(frame){const top=Math.max(0,-frame.getBoundingClientRect().top)+16;zoom.style.margin='0 auto';zoom.style.top=top+'px';zoom.style.maxHeight=(window.parent.innerHeight-32)+'px'}
zoom.showModal()}
function image(src,label){const box=document.createElement('div'),img=document.createElement('img'),button=text('button','Enlarge');img.src=src;img.alt=label;button.onclick=()=>enlarge(src);box.append(img,button);return box}
function reset(){choice=null;typed='';el('choices').replaceChildren();el('proof').hidden=true;el('proof').replaceChildren();el('outcome').textContent='';el('reveal').disabled=true}
function drawModes(){el('modes').replaceChildren();modes.forEach(([id,label])=>{const b=text('button',label);b.type='button';b.setAttribute('aria-pressed',String(id===mode));b.onclick=()=>{mode=id;draw()};el('modes').append(b)});
if(modes.length>1){const b=text('button','⤮ Random family');b.type='button';b.className='shuffle';b.onclick=()=>{const others=modes.filter(([id])=>id!==mode);mode=others[Math.floor(Math.random()*others.length)][0];if(mode!=='network'){const n=groups[mode].items.length;place[mode]=Math.floor(Math.random()*n)}draw()};el('modes').append(b)}}
function draw(){drawModes();reset();if(mode==='network')drawPair();else drawSingle()}
// A family round: one clean image, answered from a closed set of buttons or typed when the answer is a number.
function drawSingle(){const group=groups[mode],r=group.items[place[mode]||0];el('next').textContent='Try another image';el('choices').className='single';
el('question').textContent=r.question;el('howto').textContent=r.options.length?'Pick an answer, then reveal the proof.':'Type your answer, then reveal the proof.';
const card=document.createElement('article'),answers=document.createElement('div');answers.className='answers';
card.append(text('p',group.label+' · image '+((place[mode]||0)+1)+' of '+group.items.length),image(r.image,group.label+' clean image'),answers);card.firstChild.className='kind';
if(r.options.length){r.options.forEach(option=>{const b=text('button',option);b.type='button';b.setAttribute('aria-pressed','false');b.onclick=()=>{choice=option;answers.querySelectorAll('[aria-pressed]').forEach(x=>x.setAttribute('aria-pressed','false'));b.setAttribute('aria-pressed','true');el('reveal').disabled=false};answers.append(b)})}
else{const input=document.createElement('input');input.setAttribute('aria-label','Your answer');input.placeholder='Your answer';input.oninput=()=>{typed=input.value;choice=input.value.trim()||null;el('reveal').disabled=!choice};answers.append(input)}
el('choices').append(card)}
function same(a,b){const norm=v=>String(v).trim().toLowerCase().replace(/[.\\s]+$/,'');const num=v=>norm(v).replace(/,/g,'');
const x=num(a),y=num(b);if(/^-?\\d+(\\.\\d+)?$/.test(x)&&/^-?\\d+(\\.\\d+)?$/.test(y))return Number(x)===Number(y);return norm(a)===norm(b)}
function revealSingle(){const r=groups[mode].items[place[mode]||0],right=same(choice,r.answer);
el('outcome').textContent='You answered '+choice+'. Verified answer: '+r.answer+'. '+(right?'Correct.':'Not correct.');el('proof').hidden=false;el('proof').replaceChildren();
const card=document.createElement('article');card.className='single';card.append(text('h2','Verified answer · '+r.answer));if(r.proof)card.append(image(r.proof,'Proof image'));card.append(text('p',r.explanation));
el('proof').append(card,text('h2','Saved model replies'),text('p','Each model saw the same clean image and question. A model listed more than once has more than one saved run.'));
if(!r.models.length)el('proof').append(text('p','No saved model replies for this image.'));
r.models.forEach(m=>{const box=document.createElement('div');box.className='reply';box.append(text('strong',m.model),text('small',m.origin+(m.savedOn?' · saved run of '+m.savedOn:'')),text('p',m.status),text('pre',m.raw));el('proof').append(box)})}
function drawPair(){el('next').textContent='Try another pair';el('choices').className='grid';el('howto').textContent='Choose Network A or Network B, then reveal the proof.';
if(!pairs.length){el('question').textContent='No eligible frozen pairs saved.';return}
const pair=pairs[round];el('question').textContent='Which network can still reach '+pair.destination+'?';
pair.choices.forEach((c,i)=>{const name='Network '+String.fromCharCode(65+i),card=document.createElement('article'),pick=text('button','Choose '+name);card.append(text('h2',name),image(c.image,name+' clean diagram'),pick);pick.setAttribute('aria-pressed','false');pick.onclick=()=>{choice=i;el('choices').querySelectorAll('[aria-pressed]').forEach(b=>b.setAttribute('aria-pressed','false'));pick.setAttribute('aria-pressed','true');el('reveal').disabled=false};el('choices').append(card)})}
el('reveal').onclick=()=>{if(mode!=='network'){revealSingle();return}const pair=pairs[round],correct=pair.choices.findIndex(c=>c.answer==='Yes');el('outcome').textContent='You chose Network '+String.fromCharCode(65+choice)+'. Correct choice: Network '+String.fromCharCode(65+correct)+'.';el('proof').hidden=false;el('proof').replaceChildren();
const grid=document.createElement('div');grid.className='grid';pair.choices.forEach((c,i)=>{const card=document.createElement('article');card.append(text('h2','Network '+String.fromCharCode(65+i)+' · '+c.answer),image(c.proof,'Network '+String.fromCharCode(65+i)+' proof'),text('p',c.explanation));grid.append(card)});el('proof').append(grid,text('h2','Saved model replies'),text('p','You chose between two diagrams. Models answered a separate Yes/No question for each diagram. A model listed more than once has more than one saved run, each with its own provider settings.'));
if(!pair.models.length)el('proof').append(text('p','No saved model replies for this pair.'));
pair.models.forEach(m=>{const box=document.createElement('div');box.className='reply';box.append(text('strong',m.model),text('small',m.origin+(m.savedOn?' · saved run of '+m.savedOn:'')),text('p',m.passed?'Correct on both diagrams':'Not correct on both diagrams'));m.replies.forEach((r,i)=>box.append(text('p','Network '+String.fromCharCode(65+i)+' · '+r.status),text('pre',r.raw)));el('proof').append(box)})};
el('next').onclick=()=>{if(mode==='network')round=(round+1)%Math.max(1,pairs.length);else place[mode]=((place[mode]||0)+1)%groups[mode].items.length;draw()};draw();
</script></html>"""
