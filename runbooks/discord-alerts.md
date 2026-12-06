# Discord alerts (homelab)

## What it does
- Failure alert: chess-nightly and chess-db-backup post "FAILED: <unit>" via OnFailure=notify-failure@%N.
- Success ping: both post "OK: <unit>.service finished" via ExecStartPost (Type=oneshot, so it fires after the job).
- Not covered: a run that never happens (box off, timer missed, DNS down). Silence is the only signal.

## Where things live (reference copies in deploy/discord-alerts/)
- /usr/local/bin/notify-discord.sh (jq builds the JSON, curl -f posts it)
- /etc/homelab-notify.env (DISCORD_WEBHOOK="...", root:root, 600). NEVER commit.
- /etc/systemd/system/notify-failure@.service
- /etc/systemd/system/<unit>.service.d/discord.conf for chess-nightly and chess-db-backup

## Test
- Script: sudo /usr/local/bin/notify-discord.sh "test"
- Alert template: sudo systemctl start notify-failure@test-run.service
- Full chain: temporary unit with ExecStart=/bin/false and OnFailure=notify-failure@%N.service, then delete it.

## Rotate the webhook
1. Discord channel settings, Integrations, Webhooks: delete the old one, create a new one.
2. sudo nano /etc/homelab-notify.env and replace the URL.
3. Re-run the script test. No unit changes needed.
History: the first webhook was exposed in a terminal paste on 2026-12-06 and was rotated.

## Troubleshooting
- No "OK" by mid-morning: systemctl status chess-nightly.timer, then chess-nightly.service.
- Alert ran but nothing in Discord: check channel/server, then curl for 401/404 (bad URL) or 429 (rate limit).
- journalctl as xlt shows "No entries": use sudo.

## Open items
- Missing-run heartbeat (daily check reporting yes/no on last night's run).
- nightly.sh has no verified set -e, so "OK" means exit 0, not that every step succeeded.
