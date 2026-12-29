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
        options.insert(0,"Ask the incident lead to verify impact across independent callers and check service health.")
    if row["status"]=="Resolved":
        options=["Confirm recovery with affected users and document the resolution.","Review the timeline for recurrence before closing the investigation."]
    facts=dict(service=service,priority=row["priority"],status=row["status"],reports=len(reports),
               team_reports=sum(x["scope"]=="team" for x in reports),reason=row["reason"],
               attempted_checks=attempted)
    fallback=dict(source="Rule-based",summary=f"{service} · {row['priority']} · {row['status']}. "
                  f"{len(reports)} report(s). {row['reason']}. {len(attempted)} unsuccessful check(s).",
                  recommendation=options[0])
    schema={"type":"object","properties":{
        "summary":{"type":"string"},
        "choice":{"type":"integer","enum":list(range(1,len(options)+1))}},
        "required":["summary","choice"],"additionalProperties":False}
    prompt=("Write one short factual sentence in English for an IT handover. "
            f"Begin the summary with {service}. Use only the facts supplied. "
            "Do not claim a confirmed outage, distinct callers, causes or actions. "
            "Select the next step using its number. Return only JSON with keys summary and choice. "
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
                    summary=obj["summary"].strip()
                    choice=obj["choice"]
                    if isinstance(choice,str) and choice.strip() in {str(i) for i in range(1,len(options)+1)}:
                        choice=int(choice.strip())
                    if type(choice) is not int or not 1<=choice<=len(options):
                        reasons.append("invalid action number")
                        continue
                    if not 8<=len(summary)<=320:
                        reasons.append("summary length outside 8–320 characters")
                        continue
                    if service.lower() not in summary.lower():
                        reasons.append("summary omitted expected service")
                        continue
                    return dict(source="Qwen draft · verify details",summary=summary,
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
