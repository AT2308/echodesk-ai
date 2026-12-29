"""Public judge entry point. Never mount the local browser app here."""
import os
import re
from pathlib import Path
from fastapi.responses import HTMLResponse
from echodesk_studio_v5.phone import app, host

number = os.environ["DEMO_NUMBER"]
if not re.fullmatch(r"\+[1-9][0-9]{7,14}", number):
    raise ValueError("Use international format for DEMO_NUMBER")
if not re.fullmatch(r"(?:[a-z0-9-]+\.)+[a-z]{2,}", host) or host.endswith(".example"):
    raise ValueError("Set PUBLIC_HOST to the real public hostname")
page = Path(__file__).with_name("judge.html").read_text().replace("{{NUMBER}}", number)

@app.get("/", response_class=HTMLResponse)
async def index():
    return HTMLResponse(page, headers={
        "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'",
        "Referrer-Policy": "no-referrer", "Cache-Control": "no-store",
        "X-Robots-Tag": "noindex, nofollow"})

@app.get("/healthz")
async def health():
    return {"gateway":"up"}
