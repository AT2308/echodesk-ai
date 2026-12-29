import json
import unittest
from unittest.mock import patch
import httpx
from .intelligence import brief
from .playbooks import BOOK,signal

class Handover(unittest.IsolatedAsyncioTestCase):
    async def test_inc1001(self):
        row=dict(id="INC-1001",service="VPN",status="Open",site=["Noida"],symptom=["Timeout"],
                 strength="Matching symptom",reports=[
                     dict(site="Noida" if t!=125 else None,created=t,scope=("team" if t else "individual"),urgency="Normal",
                          attempt=None if t else BOOK["VPN"][1]) for t in [300,125,0]])
        signal(row)
        self.assertEqual(row["priority"],"P1")
        for payload,ok in [
            (dict(choice=1),True),
            (dict(choice=2,summary="Three users in Noida due to session issues"),True),
            (dict(choice=3),True),(dict(choice=999),False),(dict(choice=True),False),({},False)]:
            r=httpx.Response(200,request=httpx.Request("POST","http://localhost"),
                json={"message":{"content":json.dumps(payload)}})
            with self.subTest(payload=payload),patch.object(httpx.AsyncClient,"post",return_value=r):
                result=await brief(row)
                self.assertEqual(result["source"].startswith("Qwen"),ok)
                self.assertIn("3 reports across 3 sessions",result["summary"])
                self.assertIn("Noida appears in 2 of 3 reports",result["summary"])
                self.assertNotIn("users",result["summary"])
                self.assertNotIn("session issues",result["summary"])
                self.assertNotIn("your",result["recommendation"])
