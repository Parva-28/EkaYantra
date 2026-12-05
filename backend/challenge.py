"""The same self-contained challenge is served on the website and inside judge ZIPs."""
from base64 import b64encode
import json
from .comparison import CONTROLLED_MODE, input_fingerprint
from .evaluation import read_question_png
from .judge_summary import short


def challenge_html(store, report):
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
            if "mock" in run["provider"].lower() or run["model"].startswith(("mock/","test/")):
                continue
            rows=[next((r for r in run["results"] if r["taskId"]==choice["id"]),None) for choice in choices]
            if not any(rows):
                continue
            models.append(dict(model=short(run["model"].removesuffix(":free")),savedOn=run.get("createdAt","")[:10],origin="Real · local" if run["model"].startswith("local/") else "Real · hosted",
                replies=[dict(raw=r.get("rawResponse") or r.get("error") or "No reply saved.",status=r["status"]) if r else dict(raw="No reply saved.",status="missing") for r in rows],
                passed=all(r and r["status"]=="correct" for r in rows)))
        pairs.append(dict(choices=choices,models=models,destination=labels[graph["target"]]))
    payload=json.dumps(pairs,ensure_ascii=False).replace("<","\\u003c")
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
/* Follows the website's theme; the diagrams keep their own white background. */
[data-theme=dark]{color-scheme:dark}[data-theme=dark] body{background:#0b1220;color:#edf2fb}[data-theme=dark] :is(article,button,dialog){background:#131d31;color:#edf2fb;border-color:#2a3a59}
[data-theme=dark] button[aria-pressed=true]{background:#1e3054;outline-color:#93c0ff}[data-theme=dark] .primary{background:#2556c9;color:white}[data-theme=dark] .reply{border-color:#2a3a59}[data-theme=dark] small{color:#aebbd4}
</style>
<script>
function theme(){try{document.documentElement.dataset.theme=localStorage.getItem('ekayantra-theme')==='dark'?'dark':'light'}catch{}}
theme();addEventListener('storage',theme);
</script><h1>Judge’s Challenge</h1><p id="question"></p><p>Choose Network A or Network B, then reveal the proof.</p>
<div id="choices" class="grid"></div><p id="outcome" aria-live="polite"></p><div class="actions"><button class="primary" id="reveal" disabled>Reveal proof</button><button id="next">Try another pair</button></div>
<section id="proof" hidden></section><dialog id="zoom" aria-label="Enlarged network"><form method="dialog"><button>Close</button></form><img id="large" alt="Enlarged network"></dialog>
<script id="pairs" type="application/json">__DATA__</script>
<script>
const pairs=JSON.parse(document.getElementById('pairs').textContent);let round=0,choice=null;
const el=id=>document.getElementById(id);
function text(tag,value){const node=document.createElement(tag);node.textContent=value;return node}
function enlarge(src){el('large').src=src;const zoom=el('zoom'),frame=window.frameElement;
// Inside the website the frame is as tall as its content, so keep the dialog in the part of it that is on screen.
if(frame){const top=Math.max(0,-frame.getBoundingClientRect().top)+16;zoom.style.margin='0 auto';zoom.style.top=top+'px';zoom.style.maxHeight=(window.parent.innerHeight-32)+'px'}
zoom.showModal()}
function image(src,label){const box=document.createElement('div'),img=document.createElement('img'),button=text('button','Enlarge');img.src=src;img.alt=label;button.onclick=()=>enlarge(src);box.append(img,button);return box}
function draw(){if(!pairs.length){el('question').textContent='No eligible frozen pairs saved.';return}
const pair=pairs[round];choice=null;el('question').textContent='Which network can still reach '+pair.destination+'?';el('choices').replaceChildren();el('proof').hidden=true;el('proof').replaceChildren();el('outcome').textContent='';el('reveal').disabled=true;
pair.choices.forEach((c,i)=>{const name='Network '+String.fromCharCode(65+i),card=document.createElement('article'),pick=text('button','Choose '+name);card.append(text('h2',name),image(c.image,name+' clean diagram'),pick);pick.setAttribute('aria-pressed','false');pick.onclick=()=>{choice=i;el('choices').querySelectorAll('[aria-pressed]').forEach(b=>b.setAttribute('aria-pressed','false'));pick.setAttribute('aria-pressed','true');el('reveal').disabled=false};el('choices').append(card)})}
el('reveal').onclick=()=>{const pair=pairs[round],correct=pair.choices.findIndex(c=>c.answer==='Yes');el('outcome').textContent='You chose Network '+String.fromCharCode(65+choice)+'. Correct choice: Network '+String.fromCharCode(65+correct)+'.';el('proof').hidden=false;el('proof').replaceChildren();
const grid=document.createElement('div');grid.className='grid';pair.choices.forEach((c,i)=>{const card=document.createElement('article');card.append(text('h2','Network '+String.fromCharCode(65+i)+' · '+c.answer),image(c.proof,'Network '+String.fromCharCode(65+i)+' proof'),text('p',c.explanation));grid.append(card)});el('proof').append(grid,text('h2','Saved model replies'),text('p','You chose between two diagrams. Models answered a separate Yes/No question for each diagram. A model listed more than once has more than one saved run, each with its own provider settings.'));
if(!pair.models.length)el('proof').append(text('p','No saved model replies for this pair.'));
pair.models.forEach(m=>{const box=document.createElement('div');box.className='reply';box.append(text('strong',m.model),text('small',m.origin+(m.savedOn?' · saved run of '+m.savedOn:'')),text('p',m.passed?'Correct on both diagrams':'Not correct on both diagrams'));m.replies.forEach((r,i)=>box.append(text('p','Network '+String.fromCharCode(65+i)+' · '+r.status),text('pre',r.raw)));el('proof').append(box)})};
el('next').onclick=()=>{round=(round+1)%pairs.length;draw()};draw();
</script></html>"""
