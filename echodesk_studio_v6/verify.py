"""Offline regression suite for the demo."""
import asyncio, tempfile, uuid
from pathlib import Path
from unittest.mock import patch
from . import storage, assistant, dialogue, app
from .playbooks import BOOK
from fastapi import HTTPException

async def run():
    with tempfile.TemporaryDirectory() as tmp, patch.object(storage,'DB',Path(tmp)/'test.db'), patch.object(storage.httpx.AsyncClient,'post',side_effect=storage.httpx.ConnectError('offline')):
        key=uuid.uuid4()
        async def ask(msg):
            return (await assistant.turn(storage.Turn(session=key,message=msg)))['reply']
        for name in BOOK:
            answer=await ask(name+' broken just me ten minutes ago')
            assert 'Did that fix' in answer,(name,answer)
            assert 'No report' in await ask('yes')
            assert not storage.DB.exists()
            await ask('yes')
        assert 'Did that fix' in await ask('My printer queue is stuck just me ten minutes ago')
        assert 'confirm report' in await ask('no')
        assert 'confirm report' in await ask('yes')
        assert not storage.DB.exists()
        assert 'INC-1001' in await ask('confirm report')
        assert 'INC-' not in await ask('confirm report')
        one=app.incidents()[0]
        assert one['reports'][0]['attempt']==BOOK['Printer'][2] and one['target']==14400
        app.review(1001,app.Update(status='Resolved',count=1,revision=0))
        assert 'confirm report' in await ask('Printer broken for my team 5 minutes ago')
        assert 'INC-1001' in await ask('confirm report')
        two=app.incidents()[0]
        assert two['status']=='Open' and two['hypothesis'] and two['target']==3600
        assert two['due']==two['reports'][-1]['created']+3600
        try:app.review(1001,app.Update(status='Resolved',count=1,revision=1))
        except HTTPException as exc:assert exc.status_code==409
        else:raise AssertionError("Stale update accepted")
        assert 'Goodbye' in await ask('no thanks')
        print('PASS · six services, no-ticket fixes, consent, escalation, SLA, reopen, stale changes and farewell')

if __name__=='__main__':
    asyncio.run(run())
