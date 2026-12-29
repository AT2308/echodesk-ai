"""Run python -m echodesk_studio_v5.phone for an offline test. For live use, set PUBLIC_HOST
(hostname only) and TWILIO_AUTH_TOKEN in the environment, then run
python -m uvicorn echodesk_studio_v5.phone:app --host 127.0.0.1 --port 8003
Forward only this port through HTTPS/WSS. Set the Twilio number's incoming
voice webhook to POST https://YOUR_PUBLIC_HOST/voice. Use fictional data.
"""
import asyncio
import os
import re
import uuid
from xml.etree import ElementTree as ET

from fastapi import FastAPI, HTTPException, Request, Response, WebSocket, WebSocketDisconnect
from twilio.request_validator import RequestValidator
from . import storage as desk, assistant, dialogue

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
if __name__ == "__main__":
    host, token = "demo.example", "offline-test-only"
else:
    host, token = os.environ["PUBLIC_HOST"], os.environ["TWILIO_AUTH_TOKEN"]
    if not token or not re.fullmatch(r"[a-zA-Z0-9.-]+", host):
        raise ValueError("Check TWILIO_AUTH_TOKEN and PUBLIC_HOST (hostname only).")
validator = RequestValidator(token)
url = f"https://{host}/voice"
socket = f"wss://{host}/relay"
welcome = ("Hello! Welcome to EchoDesk. I'm Echo, your virtual IT assistant. Use fictional details only. "
           "Please skip passwords and codes. How can I help you today?")


@app.post("/voice")
async def voice(req: Request):
    sig = req.headers.get("x-twilio-signature", "")
    if not sig or not validator.validate(url, await req.form(), sig):
        raise HTTPException(403)
    root = ET.Element("Response")
    ET.SubElement(ET.SubElement(root, "Connect"), "ConversationRelay",
                  url=socket, welcomeGreeting=welcome, interruptible="speech")
    ET.SubElement(root, "Say").text = (
        "Any unconfirmed requests have been discarded. Thank you for contacting EchoDesk. "
        "Have a great day. Goodbye!")
    ET.SubElement(root, "Hangup")
    return Response(ET.tostring(root), media_type="application/xml")


def normalize(words):
    words = words.lower().strip(" .,!?").replace("’", "'")
    if words in ("yep", "yeah", "yes, please", "yes please"):
        return "yes"
    if words in ("it's just me", "only me", "just myself"):
        return "just me"
    if words in ("it's my whole team", "the entire team", "everyone on my team"):
        return "my team"
    # Parse complete number phrases in dialogue.duration, including twenty five.
    return words


@app.websocket("/relay")
async def relay(ws: WebSocket):
    sig = ws.headers.get("x-twilio-signature", "")
    if not sig or not any(validator.validate(u, {}, sig)
                          for u in (socket, f"https://{host}/relay")):
        await ws.close(code=1008)
        return
    await ws.accept()
    key = None
    try:
        async with asyncio.timeout(600):
            while True:
                msg = await ws.receive_json()
                kind = msg.get("type")
                if kind == "error":
                    break
                if kind == "setup" and key is None and msg.get("callSid"):
                    key = uuid.uuid5(uuid.NAMESPACE_URL, "echodesk:" + msg["callSid"])
                    dialogue.calls.setdefault(str(key), {"last":dialogue.time.monotonic()})["channel"] = (
                        "Phone simulation" if host == "demo.example" else "Twilio")
                if key and kind == "interrupt":
                    state = dialogue.calls.get(str(key), {})
                    if state.get("ready"):
                        state["interrupted"] = True
                    continue
                if not key or kind != "prompt" or not msg.get("last"):
                    continue
                words = normalize(msg.get("voicePrompt") or "")
                if not 0 < len(words) <= 350:
                    text = "Could you say that again in a short sentence?"
                else:
                    try:
                        result = await assistant.exchange(desk.Turn(session=key, message=words))
                        text = result["reply"].replace(" · ", ". ")
                        text = re.sub(r"INC-(\d+)", lambda m: "incident " + " ".join(m[1]), text)
                        if result["closed"]:
                            # Finish with TwiML Say after Connect so end cannot truncate the farewell.
                            await ws.send_json({"type":"end"})
                            return
                    except HTTPException:
                        text = "I couldn't complete that step. Please try again."
                await ws.send_json({"type":"text", "token":text, "last":True, "interruptible":True})
    except WebSocketDisconnect:
        return
    except TimeoutError:
        pass
    await ws.close()


if __name__ == "__main__":
    from .integration import exercise
    import sys
    exercise(sys.modules[__name__])
