from .playbooks import BOOK, matches, urgency
from .storage import check_for
import uuid
from .evidence import details, inference
from .storage import recent
import asyncio
import httpx
from .storage import MODEL
import re
import sqlite3
import time
from .storage import Turn, classify, record

calls = {}
numbers = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
units = {word:i for i,word in enumerate(numbers)}
units.update(twenty=20,thirty=30,forty=40,fifty=50,sixty=60)

def duration(text):
    if text in ("unsure","unknown","i don't know","not sure","i'm not sure"):
        return None
    if re.search(r"\b(just now|a moment ago)\b",text):
        return 0
    text = re.sub(r"\bhalf an hour\b", "30 minutes", text)
    text = re.sub(r"\ban? (hour|minute)\b",r"1 \1",text)
    text = re.sub(r"\b(twenty|thirty|forty|fifty)[ -](one|two|three|four|five|six|seven|eight|nine)\b",
                  lambda m:str(units[m[1]]+units[m[2]]),text)
    text = re.sub(r"\b[a-z]+\b",lambda m:str(units.get(m[0],m[0])),text)
    matches = re.findall(r"\b(\d{1,3})\s*(hours?|hrs?|minutes?|mins?)\b",text)
    if matches:
        return sum(int(n)*(60 if u.startswith('h') else 1) for n,u in matches)
    if re.fullmatch(r"\d{1,3}",text):
        return int(text)
    return ...

def impact(text):
    if re.search(r"\b(me and|and me|others too|two colleagues|my colleagues|my coworkers)\b",text):
        return "team"
    if re.search(r"\b(not just me|not only me|everyone on my team)\b", text):
        return "team"
    if re.search(r"\b(only me|just me|just for me|only for me|just myself|only affects me|just affecting me|only affecting me|me alone|no one else|nobody else|not the team|not my team|only one affected|just my laptop|only my laptop|just my computer|just my device|only on my device|just on my laptop|just me and nobody else)\b",text) or text in ('me','myself'):
        return "individual"
    if re.search(r"\b(team|everyone|whole office|all of us|colleagues|coworkers|department|everybody)\b",text):
        return "team"

def summary(s):
    n=s['minutes']
    when = "I'm unsure when it began" if n is None else ("it just started" if not n else f"it started about {n} minute{'s' if n!=1 else ''} ago")
    who="your team" if s["scope"]=="team" else "just you"
    extra={"Urgent":" You've marked this urgent.","Low":" You said this can wait."}.get(s.get("urgency"),"")
    if s.get("period"): when="it began "+s["period"]
    features=", ".join(v for v in (s.get("symptom"),s.get("site")) if v)
    if features: extra=" Details: "+features+"."+extra
    return f"So the {s['service']} issue affects {who}, and {when}.{extra}"

async def phrase(stage,service,scope):
    """Generate one question using only structured context. No tool access."""
    instructions={
        "scope":"Ask whether only the caller or their team is affected. Include 'you' and 'team'.",
        "minutes":"Ask how many minutes ago the issue started. Use the word minutes.",
        "confirm":"Ask permission to file a report now. Use the words file and report.",
    }
    prompt=("You are Echo, a friendly IT support agent speaking on a call. "
            "Return exactly one short, conversational English question under 17 words. "
            "Use everyday words. No introduction, claims, troubleshooting, or extra requests. "
            f"Service: {service}. Impact: {scope or 'unknown'}. "+instructions[stage])
    try:
        async with asyncio.timeout(3), httpx.AsyncClient(trust_env=False) as client:
            res=await client.post("http://127.0.0.1:11434/api/chat",json={
                "model":MODEL,"stream":False,"think":False,
                "messages":[{"role":"user","content":prompt}],
                "options":{"temperature":0.55,"num_predict":42}})
            res.raise_for_status()
            q=res.json()['message']['content'].strip().strip('"')
    except (httpx.HTTPError,TimeoutError,ValueError,TypeError,KeyError,AttributeError):
        return None
    low=q.lower()
    if (not re.fullmatch(r"[A-Za-z ,’'\-]{5,124}\?",q) or len(q.split())>17 or
        re.search(r"password|token|code|pin\b|credential|name|address|number|account|link|login|filed|created|logged|fixed|resolved|escalat|submitted|confirmed|already|outage",low)):
        return None
    for other in BOOK:
        if other!=service and other.lower() in low:
            return None
    required={"scope":("you","team"),"minutes":("minutes",),"confirm":("file","report")}
    if not all(word in low.split('?')[0].replace(',','').split() for word in required[stage]):
        return None
    if stage=="confirm" and not low.startswith(("should i ","can i ","may i ","shall i ","would you like me to ","do you want me to ")):
        return None
    if stage!="confirm" and re.search("file|report|submit",low):
        return None
    return q


