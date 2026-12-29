from .playbooks import signal, BOOK
"""Local EchoDesk Studio. Never expose the browser server via a tunnel."""
import secrets, time, sqlite3
from pathlib import Path
from contextlib import asynccontextmanager, closing
from collections import deque
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, Response, Depends
from fastapi.responses import FileResponse
from pydantic import BaseModel
from starlette.middleware.trustedhost import TrustedHostMiddleware
from . import storage
from .assistant import exchange as turn

ROOT = Path(__file__).resolve().parent
code = secrets.token_hex(5)
tokens = {}
attempts = deque()

@asynccontextmanager
async def lifespan(app):
    print(f"\nEchoDesk operations access code: {code}\nKeep this code private. It changes on restart.\n",flush=True)
    yield

app = FastAPI(lifespan=lifespan, openapi_url=None, docs_url=None, redoc_url=None)
app.add_middleware(TrustedHostMiddleware,allowed_hosts=["127.0.0.1","localhost","testserver"])

@app.middleware("http")
async def protect(request: Request,call_next):
    if request.method=="POST":
        origin=request.headers.get("origin")
        if origin and origin!=str(request.base_url).rstrip("/"):
            return Response(status_code=403)
        if not request.headers.get("content-type","").startswith("application/json"):
            return Response(status_code=415)
    res=await call_next(request)
    res.headers["Cache-Control"]="no-store"
    res.headers["X-Frame-Options"]="DENY"
    res.headers["Referrer-Policy"]="no-referrer"
    return res

app.post("/turn")(turn)

@app.get("/")
def employee():
    return FileResponse(ROOT/"employee.html")

@app.get("/operations")
def operations():
    return FileResponse(ROOT/"operations.html")

@app.get("/assets/{name}")
def asset(name:str):
    if name not in {"design.css","shared.js","employee.js","operations.js"}:
        raise HTTPException(404)
    return FileResponse(ROOT/name)

class Access(BaseModel):
    code: str

@app.post("/login")
def login(body:Access,response:Response):
    now=time.monotonic()
    while attempts and now-attempts[0]>60:
        attempts.popleft()
    if len(attempts)>=8:
        raise HTTPException(429,"Wait a minute before trying again.")
    if not secrets.compare_digest(body.code.strip().lower().encode(),code.encode()):
        attempts.append(now)
        raise HTTPException(401,"Check the access code in the server terminal.")
    token=secrets.token_urlsafe(32)
    tokens[token]=now+28800
    response.set_cookie("edops",token,max_age=28800,httponly=True,samesite="strict")
    return {"ok":True}

def require_admin(request:Request):
    if tokens.get(request.cookies.get("edops"),0)<=time.monotonic():
        raise HTTPException(401)

@app.post("/logout")
def logout(request:Request,response:Response):
    tokens.pop(request.cookies.get("edops"),None)
    response.delete_cookie("edops")
    return {"ok":True}

def connect():
    con=sqlite3.connect(storage.DB,timeout=3)
    con.execute("""CREATE TABLE IF NOT EXISTS ed_reviews(
        incident INTEGER PRIMARY KEY, status TEXT, report_count INTEGER, changed INTEGER)""")
    con.execute("CREATE TABLE IF NOT EXISTS ed_checks(session TEXT PRIMARY KEY, step INTEGER)")
    con.execute("CREATE TABLE IF NOT EXISTS ed_history(incident INTEGER,status TEXT,stamp INTEGER)")
    storage.channels(con)
    return con

