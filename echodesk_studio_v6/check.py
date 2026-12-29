"""Check local integration without sending any network requests beyond loopback."""
import asyncio
import subprocess
import sys
import time
import httpx
from . import storage

async def model_test():
    start=time.monotonic()
    try:
        async with httpx.AsyncClient(trust_env=False,timeout=45) as client:
            result=await client.post("http://127.0.0.1:11434/api/chat",json={
                "model":storage.MODEL,"stream":False,"think":False,
                "messages":[{"role":"user","content":"Reply with OK."}],
                "options":{"num_predict":8}})
            if result.status_code==404:
                print("CHECK · Ollama could not find the model. Run ollama list and check for "+storage.MODEL)
                return False
            result.raise_for_status()
        print(f"Ollama warm-up · {time.monotonic()-start:.1f}s")
    except httpx.HTTPError:
        print("CHECK · Start the Ollama app and retry. Check ollama list for "+storage.MODEL)
        return False
    start=time.monotonic()
    service,source=await storage.classify("My VPN won't connect.")
    if service!="VPN" or source!=storage.MODEL:
        print("CHECK · Qwen classification did not pass. EchoDesk may be using its keyword fallback.")
        return False
    print(f"PASS · {source} classified VPN in {1000*(time.monotonic()-start):.0f} ms")
    from .intelligence import brief
    from .playbooks import signal
    sample=dict(service="VPN",status="Open",reports=[dict(scope="team",urgency="Urgent",created=0,attempt=None)])
    signal(sample)
    start=time.monotonic()
    draft=await brief(sample)
    if not draft["source"].startswith("Qwen"):
        print("CHECK · Handover fallback ·",draft.get("diagnostic","unknown"))
        return False
    print(f"PASS · Qwen action selection and record-based handover in {time.monotonic()-start:.2f}s")
    return True

if __name__=="__main__":
    for name in ("verify","phone"):
        subprocess.run([sys.executable,"-m",__package__+"."+name],check=True)
    subprocess.run([sys.executable,"-m","unittest",__package__+".test_v5",__package__+".test_v6",__package__+".test_handover"],check=True)
    if not asyncio.run(model_test()):
        sys.exit(1)
    print("PASS · Local checks complete. A real Twilio call is still required.")
