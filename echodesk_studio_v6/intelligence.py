"""Local, on-demand incident summaries. Never expose transcripts to the analyst prompt."""
import asyncio
import json
import httpx
from .storage import MODEL
from .playbooks import BOOK

async def brief(row):
    reports=row["reports"]
    attempted=list(dict.fromkeys(x["attempt"] for x in reports if x["attempt"]))
    service=row["service"]
    options=[x for x in BOOK[service][1:3] if x not in attempted]
    if row["hypothesis"]:
        options.insert(0, row["hypothesis"].split(". ",1)[-1])
    options.append("Ask the service owner to verify scope and review recent changes before taking action.")
    if row["major"]:
        options=[BOOK[service][3].split(". ",1)[-1],
                 "Ask the incident lead to verify team impact and review service health.",
                 "Compare the reported symptoms with recent changes and monitoring alerts."]
    if row["status"]=="Resolved":
        options=["Confirm recovery with affected users and document the resolution.","Review the timeline for recurrence before closing the investigation."]
    facts=dict(service=service,priority=row["priority"],status=row["status"],reports=len(reports),
               team_reports=sum(x["scope"]=="team" for x in reports),reason=row["reason"],
               sessions=row.get("sessions"),sites=row.get("site",[]),symptoms=row.get("symptom",[]),
               matching=row.get("strength"),attempted_checks=attempted)
    def quantity(n,label):
        return f"{n} {label}" + ("" if n==1 else "s")
    sessions=row.get("sessions")
    summary=f"{service} · {row['priority']} · {row['status']}. "+quantity(len(reports),"report")
    if sessions is not None:
        summary+=" across "+quantity(sessions,"session")
    summary+=". "+quantity(facts["team_reports"],"report")+(" indicates" if facts["team_reports"]==1 else " indicate")+" team impact."
    for site in facts["sites"]:
        n=sum(x.get("site")==site for x in reports)
        if n:
            summary+=f" {site} appears in {n} of {len(reports)} reports."
    if attempted:
        summary+=" Unsuccessful checks recorded: "+str(sum(bool(x["attempt"]) for x in reports))+"."
    summary+=" Common cause unverified."
    fallback=dict(source="Rule-based",summary=summary,recommendation=options[0])
    schema={"type":"object","properties":{
        "choice":{"type":"integer","enum":list(range(1,len(options)+1))}},
        "required":["choice"],"additionalProperties":False}
    prompt=("Choose the best next step for this IT incident. Return only JSON with the integer key choice. "
            "Facts "+json.dumps(facts)+" Options "+json.dumps(dict(enumerate(options,1))))
    reasons=[]
    try:
        async with asyncio.timeout(20), httpx.AsyncClient(trust_env=False,timeout=16) as client:
            for fmt in (schema,"json"):
                try:
                    res=await client.post("http://127.0.0.1:11434/api/chat",json={
                        "model":MODEL,"think":False,"stream":False,"format":fmt,
                        "messages":[{"role":"user","content":prompt}],
                        "options":{"temperature":0,"num_predict":200}})
                    if res.status_code in (400,422,500,501) and fmt==schema:
                        reasons.append(f"schema request HTTP {res.status_code}")
                        continue
                    res.raise_for_status()
                    payload=res.json()
                    if payload.get("done_reason")=="length":
                        reasons.append("generation reached token limit")
                        continue
                    obj=json.loads(payload["message"]["content"])
                    choice=obj["choice"]
                    if isinstance(choice,str) and choice.strip() in {str(i) for i in range(1,len(options)+1)}:
                        choice=int(choice.strip())
                    if type(choice) is not int or not 1<=choice<=len(options):
                        reasons.append("invalid action number")
                        continue
                    return dict(source="Qwen selected the next step · summary from records",summary=summary,
                                recommendation=options[choice-1])
                except (ValueError,TypeError,KeyError,AttributeError):
                    reasons.append("malformed JSON or missing response fields")
    except (TimeoutError,httpx.TimeoutException):
        reasons.append("handover timed out")
    except httpx.HTTPStatusError as exc:
        reasons.append(f"Ollama HTTP {exc.response.status_code}")
    except httpx.HTTPError:
        reasons.append("cannot reach Ollama")
    fallback["diagnostic"]=" / ".join(reasons)
    return fallback
