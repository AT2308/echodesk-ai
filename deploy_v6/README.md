# EchoDesk V6 • hosted demo runbook

This is an optional single-host deployment for a hackathon using fictional data. It adds a public dial-in page, uses the existing signed phone adapter. The page opens a phone dialer. It does not originate an outbound call. Use a dedicated demo number you are willing to publish. Verify access for external callers and usage costs first.

## Local rehearsal on the Mac

Copy only this deploy_v6 directory to the repository root, next to echodesk_studio_v6. With the existing virtual environment activated, run the following from the root.

```bash
python -m deploy_v6.test_gateway && python -m echodesk_studio_v6.check
```

For a private preview only, use the following command. The fictional phone number is for display only.

```bash
PUBLIC_HOST=voice.example.org DEMO_NUMBER=+12025550123 TWILIO_AUTH_TOKEN=offline-test python -m uvicorn deploy_v6.gateway:app --host 127.0.0.1 --port 8013
```

Open http://127.0.0.1:8013/ and check the text and accordions. Stop with Ctrl+C. Keep the submission drafts outside the repository. After reviewing the new files, include deploy_v6 in the public source before judging.

```bash
git add deploy_v6/*.py deploy_v6/*.service deploy_v6/judge.html deploy_v6/Caddyfile deploy_v6/README.md
git diff --cached --stat
```

Review staged content and Git identity before committing. Never add the server environment file.

## Later • first installation on a dedicated Linux server

Assumptions: a fresh Linux VM with systemd, Git, Python 3.12 with venv, Caddy 2, curl, SSH and Ollama already installed. Use a machine that passes the model timing checks below. Set DNS to this server. Permit public 80/443, restrict SSH to admin access and block direct external access to 8003, 8012 and 11434. Use the same hostname for DNS, Caddy, PUBLIC_HOST and Twilio. Keep Ollama on loopback. This plan creates a fresh demo database. It does not upload a Mac database.

After the deploy_v6 folder has been pushed to main, run on the server as an administrator with sudo. Use a fresh /opt/echodesk. Review the checkout before installation.

```bash
sudo useradd --system --user-group --home-dir /var/lib/echodesk --create-home --shell /usr/sbin/nologin echodesk
sudo git clone https://github.com/AT2308/echodesk-ai.git /opt/echodesk
cd /opt/echodesk
sudo git rev-parse HEAD
ls deploy_v6
sudo python3 -m venv .venv
sudo .venv/bin/python -m pip install -r requirements.txt
sudo .venv/bin/python -m pip check
ollama pull qwen3.5:4b
sudo -Hu echodesk .venv/bin/python -m deploy_v6.test_gateway
sudo -Hu echodesk .venv/bin/python -m echodesk_studio_v6.check
```

Stop on any failed check. Record the tested commit and installed dependency versions. Check Qwen classification and handover output on this host. A local Mac timing result does not establish server latency.

Create a private file outside Git. Use sudoedit to enter the values locally on the server. Do not paste secrets into chat, commands, logs or the demo.

```bash
sudo install -d -m 700 /etc/echodesk
sudo touch /etc/echodesk/voice.env
sudo chmod 600 /etc/echodesk/voice.env
sudoedit /etc/echodesk/voice.env
```

Replace all three sample values. Use a hostname without scheme, port or path.

```text
PUBLIC_HOST=voice.example.org
DEMO_NUMBER=+12025550123
TWILIO_AUTH_TOKEN=REPLACE_WITH_ACCOUNT_AUTH_TOKEN
```

Install the services. Only the phone service reads voice.env. Both services share /var/lib/echodesk/.echodesk/v6.sqlite3. Keep one worker per service. In-progress calls and login sessions are in memory.

```bash
sudo install -m 644 deploy_v6/*.service /etc/systemd/system/
sudo systemd-analyze verify /etc/systemd/system/echodesk-{voice,ops}.service
sudo systemctl daemon-reload
sudo systemctl enable --now echodesk-voice echodesk-ops
sudo systemctl is-active echodesk-voice echodesk-ops
curl -fsS http://127.0.0.1:8003/healthz
```

On this dedicated host, back up the default Caddyfile once. Replace voice.example.org in the installed copy. On a shared server merge only the site block with the existing configuration.

```bash
sudo cp -n /etc/caddy/Caddyfile /etc/caddy/Caddyfile.before-echodesk
sudo install -m 644 deploy_v6/Caddyfile /etc/caddy/Caddyfile
sudoedit /etc/caddy/Caddyfile
sudo caddy validate --config /etc/caddy/Caddyfile && sudo systemctl reload-or-restart caddy
```

From the Mac, substitute your admin SSH login. If port 8012 is occupied locally, use 18012 as below. Keep this session open.

```bash
ssh -N -L 127.0.0.1:18012:127.0.0.1:8012 admin@voice.example.org
```

Open http://127.0.0.1:18012/operations. Retrieve the latest private code on the server using sudo journalctl -u echodesk-ops -n 20. Restrict journal access. Do not share the code. Verify the dashboard asks for sign-in.

## Go-live gates

1. From an external connection test the real HTTPS domain. GET / should show the correct dedicated number. GET /healthz should return 200. POST /voice without a signature must return 403. GET /operations and /incidents must return 404. Liveness alone proves only the gateway responds.
2. Enable ConversationRelay access and complete any required onboarding in Twilio. Configure the dedicated voice number's incoming webhook to HTTP POST https://YOUR_HOST/voice. TwiML supplies wss://YOUR_HOST/relay automatically. Do not disable signature checks to troubleshoot. Check the external hostname, scheme, exact path and proxy handling first.
3. Call from a phone outside the account's verified test list where permitted. Verify greeting, turn-taking, interruption, correction, replay, explicit consent, spoken incident number and full farewell. Confirm channel Twilio in Operations. Resolve it, call again within 15 minutes and verify reopening, report count and priority. Cancel a separate report and verify no write. Generate and inspect an actual Qwen handover.
4. Record first and warm response times over several calls, verify the ten-minute session limit is acceptable, check a second concurrent call, and test restarts before recording. Confirm reports persist and that the changed Operations code works. If calls stall or fall back frequently, improve server inference capacity before submission.
5. Monitor uptime, usage and costs, disk, model availability and failed calls. Keep the number and app available through judging. This is a shared demo with rule-based correlation by service, symptom, location and time. Before real enterprise use add tenant isolation, identity, abuse controls, retention policy, auditing and load testing.
6. Before the deadline update the repository's local-build status only after live validation. Check public links in a signed-out browser, save the submission commit ID and freeze the linked materials at deadline.

## Rollback before submission

Record the prior number webhook and server configuration before changing them. Restore the prior webhook first. Stop both services after calls drain. Back up the complete state directory while stopped to a private location. Restore the previous tested release and matching configuration, or restore Caddyfile.before-echodesk on a first install. Validate Caddy before reloading. Recheck the previous service. Never roll back by deleting the incident database.

[Twilio ConversationRelay](https://www.twilio.com/docs/voice/twiml/connect/conversationrelay) · [Caddy reverse proxy](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy) · [Hackathon rules](https://twilio.devpost.com/rules)
