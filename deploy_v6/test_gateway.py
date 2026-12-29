import os
from unittest.mock import patch
from fastapi.testclient import TestClient
with patch.dict(os.environ, PUBLIC_HOST="voice.example.org", TWILIO_AUTH_TOKEN="offline-test", DEMO_NUMBER="+12025550123"):
    from .gateway import app
with TestClient(app) as client:
    page = client.get("/")
    assert page.status_code == 200 and 'href="tel:+12025550123"' in page.text
    assert "offline-test" not in page.text
    assert client.get("/healthz").json() == {"gateway":"up"}
    assert client.post("/voice").status_code == 403
    for route in ("/operations","/incidents","/docs","/openapi.json","/login","/turn","/activity"):
        assert client.get(route).status_code == client.post(route,json={}).status_code == 404
print("PASS · dial link, liveness, unsigned request rejection and private routes absent")
