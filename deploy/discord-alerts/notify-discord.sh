#!/usr/bin/env bash
set -a; source /etc/homelab-notify.env; set +a
msg="$(hostname): $*"
curl -fsS --max-time 10 --retry 3 \
  -H 'Content-Type: application/json' \
  -d "$(jq -n --arg c "$msg" '{content:$c}')" \
  "$DISCORD_WEBHOOK" >/dev/null
