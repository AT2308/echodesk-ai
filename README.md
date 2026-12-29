# EchoDesk AI
### Voice-driven IT incident intelligence

![Operations with fictional reports](docs/operations.png)

A VPN failure may affect one laptop or an entire team. Echo asks who is affected and when the problem began, offers a troubleshooting step for an individual, and asks for explicit consent before filing. Multiple reports for the same service within 15 minutes link to one incident for review.

**Twilio Voice AI Hackathon · Track 1**
Local development build. Dashboard screenshots use fictional sample data. The automated phone tests simulate ConversationRelay events. Live call validation and hosted judge access are pending.

## How it works

```mermaid
flowchart TD
  A[Telephone] --> B[Twilio Programmable Voice]
  B -->|Signed POST| C[FastAPI voice webhook]
  C -->|TwiML| D[ConversationRelay]
  D <-->|Secure WebSocket| E[Phone adapter]
  E <--> F[Dialogue and confirmation]
  G[Browser simulator] <--> F
  F <-->|Local inference| H[Ollama and Qwen]
  F -->|Confirmed report| I[(SQLite)]
  I <--> J[Operations dashboard]
```

Qwen classifies the service, selects from two predefined checks per service and can phrase follow-up questions. The application controls confirmation, storage and priority. Keywords and fixed prompts handle model timeouts. Supported services include VPN, email, Wi-Fi, printers, Teams and sign-in.

## Start locally

Use Python 3.11 or newer. Run the following from the repository root on macOS or Linux.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m echodesk_studio_v5.verify
python -m echodesk_studio_v5.phone
```

Both tests use temporary databases. To test the AI path, start Ollama locally with the model installed and run the following.

```bash
ollama pull qwen3.5:4b
python -m echodesk_studio_v5.check
python -m uvicorn echodesk_studio_v5.app:app --host 127.0.0.1 --port 8012
```

Open [Employee support](http://127.0.0.1:8012/) and [Operations](http://127.0.0.1:8012/operations). Use the private terminal code for Operations. It changes after restarting the server. Use fictional details only. Browser speech may be processed online. Type replies if microphone access is unavailable.

## Two-minute walkthrough

1. Report “My printer is stuck, just for me, ten minutes ago.” Answer yes when asked if the check worked. The report count stays unchanged.
2. Report “My entire team lost VPN access twenty-five minutes ago.” Correct the start time to twelve minutes, then say “repeat that.” Review the summary before saying “confirm report.”
3. Say “no thanks.” Look up the incident in Operations. Check the channel, onset, priority and suggested cause. Mark it resolved.
4. Report another VPN problem within 15 minutes and confirm. Verify the same incident reopens with two reports.

## Telephone integration

With Twilio ConversationRelay access enabled, use a public HTTPS tunnel supporting WebSockets to local port 8003 only. Keep the browser server and Ollama private. In a separate activated terminal run the following.

```bash
python -m echodesk_studio_v5.live
```

Enter the public tunnel hostname. Supply the Twilio Auth Token only at the hidden prompt or through the process environment. Set the incoming voice webhook on your number to HTTP POST using the printed URL. Call the number and repeat the walkthrough. Verify that the channel reads Twilio. Check that the farewell finishes before disconnection. Stop the development tunnel after testing. Never commit secrets or include them in recordings.

## Operating limits

SQLite stores demo reports in `~/.echodesk/demo.sqlite3`, shared with earlier local builds. Live dialogue state is in memory. Run one worker for each server. A service match does not establish a shared root cause or unique callers. Suggested causes require human investigation. Priority and target rules appear below. Reopening preserves the original start time.

The local access code is intended for development. Public release requires separate hosted access controls and verified judge access.

## V5 incident intelligence

These are proposed demo policies. Times run continuously from the first saved report. The first matching row applies. Earlier reports default to normal urgency.

| Level | Evidence | Resolution target |
|---|---|---|
| P1 | Team impact and urgent work on the same incident, or any three reports within 15 minutes | 30 min |
| P2 | Team impact, urgent individual issue or multiple reports | 1 h |
| P3 | Individual issue with ordinary or unspecified urgency | 4 h |
| P4 | Individual low urgency issue | 8 h |

Say “blocked” or “cannot work” for urgent work, or “can wait” for low urgency. Echo reads back those signals before confirmation. Urgency is inferred from phrases and can be corrected during review. A P1 flag requests human verification. A single caller can generate several reports.

Open an incident and select Generate handover. The server sends structured facts and eligible troubleshooting steps to the local model. Qwen drafts a sentence and selects a next step from the list. The operator should verify its claims. The app labels the deterministic fallback if the model fails or returns an unusable response. No suggested action runs automatically.

The selected period includes incidents with at least one report in the window. The bar chart switches between reports and first reports of new incidents. MTTR averages elapsed time from first report to latest resolution across currently resolved incidents in that cohort. Compliance is the proportion resolved by their current deadline. A dash means there are no eligible resolutions. Queue filters do not change these overall totals. A priority increase can shorten the deadline retroactively.

## Before judging

See the [architecture diagram](docs/architecture.png). EchoDesk uses the [MIT license](LICENSE). Keep test screenshots labeled. Never publish terminal codes, environment files, account identifiers, logs or local database files.

## Reading the dashboard

The Browser label identifies a local simulation. Twilio identifies reports arriving through the live phone adapter. An active major signal means a candidate for review. SLA compliance only counts resolved incidents. Open overdue incidents appear separately. For example, one resolution within target and six open overdue cases show 100% for the one resolution.

The handover implementation includes structured JSON validation, one retry for malformed responses and diagnostic output in the local check.

## Browser voice and handovers

The browser pauses microphone use when the employee tab is hidden. Resume manually by default. To replay the last response and reactivate voice on returning to this tab, enable the option in Voice settings. Browser permissions still apply.

Active SLA breaches opens the overdue queue. Resolved SLA compliance uses only resolved incidents. The handover includes the latest reported onset, the current deadline or resolution time and a copy button. Operator checklist items come from the service playbook and should be verified before action.
