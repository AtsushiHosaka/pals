#!/bin/bash
# Owner notifications from the CI host. Sourced after common.sh.
# Configure in ~/.config/pals-ci/notify.conf (not in the repository), one of:
#   NOTIFY_URL=https://ntfy.sh/<your-topic>        # HTTP POST of the message body (ntfy-compatible)
#   NOTIFY_CMD='osascript -e "display notification \"$(cat)\" with title \"pals-ci\""'   # message on stdin
# Without a configuration the message only goes to the watchdog log.
# The same message is sent at most once per NOTIFY_MIN_INTERVAL_S (default 6 hours).

notify_load() {
  NOTIFY_URL=""; NOTIFY_CMD=""; NOTIFY_MIN_INTERVAL_S=21600
  # shellcheck disable=SC1091
  [ -r "$PALS_CI_HOST_CONF/notify.conf" ] && . "$PALS_CI_HOST_CONF/notify.conf"
  return 0
}

# notify <message>: returns 0 when sent (or logged), 1 when suppressed as a repeat.
notify() {
  local msg="$1" key dir last now
  dir="$PALS_CI_HOST_STATE/notify"; mkdir -p "$dir"
  # Numbers (free GB, seconds) are left out of the key so a drifting value does not count as a new message.
  key="$(printf '%s' "$msg" | tr -d '0-9' | cksum | awk '{print $1}')"
  now="$(date +%s)"; last="$(cat "$dir/$key" 2>/dev/null || echo 0)"
  if [ "${NOTIFY_FORCE:-0}" != 1 ] && [ $((now - last)) -lt "${NOTIFY_MIN_INTERVAL_S:-21600}" ]; then return 1; fi
  echo "$now" > "$dir/$key"
  find "$dir" -type f -mtime +7 -delete 2>/dev/null
  msg="[pals-ci $(hostname -s)] $msg"
  local ok=1
  if [ -n "${NOTIFY_URL:-}" ]; then
    curl -fsS -m 15 -H 'Title: pals-ci' --data-binary "$msg" "$NOTIFY_URL" >/dev/null 2>&1 \
      || { log "notify: POST failed"; ok=0; }
  elif [ -n "${NOTIFY_CMD:-}" ]; then
    printf '%s\n' "$msg" | run_timeout 30 /bin/sh -c "$NOTIFY_CMD" >/dev/null 2>&1 || { log "notify: command failed"; ok=0; }
  fi
  # A failed delivery is tried again after 15 minutes instead of the full interval.
  [ "$ok" = 1 ] || echo $((now - ${NOTIFY_MIN_INTERVAL_S:-21600} + 900)) > "$dir/$key"
  log "NOTIFY $msg"
  return 0
}

# After a recovery, a problem that comes back is news again: forget what was sent.
notify_reset() { rm -f "$PALS_CI_HOST_STATE/notify/"* 2>/dev/null; return 0; }
