import tempfile,unittest,uuid,httpx
from pathlib import Path
from unittest.mock import patch
from . import storage,assistant,app,dialogue

class Cases(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp=self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(storage,'DB',Path(tmp)/'test.db'))
        self.enterContext(patch.object(dialogue,'calls',{}))
        self.enterContext(patch.object(httpx.AsyncClient,'post',side_effect=httpx.ConnectError("offline")))
        self.k=uuid.uuid4()

    async def say(self,text):
        return (await assistant.exchange(storage.Turn(session=self.k,message=text)))['reply']

    async def report(self,text="VPN timeout for my team in Noida ten minutes ago"):
        answer=await self.say(text)
        self.assertIn("confirm report",answer)
        self.assertIn("INC-",await self.say("confirm the report"))
        return answer

    async def test_burst(self):
        for _ in range(3): await self.report()
        r,=app.incidents()
        self.assertEqual((r['priority'],r['sessions']),('P2',1))
        self.assertNotIn('origin',r['reports'][0])
        for i in range(2):
            self.k=uuid.uuid4()
            self.assertIn('similar report',await self.report())
        r,=app.incidents()
        self.assertEqual((r['priority'],r['sessions']),('P1',3))
        self.assertEqual(app.activity()['saved'],5)

    async def test_split(self):
        await self.report()
        self.k=uuid.uuid4()
        await self.report("VPN authentication failed for my team in Noida ten minutes ago")
        self.assertEqual(len(app.incidents()),2)
        await self.report("VPN down for my team ten minutes ago")
        self.assertEqual(len(app.incidents()),3)

    async def test_site(self):
        for city in ('Noida','London'):
            await self.report('Wi-Fi down for my team in '+city+' ten minutes ago')
        self.assertEqual(len(app.incidents()),2)

    async def test_dates(self):
        await self.say("VPN down for just me and two colleagues ten minutes ago")
        self.assertIn("yesterday",await self.say("Actually it started yesterday"))
        self.assertIn("missed",await self.say("Actually it started last Tuesday"))
        await self.say("confirm report")
        self.assertEqual(app.incidents(),[])
        await self.say("this morning")
        await self.say("please file the report")
        report=app.incidents()[0]['reports'][0]
        self.assertEqual((report["minutes"],report["period"],report["scope"]),(None,"this morning","team"))

    async def test_password(self):
        self.assertIn("private",await self.say("My password is example"))
        self.assertIn("Sign-in",await self.say("I forgot my password"))
        await self.say("just me")
        await self.say("yes")
        self.assertEqual(app.activity()['fixed'],1)
        self.assertEqual(app.incidents(),[])

    async def test_consent(self):
        await self.say("Email failed for my team ten minutes ago")
        dialogue.calls[str(self.k)]["interrupted"]=True
        await self.say("confirm the report")
        await self.say("yes please")
        self.assertEqual(app.incidents(),[])
        await self.say("confirm the report")
        self.assertEqual(len(app.incidents()),1)

    async def test_probe(self):
        await self.report()
        self.k=uuid.uuid4()
        self.assertIn('authentication error',await self.say('VPN is down'))
        await self.say('authentication error')
        await self.say('my team, ten minutes ago')
        await self.say('confirm report')
        self.assertEqual(len(app.incidents()),2)

    async def test_unknown_correction(self):
        await self.say('VPN is down for my team ten minutes ago')
        await self.say('Friday afternoon')
        await self.say('confirm report')
        self.assertEqual(app.incidents(),[])
