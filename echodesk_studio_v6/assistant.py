from . import dialogue as engine
from .storage import Turn,stats
from .evidence import usage
import asyncio
COMMAND = "confirm report"
HELP = "Say “confirm report” to save it, “no” to correct it, or “cancel” to discard it."



async def turn(t: Turn):
    text = t.message.lower().strip(" .!?").replace("’", "'").replace(",", "")
    session = engine.calls.get(str(t.session), {})
    if text in ("confirm the report","please confirm the report","confirm my report","please file the report","file the report","confirm report please","yes confirm report","please confirm report"):
        text=t.message=COMMAND
    if text==COMMAND and session.get("ready") and session.pop("interrupted",False):
        return dict(reply=session.get("spoken",HELP),closed=False,source="Review",ms=0)
    if text == COMMAND and session.get("checking"):
        return dict(reply="Did the check help? Say yes, no, or skip.", closed=False, source="Echo", ms=0)
    if text == COMMAND and not session.get("followup"):
        if not session.get("ready") and not session.get("done"):
            return dict(reply="Let's get the details first. Which service is affected?",
                        closed=False, source="Echo", ms=0)
        t.message = "confirm"
    elif session.get("ready") and not session.get("done") and text in (
            "yes", "yes please", "confirm", "go ahead", "please do",
            "file it", "yes go ahead", "yes file it", "yeah", "yep"):
        return dict(reply=HELP, closed=False, source="Awaiting confirmation", ms=0)
    elif text in ("cancel report","cancel the report","do not file it","don't submit it"):
        t.message = "cancel"
    result = await engine.respond(t)
    current = engine.calls.get(str(t.session), {})
    if current.get("ready") and not result["closed"] and result["reply"].endswith(engine.summary(current)):
        result = dict(result, reply=result["reply"] + " " + HELP)
    return result



async def exchange(t: Turn):
    """Shared browser and phone turn, with replay that never performs a write."""
    now = engine.time.monotonic()
    key = str(t.session)
    state = engine.calls.get(key,{})
    if now-state.get("last",now)>1800:
        engine.calls.pop(key,None)
        state={}
    text = t.message.lower().replace("’","'").strip(" .!?").replace(",","")
    if state.get("busy"):
        return dict(reply="One moment, please.", closed=False, source="Echo", ms=0)
    if not state.get("done") and text in ("repeat","please repeat","repeat that","say that again",
            "can you repeat that","sorry can you repeat that","one more time","what was that"):
        state["last"]=now
        return dict(reply=state.get("spoken","Hi, I'm Echo. How can I help you today?"),
                    closed=False,source="Replay",ms=0)

    if state.get("checking") and text in ("it didn't work","no it didn't work","that didn't help",
            "it still doesn't work","it hasn't helped","no it hasn't","no luck","same issue"):
        t.message="no"
    counts=[0,0]
    token=usage.set(counts)
    try:
        result=await turn(t)
    finally:
        usage.reset(token)
    state=engine.calls.get(key,{})
    if not result["closed"] and result["source"]!="Awaiting confirmation":
        state["spoken"]=result["reply"]
    ms=round(1000*(engine.time.monotonic()-now))
    outcome="fixed" if state.pop("fixed",False) else "saved" if state.pop("saved",False) else ""
    await asyncio.to_thread(stats,ms,counts,outcome)
    return dict(result,ms=ms)