async def respond(t: Turn):
    start=time.monotonic()
    key=str(t.session)
    for k in list(calls):
        if start-calls[k]['last']>1800:
            del calls[k]
    s=calls.setdefault(key,{'last':start})
    if s.get('done'):
        return s['done']
    source="Echo"
    def say(reply,closed=False):
        data=dict(reply=reply,closed=closed,source=source,ms=round((time.monotonic()-start)*1000))
        if closed:
            s['done']=data
        return data
    async def ask(stage, fallback, prefix=""):
        nonlocal source
        s["busy"]=True
        try:
            try:
                question=await asyncio.wait_for(phrase(stage,s["service"],s.get("scope")),1.25)
            except TimeoutError:
                question=None
        finally:
            s["busy"]=False
        inference(bool(question))
        source="Qwen · generated question" if question else "Guided fallback"
        return say(prefix+(question or fallback))
    if s.get('busy'):
        return say("One moment, I'm still checking that.")
    s['last']=start
    text=t.message.lower().strip(" .!?").replace("’","'").replace(",","")
    goodbye = "Thank you for contacting EchoDesk. Have a great day. Goodbye!"
    if text in ("end call", "stop call", "bye", "goodbye", "good bye", "hang up"):
        return say(goodbye, True)
    if re.search(r"\b(?:otp|passcode|pin|\d{4,})\b",text) or ("password" in text and not re.fullmatch(
            r"(?:i |i've )?(?:forgot|forgotten|lost|need to reset) (?:my )?password",text)):
        return say("Please leave out private details and codes. Can you rephrase that?")
    if "password" in text: text="sign-in failed"
    if s.get("followup"):
        if text in ("no", "no thanks", "no thank you", "nope", "nothing else", "no nothing else",
                    "that's all", "thats all", "no that's all", "that's it", "no that's it", "all good",
                    "thank you", "thanks", "i'm good", "no i'm good", "no more", "cancel", "stop",
                    "no thank you very much", "no thanks that's all", "no that is all"):
            return say(goodbye, True)
        another = text in ("yes", "yeah", "yes please", "sure", "yep", "yes i do", "another issue", "please do")
        if not another and not matches(text):
            return say("Would you like help with another issue? Say yes or no.")
        channel=s.get("channel","Browser")
        s.clear()
        s["channel"]=channel
        s.update(last=start, report_key=str(uuid.uuid4()))
        if another:
            return say("Of course. Please describe the next issue.")
    if text in ('no cancel','please cancel','cancel please','cancel','stop','never mind','nevermind',"don't file it","cancel it"):
        return say("I've cancelled this request. " + goodbye, True)
    if text in ('restart','start over'):
        key_for_report = s.get("report_key", key)
        channel=s.get("channel","Browser")
        s.clear()
        s["channel"]=channel
        s["report_key"] = key_for_report
        s['last']=start
        return say("Let's start again. What's happening?")
    if re.search(r"\b(password|otp|passcode|pin|\d{4,})\b",text):
        return say("Please leave out private details and codes. Can you rephrase that?")
    s['origin']=key
    level=urgency(text)
    if level:
        s.update(urgency=level,correcting=False)
    if s.get("checking") and matches(text) and s.get("service") not in matches(text):
        s.update(checking=False,checked=False,attempt=0)
    if s.get("checking") and impact(text)=="team":
        s.update(checking=False,checked=True,attempt=0)
    if s.get("checking"):
        if text in ("yes","yes it worked","worked","fixed","it worked","resolved","it works","it works now","that worked","yes thanks","yes it did"):
            s.update(checking=False,followup=True,ready=False)
            s["fixed"]=True
            return say("Glad that worked. No report was filed. Is there anything else I can help you with today?")
        skip=text in ("skip","skip troubleshooting","file a report","create a ticket","report it")
        if not skip and not re.search(r"\b(no|nope|still|didn't|did not|doesn't|failed|not working|not fixed|not resolved)\b",text):
            return say("Did that fix the issue? Say yes, no, or skip.")
        s.update(checking=False,checked=True,attempt=0 if skip else s["step"])
        elapsed=duration(text)
        if elapsed is not ...:
            s["minutes"]=elapsed
        text=""
    if text in ('yes','yes please','confirm','go ahead','please do','file it','yes go ahead','yes file it'):
        if s.get('ready'):
            try:
                num,count,high=record(s.get("report_key", key),s)
            except (sqlite3.Error,OSError):
                return say("I couldn't verify the save. Say confirm report to retry or cancel to stop.")
            s["saved"]=True
            source='SQLite · saved locally'
            line=(f"I've linked your report to INC-{num}. That's {count} reports so far." if count>1
                  else f"I've logged this as INC-{num}.")
            if high:
                line+=" I've flagged it for review as a possible outage."
            s.update(ready=False, followup=True)
            return say(line + " Is there anything else I can help you with today?")
        if s.get('correcting'):
            return say("What should I change? You can say, for example, 'just me'.")
    if s.get("ready") and text in ("actually no","no that's wrong","let me change that","that is incorrect","that's not right"):
        text="no"
    if s.get('ready') and text in ('no','nope','wrong','change','correct','no thanks'):
        s.update(ready=False,correcting=True)
        return say("What should I change? The service, who’s affected, urgency, or when it started?")
    if not s.get('service') or matches(text):
        s['busy']=True
        try:
            try:
                service,source=await asyncio.wait_for(classify(text),1.5)
            except TimeoutError:
                choices=matches(text)
                service=choices[0] if len(choices)==1 else None
                source="Keyword fallback"
        finally:
            s['busy']=False
        inference(source==MODEL)
        if not service and len(matches(text))>1:
            s.update(ready=False,service=None)
            return say("Let's handle one issue at a time. Which service should we start with?")
        if service:
            if s.get("service")!=service:
                if s.get("service"):
                    for field in ("site","symptom","aware","pending_symptom"):
                        s.pop(field,None)
                s.update(checked=False,attempt=0,ready=False,description=text)
            s['service']=service
            s['correcting']=False
    symptoms,sites=details(text)
    if sites: s["site"]=sites[0]
    if len(symptoms)==1:
        s["symptom"]=symptoms[0]
        s.pop("pending_symptom",None)
    if len(symptoms)>1:
        s.update(ready=False,pending_symptom=True)
    if s.get("pending_symptom"):
        if text in ("skip","unsure","not sure"):
            s.pop("pending_symptom",None)
            s.pop("symptom",None)
        else:
            return say("Which symptom should I record? Describe one, or say skip.")
    scope=impact(text)
    if scope:
        s.update(scope=scope,correcting=False)
    minutes=duration(text)
    period=re.search(r"\b(yesterday(?: morning| evening| afternoon)?|this morning|last night|this afternoon|this evening)\b",text)
    if period:
        s.update(minutes=None,period=period[0],correcting=False)
    elif minutes is not ...:
        s.pop("period",None)
        s.update(minutes=minutes,correcting=False)
    elif re.search(r"\b(started|began|since|ago|onset|start time|last week|today|o'clock|last monday|last tuesday|last wednesday|last thursday|last friday)\b",text) or (
            (s.get('ready') or s.get('correcting')) and re.search(r"\b(actually|instead|correction|earlier|later|last week|today|o'clock)\b",text)
            and not (scope or sites or symptoms or level or matches(text))):
        s.pop("minutes",None)
        s.pop("period",None)
        s.update(ready=False,correcting=False)
        return say("I missed the new start time. About how many minutes ago, or say unknown.")
    if s.get('ready') and minutes is ... and not (period or scope or sites or symptoms or level or matches(text)):
        s.update(ready=False,correcting=True)
        return say("I didn’t catch the correction. Tell me which detail to change, or say start over.")
    if not s.get('service'):
        return say("Which service is giving you trouble? I can help with VPN, email, Wi-Fi, printers, Teams or sign-in.")
    if not s.get("aware") and recent(s):
        s["aware"]=True
        s["context"]=True
    prefix=""
    if s.pop("context",False):
        prefix="There’s a recent similar report. I'll check whether yours matches. "
    if prefix and s["service"]=="VPN" and not s.get("symptom") and not s.get("scope"):
        return say(prefix+"Is it an authentication error, a timeout, or something else? You can say skip.")
    if not s.get('scope'):
        return await ask("scope", f"Is the {s['service']} issue affecting just you, or your team too?",prefix)
    if s['scope']=='individual' and not s.get('checked'):
        s['busy']=True
        try:
            try:
                step=await asyncio.wait_for(check_for(s["service"],s.get("description","")),1.25)
            except TimeoutError:
                inference(False)
                step=1
        finally:
            s['busy']=False
        s.update(step=step,checking=True,ready=False)
        return say(prefix+BOOK[s["service"]][step]+" Did that fix it? Say yes, no, or skip.")
    if 'minutes' not in s:
        return await ask("minutes", "When did you first notice it? A rough number of minutes is fine.",prefix)
    if s.get('correcting'):
        return say("Tell me the corrected detail, or say start over.")
    s['ready']=True
    return say(prefix+summary(s))