@app.get("/incidents",dependencies=[Depends(require_admin)])
def incidents():
    if not storage.DB.exists():
        return []
    try:
        with closing(connect()) as con:
            if not con.execute("SELECT 1 FROM sqlite_master WHERE name='reports'").fetchone():return []
            groups={}
            rows=con.execute("""SELECT r.incident,r.service,r.scope,r.onset_minutes,r.created,
                       v.status,v.report_count,v.changed,c.step,ch.channel,u.urgency,e.origin,e.symptom,e.site,e.period
                       FROM reports r JOIN evidence e USING(session) LEFT JOIN ed_urgency u ON u.session=r.session LEFT JOIN ed_channels ch ON ch.session=r.session LEFT JOIN ed_checks c ON r.session=c.session LEFT JOIN ed_reviews v ON r.incident=v.incident
                       ORDER BY r.created DESC,r.rowid DESC""")
            for n,service,scope,minutes,stamp,status,count,changed,step,channel,urgency,origin,symptom,site,period in rows:
                row=groups.setdefault(n,dict(id=f"INC-{n}",service=service,latest=stamp,
                       history=[],reports=[],status=status or "Open",changed=changed,reviewed=count or 0))
                row["reports"].append(dict(origin=origin,site=site,symptom=symptom,period=period,urgency=urgency or "Normal",channel=channel or "Legacy",scope=scope,minutes=minutes,created=stamp,attempt=BOOK[service][step] if step in (1,2) and service in BOOK else None))
                if status=="Resolved" and len(row["reports"])>count:
                    row.update(status="Open",changed=None)
            for n,status,stamp in con.execute("SELECT * FROM ed_history ORDER BY rowid DESC"):
                if n in groups:
                    groups[n]["history"].append(dict(status=status,stamp=stamp))
            for row in groups.values():
                signal(row)
                for x in row["reports"]: x.pop("origin")
                for field in ("symptom","site"):
                    row[field]=sorted({x[field] for x in row["reports"] if x[field]})
                row["strength"]="Single session" if row["sessions"]==1 else (
                    "Matching symptom" if all(x["symptom"] for x in row["reports"]) else "Provisional match")
                row["basis"]="Same service within 15 minutes of the previous report" if len(row["reports"])>1 else "First report"

            return list(groups.values())
    except sqlite3.Error as exc:
        raise HTTPException(503,"Unable to read the local database.") from exc

class Update(BaseModel):
    status: Literal["Open","In review","Resolved"]
    count: int
    revision: int

@app.post("/incidents/{number}",dependencies=[Depends(require_admin)])
def review(number:int,body:Update):
    if not storage.DB.exists():raise HTTPException(404)
    with closing(connect()) as con, con:
        con.execute("BEGIN IMMEDIATE")
        count=con.execute("SELECT count(*) FROM reports WHERE incident=?",(number,)).fetchone()[0]
        if not count:raise HTTPException(404)
        rev=con.execute("SELECT count(*) FROM ed_history WHERE incident=?",(number,)).fetchone()[0]
        if rev!=body.revision or count!=body.count:raise HTTPException(409,"A report arrived. Review the updated timeline.")
        latest=con.execute("SELECT status,report_count FROM ed_reviews WHERE incident=?",(number,)).fetchone()
        if latest and latest[0]==body.status and latest[1]==count:
            return {"ok":True}
        con.execute("INSERT INTO ed_history VALUES (?,?,?)",(number,body.status,int(time.time())))
        con.execute("INSERT OR REPLACE INTO ed_reviews VALUES(?,?,?,?)",(number,body.status,count,int(time.time())))
    return {"ok":True}

@app.post("/incidents/{number}/brief",dependencies=[Depends(require_admin)])
async def incident_brief(number:int):
    import asyncio
    from .intelligence import brief
    rows=await asyncio.to_thread(incidents)
    row=next((r for r in rows if r["id"]==f"INC-{number}"),None)
    if not row or row["service"] not in BOOK:
        raise HTTPException(404)
    return dict(await brief(row),count=len(row["reports"]),revision=len(row["history"]))

@app.get("/activity",dependencies=[Depends(require_admin)])
def activity():
    empty=dict(turns=0,fixed=0,saved=0,ms=None,requests=0,fallbacks=0)
    if not storage.DB.exists():return empty
    with closing(sqlite3.connect(storage.DB)) as c:
        if not c.execute("SELECT 1 FROM sqlite_master WHERE name='events'").fetchone():return empty
        values=c.execute("""SELECT count(*),sum(outcome='fixed'),sum(outcome='saved'),
            round(avg(ms)),sum(requests),sum(fallbacks) FROM events WHERE stamp>=?""",
            (int(time.time())-86400,)).fetchone()
        return dict(zip(empty,values)) if values[0] else empty
