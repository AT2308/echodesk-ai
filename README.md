# EchoDesk AI · Voice-driven IT incident intelligence

**Three reporting sessions. One VPN incident. A priority change the operator can explain.**

EchoDesk helps employees report IT issues by phone, even when the support portal is out of reach. Echo asks who is affected, offers a check for individual problems and reads back the details. The caller can correct, replay or cancel before explicitly saving.

![Operations dashboard showing a P1 candidate from three fictional sessions](docs/operations.png)

Twilio Voice AI Hackathon · Track 1 · V6.2 candidate. Screenshots show fictional browser sessions. The phone flow has offline protocol tests. A real call and hosted judge access are pending.

## Run locally

Use Python 3.11+ and Ollama with qwen3.5:4b. Run from the repository root in a Mac or Linux terminal.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
ollama pull qwen3.5:4b
python -m deploy_v6.test_gateway
python -m echodesk_studio_v6.check
python -m uvicorn echodesk_studio_v6.app:app --host 127.0.0.1 --port 8016
```

Open [Employee support](http://127.0.0.1:8016/) and [Operations](http://127.0.0.1:8016/operations). Sign in privately with the code printed on server startup. Use fictional details. Browser speech may be processed online. Keep the dashboard, Ollama and ~/.echodesk/v6.sqlite3 private.

[Employee screen](docs/employee.png) · [Incident review](docs/review.png) · [Rehearsal and metric definitions](V6-Guide.md)

## How a call becomes a review

![Telephone and browser architecture](docs/architecture.png)

Twilio Programmable Voice calls POST /voice. EchoDesk validates the signature and returns TwiML connecting ConversationRelay to /relay over WSS. The phone adapter validates the handshake, accepts final prompts, handles interruptions and returns text for speech. The browser simulator uses the same dialogue engine. Run one worker per process because conversation state is in memory.

Qwen assists with classification, follow-up questions, troubleshooting and selecting a technical next step. Application code enforces consent, writes to SQLite, calculates priority and constructs the factual handover. Rules provide a labeled fallback. Executive updates and employee advisories are editable templates. No draft is automatically sent.

| Priority | Demo trigger | Target from first report |
|---|---|---|
| P1 | Three sessions within 15 minutes or one urgent team report | 30 minutes |
| P2 | Multiple sessions, team impact or urgent work | 1 hour |
| P3 | Normal individual impact | 4 hours |
| P4 | Low urgency individual impact | 8 hours |

Reports are grouped by recent service, known symptom and location evidence. Different symptoms can split incidents. A match can reopen a resolved incident. Repeat callers can create new sessions. A P1 candidate requires human verification, and its target is not a promise of recovery.

## Phone testing

Follow the [gateway and hosting guide](deploy_v6/README.md). For a temporary local phone test, run `python -m echodesk_studio_v6.live` with an HTTPS/WSS tunnel to port 8003 only. Configure the inbound number to POST to the printed webhook. Never publish tokens or terminal codes. Confirm the Twilio channel, correction, replay, cancellation, linked reports and farewell over a real call.

[MIT license](LICENSE)
