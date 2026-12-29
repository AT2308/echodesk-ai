# EchoDesk AI V6 • Local evaluation

This update is designed to sit alongside the existing MIT-licensed V5 checkout. Use Python 3.11+ and the existing requirements.txt and Ollama qwen3.5:4b. No new dependencies. Use fictional reports only. The judge gateway stays separate. Your V5 code, deploy folder and database remain intact.

## Run from the repository root

```bash
source .venv/bin/activate
python -m deploy_v6.test_gateway
python -m echodesk_studio_v6.check
python -m uvicorn echodesk_studio_v6.app:app --host 127.0.0.1 --port 8016
```

Open http://127.0.0.1:8016/ and http://127.0.0.1:8016/operations in separate tabs. Use the new private terminal code. Close the old tabs to avoid confusing versions. The clean V6 dashboard reads ~/.echodesk/v6.sqlite3. No V5 reports are imported. Do not copy the V5 database over it. To return to V5 stop this process and run the old V5 command on port 8012.

## Three-minute functional rehearsal

Use a fresh browser session for each call via Start over. Work within 15 minutes. The following assumes an empty V6 database.

1. “VPN timeout in Noida just for me ten minutes ago.” Answer “No” to the troubleshooting question. Say “Actually it started yesterday.” Check the summary and say “Confirm the report.” Say “No thanks.” Verify one P3 incident with the relative onset preserved.
2. Start over. Say “VPN is down.” Echo should mention a similar active report. Say “Timeout” and then “My team in Noida, ten minutes ago.” Confirm. Expect the original ID with two sessions and P2. Leave it open.
3. Start over. Say “VPN authentication failed for my team in Noida ten minutes ago.” Confirm. This should be a separate incident because the symptoms conflict.
4. Start over and report “VPN timeout for my team in Noida five minutes ago.” Confirm. Look for P1 on the first incident and inspect the evidence. A third report in the same session does not satisfy the three-session rule.
5. Open the first incident. Generate Technical handover. Check whether the next step says Qwen or Rule-based. Try Executive update and Employee advisory. Edit and copy either draft. Switching drafts discards edits. No email, chat or SMS is sent.
6. Start over. Say “My printer is jammed just for me.” Answer “Yes” after the suggested check. Expand Service desk activity. A self-service success should appear without a new ticket.

## How to interpret the results

- Matching uses service and a rolling 15-minute window, including resolved incidents eligible to reopen. Known conflicting symptoms split. Different known locations split unless the symptom matches on a non-local service. Wi-Fi and printer reports stay separate across known sites. Unknown details can lead to provisional links. Tied candidates create a separate incident. Incoming matches are hints, not confirmation of a shared outage.
- Symptom and location extraction uses a small English vocabulary. Supported location examples include Noida, Delhi, Mumbai, Bengaluru, London, remote and office. No location is required. “Yesterday” and “this morning” are relative to the report, without a fabricated clock time. Unsupported time corrections can be restated as minutes or “unknown.”
- Reporting sessions are call or browser session IDs. They do not identify people. A caller can start a second session. One urgent team report or three distinct sessions within 15 minutes triggers P1. Team impact, multiple sessions or urgency triggers P2. Normal and low individual cases use P3 and P4 respectively. A signal requires human verification.
- Mean time to flag measures first report to the first P1 or P2 signal for incidents in the selected cohort, including immediate signals. Linked reports count additional reports, not proven duplicate tickets. Service desk activity uses a separate rolling 24 hours across all services. Self-service is successful checks divided by successful checks plus saved reports. Mean turn measures processed dialogue time before telemetry storage, excluding speech transport and direct replays. Fallback is the proportion of conversation inference steps using rules, excluding technical handovers. Telemetry is best effort and stored locally. No automatic retention cleanup.
- Executive and employee text uses structured templates. The app builds the technical summary from incident records. Qwen selects a suggested action when available. All drafts need human review. Never share real credentials. Browser speech may use online processing.

## Release boundary

The test gateway is an offline simulation. Before hosting, check deploy_v6/README.md. Use deploy_v6.gateway and echodesk_studio_v6 together. The service unit filenames are the same as V5, so use an isolated host or back up existing configuration. Verify signed requests, actual audio, recognition, caller interruption, farewell, external access and incident linkage on real Twilio calls before submission. Do not publish secrets, operations codes, logs or databases. Update the root README and screenshots after accepting the release.
