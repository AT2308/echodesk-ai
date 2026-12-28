"""EchoDesk local read-only monitor. Run: python -m uvicorn dashboard:app --port 8002"""
from pathlib import Path
import sqlite3
from contextlib import closing
from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import HTMLResponse

app = FastAPI(title="EchoDesk operations")
DB = Path.home() / ".echodesk" / "demo.sqlite3"


@app.get("/incidents")
def incidents(response: Response):
    response.headers["Cache-Control"] = "no-store"
    if not DB.exists():
        return []
    groups = {}
    try:
        with closing(sqlite3.connect(DB.as_uri() + "?mode=ro", uri=True, timeout=2)) as db:
            for n, service, scope, minutes, created in db.execute(
                "SELECT incident, service, scope, onset_minutes, created FROM reports "
                "ORDER BY created DESC, rowid DESC"
            ):
                item = groups.setdefault(n, dict(id=f"INC-{n}", service=service,
                                                  latest=created, reports=[], high=False))
                item["reports"].append(dict(scope=scope, minutes=minutes, created=created))
                item["high"] = item["high"] or scope == "team" or len(item["reports"]) >= 2
    except sqlite3.Error as exc:
        raise HTTPException(503, "Unable to read the local EchoDesk database.") from exc
    return list(groups.values())


@app.get("/", response_class=HTMLResponse)
def home():
    return """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>EchoDesk AI · Operations</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f1f5f7;color:#142f45;font:15px/1.5 system-ui}
header{background:#102c42;color:white}nav,main{max-width:1180px;margin:auto;padding:22px 4%}
nav,.line{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
nav b{font-size:21px;letter-spacing:-.7px}nav span{color:#80e6cf}
a{color:white;text-decoration:none;background:#08776e;border-radius:8px;padding:9px 15px;font-weight:600}
h1{font-size:clamp(26px,4vw,36px);letter-spacing:-1.3px;margin:10px 0}
h2{font-size:19px;margin:0 0 14px}small,footer,#stamp{color:#536b7c;font-size:13px}
.stats,.grid{display:grid;gap:16px;grid-template-columns:repeat(3,1fr);margin:18px 0}
.grid{grid-template-columns:minmax(0,1.7fr) minmax(260px,1fr)}
section{background:white;border:1px solid #dfe7ea;border-radius:15px;padding:22px}
.stats b{display:block;font-size:34px;font-variant-numeric:tabular-nums}
.stats section:last-child b{color:#a6490c}button,input{font:inherit;color:inherit;border-radius:8px;background:white;border:1px solid #ccd8df;padding:8px 12px}
button{cursor:pointer}button[aria-pressed=true]{background:#15394e;color:white}
input{width:100%;margin-bottom:12px}#items{max-height:55vh;overflow:auto;margin-top:16px}
.row{display:grid;width:100%;text-align:left;gap:5px;padding:14px;margin-bottom:8px;border-color:#e3eaee}
.row:hover,.row[aria-current=true]{background:#edf9f6;border-color:#218478}
em{font:600 12px system-ui;background:#e4f4ef;color:#146651;border-radius:30px;padding:5px 10px}
.high{color:#954100;background:#fff0d9}p{margin:8px 0 15px}article{border-top:1px solid #e1eaec;padding:13px 0}
#detail{align-self:start;max-height:78vh;overflow:auto}footer{padding-bottom:20px}
@media(max-width:760px){.grid{grid-template-columns:1fr}.stats{gap:6px}.stats section{padding:10px}.stats b{font-size:25px}section{padding:14px}#items{max-height:38vh}}
</style>
<header><nav><b>EchoDesk <span>AI</span></b>Local simulation<a href="http://127.0.0.1:8001/" target="_blank" rel="noopener">New call ↗</a></nav></header>
<main><div class="line"><h1>Incident overview</h1><span id="stamp" role="status">Connecting…</span></div>
<div class="stats"><section>Reports<b id="total">–</b></section><section>Incidents<b id="count">–</b></section><section>Flagged<b id="flagged">–</b></section></div>
<div class="grid"><section><h2>Incident history</h2>
<input id="query" type="search" aria-label="Find incident or service" placeholder="Search by service or incident ID">
<button id="all" aria-pressed="true">All</button> <button id="only" aria-pressed="false">High priority</button>
<div id="items"></div></section><section id="detail"></section></div>
<footer>All locally saved reports · Read-only · Checks every 3 seconds. Two reports on one incident or one team report trigger review. A flag does not confirm an outage.</footer></main>
<script>
const el=id=>document.getElementById(id);
const when=t=>new Date(t*1000).toLocaleString(undefined,{month:'short',day:'numeric',year:'numeric',hour:'2-digit',minute:'2-digit',second:'2-digit'});
let rows=[],selected='',high=false,previous='';
function add(parent,tag,text='',cls=''){
 const n=document.createElement(tag);n.textContent=text;n.className=cls;parent.append(n);return n;
}
function render(){
 const q=el('query').value.toLowerCase().trim();
 const visible=rows.filter(x=>(!high||x.high)&&(x.id+' '+x.service).toLowerCase().includes(q));
 if(!visible.some(x=>x.id===selected))selected=visible[0]?.id||'';
 el('total').textContent=rows.reduce((n,x)=>n+x.reports.length,0);
 el('count').textContent=rows.length;el('flagged').textContent=rows.filter(x=>x.high).length;
 const box=el('items'),d=el('detail');box.replaceChildren();d.replaceChildren();
 if(!visible.length){add(box,'p',rows.length?'No matching incidents.':'No reports yet. Confirm a report in the chat to see it here.');add(d,'h2','Report timeline');return;}
 for(const x of visible){
  const b=add(box,'button','','row');b.setAttribute('aria-current',String(x.id===selected));
  const top=add(b,'span','','line');add(top,'b',x.id+' · '+x.service);add(top,'em',x.high?'High priority':'Normal',x.high?'high':'');
  add(b,'small',x.reports.length+(x.reports.length===1?' report':' reports')+' · '+when(x.latest));
  b.onclick=()=>{selected=x.id;render();box.querySelector('[aria-current=true]').focus({preventScroll:true})};
  if(selected!==x.id)continue;
  add(d,'h2',x.id+' · '+x.service);
  const team=x.reports.some(r=>r.scope==='team');
  add(d,'b',x.high?'Possible outage · Review needed':'Individual report');
  add(d,'p',team?'A caller reported team-wide impact.':x.high?'Multiple reports were linked to this service.':'No other reports linked yet.');
  add(d,'small','REPORT TIMELINE · NEWEST FIRST');
  x.reports.forEach((r,i)=>{
    const a=add(d,'article');add(a,'b','Report '+(x.reports.length-i)+' · '+r.scope);
    add(a,'div',when(r.created));add(a,'small',r.minutes==null?'Onset unknown':'Reported onset '+r.minutes+' min before this report');
  });
 }
}
el('query').oninput=render;
for(const id of ['all','only'])el(id).onclick=()=>{high=id==='only';el('all').setAttribute('aria-pressed',String(!high));el('only').setAttribute('aria-pressed',String(high));render()};
async function refresh(){
 try{
  const res=await fetch('/incidents',{cache:'no-store',signal:AbortSignal.timeout(5000)});
  if(!res.ok)throw Error();
  const data=await res.json(),key=JSON.stringify(data);
  if(key!==previous){rows=data;render();previous=key}
  el('stamp').textContent='Updated '+new Date().toLocaleTimeString();
 }catch{el('stamp').textContent='Refresh failed · Data may be stale · Retrying'}
 setTimeout(refresh,3000)
}
refresh()
</script></html>"""
