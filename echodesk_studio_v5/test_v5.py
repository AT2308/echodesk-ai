import unittest, uuid, tempfile, httpx
from pathlib import Path
from unittest.mock import patch
from . import storage, assistant, app, intelligence, dialogue
from .playbooks import signal, urgency

class Triage(unittest.IsolatedAsyncioTestCase):
    def test_matrix(self):
        for level,scope,stamps,expected in [
            ('Low','individual',[5],'P4'),('Normal','individual',[5],'P3'),
            ('Urgent','individual',[5],'P2'),('Normal','team',[5],'P2'),
            ('Urgent','team',[5],'P1'),('Normal','individual',[900,300,0],'P1'),
            ('Normal','individual',[901,300,0],'P2')]:
            r=dict(reports=[dict(urgency=level,scope=scope,created=t) for t in stamps],service='VPN')
            signal(r)
            self.assertEqual(r['priority'],expected)
        self.assertEqual(urgency('not urgent'),'Low')
    async def test_conversation(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(storage,'DB',Path(tmp)/'demo.db'),patch.object(dialogue,'calls',{}),patch.object(httpx.AsyncClient,'post',side_effect=httpx.ConnectError('offline')):
            key=uuid.uuid4()
            for msg in ['My whole team is blocked on VPN for ten minutes','confirm report']:
                answer=await assistant.exchange(storage.Turn(session=key,message=msg))
            row,=app.incidents()
            self.assertTrue(row['major'])
            self.assertEqual(row['target'],1800)
            self.assertEqual((await intelligence.brief(row))['source'],'Rule-based')
        for choice,source in [(1,'Qwen'),(100,'Rule-based')]:
            import json
            payload=json.dumps(dict(summary='VPN access is affected.',choice=choice))
            response=httpx.Response(200,request=httpx.Request('POST','http://localhost'),json={'message':{'content':payload}})
            with patch.object(httpx.AsyncClient,'post',return_value=response):
                result=await intelligence.brief(row)
                self.assertTrue(result['source'].startswith(source))
