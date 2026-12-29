"""Local ConversationRelay protocol and Operations integration check."""
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from . import app as studio, storage, dialogue


def exercise(phone):
    assert phone.host == "demo.example"
    with TemporaryDirectory() as tmp, patch.object(storage,"DB",Path(tmp)/"lab.db"), \
            patch.object(dialogue,"calls",{}), patch.object(storage.httpx.AsyncClient,"post",
            side_effect=storage.httpx.ConnectError("offline")), TestClient(phone.app) as voice, \
            patch.object(studio, "tokens", {}):
        ops=TestClient(studio.app,base_url="http://127.0.0.1")
        assert ops.get("/incidents").status_code==401
        assert ops.post("/login",json={"code":studio.code}).is_success
        def rows():
            response=ops.get("/incidents")
            response.raise_for_status()
            return response.json()

        def signed(url, params):
            return {"X-Twilio-Signature":phone.validator.compute_signature(url,params)}
        assert voice.post("/voice").status_code==403
        try:
            with voice.websocket_connect("/relay"):
                raise AssertionError("Unsigned connection accepted")
        except WebSocketDisconnect:
            pass
        params={"CallSid":"CA123"}
        res=voice.post("/voice",data=params,headers=signed(phone.url,params))
        xml=ET.fromstring(res.content)
        relay=xml.find("Connect/ConversationRelay")
        assert relay.get("url")==phone.socket and "Welcome" in relay.get("welcomeGreeting")
        assert [v.tag for v in xml]==["Connect","Say","Hangup"] and "Goodbye" in xml.findtext("Say")
        print("PASS · signed webhook, greeting, rejection of unsigned requests")

        def call():
            ws=voice.websocket_connect("/relay",headers=signed(phone.socket,{}))
            return ws

        def prompt(ws,words):
            ws.send_json({"type":"prompt","voicePrompt":words,"last":True})
            msg=ws.receive_json()
            if msg["type"]=="end":
                return "END"
            assert msg["type"]=="text" and msg["last"]
            return msg["token"]

        with call() as ws:
            ws.send_json({"type":"setup","callSid":"CA1"})
            ws.send_json({"type":"prompt","voicePrompt":"email","last":False})
            assert "Did that fix" in prompt(ws,"My VPN failed just for me twenty five minutes ago")
            original=prompt(ws,"no")
            assert "confirm report" in original and "25 minutes" in original
            ws.send_json({"type":"interrupt","utteranceUntilInterrupt":"So the VPN"})
            assert original==prompt(ws,"confirm report") and rows()==[]
            corrected=prompt(ws,"Actually it started twelve minutes ago.")
            assert "12 minutes" in corrected and corrected==prompt(ws,"repeat that")
            print("PASS · interrupted summary, corrected start time and safe replay")
            assert "confirm report" in prompt(ws,"yes") and rows()==[]
            assert "anything else" in prompt(ws,"confirm report")
            assert "END"==prompt(ws,"no thanks")
        row,=rows()
        report,=row["reports"]
        assert report["minutes"]==12 and report["attempt"] and report["channel"]=="Phone simulation"
        assert row["id"]=="INC-1001" and row["priority"]=="P3"
        print("PASS · failed check, explicit consent, one phone report visible in Operations")
        assert ops.post("/incidents/1001",json={"status":"Resolved","count":1,"revision":0}).is_success
        with call() as ws:
            ws.send_json({"type":"setup","callSid":"CA2"})
            assert "confirm report" in prompt(ws,"My team lost VPN ten minutes ago")
            assert "linked" in prompt(ws,"confirm report")
            assert "Did that fix" in prompt(ws,"Printer failed just for me")
            assert "No report" in prompt(ws,"yes")
            assert "END"==prompt(ws,"no")
        with call() as ws:
            ws.send_json({"type":"setup","callSid":"CA3"})
            assert "confirm report" in prompt(ws,"Email is down for my team ten minutes ago")
            assert prompt(ws,"cancel")=="END"
        row,=rows()
        assert len(row["reports"])==2 and row["status"]=="Open" and row["priority"]=="P2"
        assert row["history"][0]["status"]=="Resolved"
        assert row["target"]==3600 and row["hypothesis"]
        assert ops.post("/logout",json={}).is_success and ops.get("/incidents").status_code==401
        print("PASS · linked reports, reopen, high priority, SLA, self-service, cancel and call ending")
        ops.close()
        print("PASS · offline integration only. No real calls or changes to your database.")
