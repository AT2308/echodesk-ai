"""EchoDesk local service check. Run with python -m uvicorn main:app --reload."""
from time import perf_counter

import httpx
from fastapi import FastAPI, HTTPException

app = FastAPI(title="EchoDesk AI", version="0.2.0")
MODEL = "qwen3.5:4b"
HOST = "http://127.0.0.1:11434"
SAMPLE = "My VPN won't connect."


async def ollama(path, payload=None):
    try:
        async with httpx.AsyncClient(base_url=HOST, trust_env=False,
                                     timeout=120 if payload else 5) as client:
            if payload:
                res = await client.post(path, json=payload)
            else:
                res = await client.get(path)
            if res.status_code == 404 and payload:
                raise HTTPException(503, f"Check 'ollama list' for {MODEL}.")
            res.raise_for_status()
            data = res.json()
            if isinstance(data, dict):
                return data
    except httpx.TimeoutException:
        raise HTTPException(504, "Ollama timed out. Retry once the model loads.")
    except httpx.ConnectError:
        raise HTTPException(503, "Open Ollama on your Mac, then retry.")
    except (httpx.HTTPError, ValueError):
        raise HTTPException(502, "Ollama request failed. Check the local Ollama logs.")
    raise HTTPException(502, "Unexpected Ollama response.")


@app.get("/")
async def home():
    return {"app": "EchoDesk AI", "status": "running", "health": "/health",
            "local_model_test": "/ai/test", "docs": "/docs"}


@app.get("/health")
async def health():
    """Check model availability without running inference."""
    models = (await ollama("/api/tags")).get("models") or []
    if not any(isinstance(m, dict) and MODEL in (m.get("name"), m.get("model"))
               for m in models):
        raise HTTPException(503, f"Model missing. Check 'ollama list' for {MODEL}.")
    return {"status": "ok", "ollama": "reachable", "model": MODEL}


@app.get("/ai/test")
async def test_ai():
    """Run one fictional support request locally. No ticket is created."""
    start = perf_counter()
    data = await ollama("/api/chat", {
        "model": MODEL, "stream": False, "think": False,
        "options": {"temperature": 0, "num_predict": 80},
        "messages": [
            {"role": "system", "content": "You are EchoDesk. Ask one short question "
             "in English to find out whether only the caller or their team is affected. "
             "Do not ask for credentials or claim to have taken any action."},
            {"role": "user", "content": SAMPLE},
        ],
    })
    message = data.get("message")
    reply = message.get("content") if isinstance(message, dict) else None
    if not isinstance(reply, str) or not reply.strip():
        raise HTTPException(502, "Ollama returned no text. Check the model in Ollama.")
    return {"model": MODEL, "caller": SAMPLE, "reply": reply.strip(),
            "elapsed_ms": round((perf_counter() - start) * 1000)}
