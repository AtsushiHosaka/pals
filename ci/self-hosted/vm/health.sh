#!/usr/bin/env bash
# Health of one CI machine (run as root). Prints one line per finding:
#   OK <what>          healthy
#   FIXED <what>       was broken and has been repaired (only with --fix)
#   FAIL <what>        broken and not repaired here (the host watchdog notifies the owner)
# Exit status: 0 when nothing is FAIL, 1 otherwise.
#
# usage: health.sh [--fix] [--host-epoch SECONDS]
#   --host-epoch  the host's clock (date +%s), passed by the watchdog. Without it the clock is only compared
#                 coarsely with the Date header of https://api.github.com.
#   WARN lines are informational and do not change the exit status.
set -u
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib.sh
. "$here/lib.sh"
pc_load_conf
fix=0; host_epoch=""
while [ $# -gt 0 ]; do
  case "$1" in
    --fix) fix=1 ;;
    --host-epoch) host_epoch="${2:-}"; shift ;;
    -h|--help) sed -n '2,11p' "$0"; exit 0 ;;
    *) echo "health.sh: unknown argument $1" >&2; exit 2 ;;
  esac
  shift
done
fails=0
ok() { echo "OK $*"; }
fixed() { echo "FIXED $*"; pc_log health "fixed: $*"; }
fail() { echo "FAIL $*"; fails=$((fails + 1)); pc_log health "fail: $*"; }
state="$PALS_CI_STATE_DIR/health"
mkdir -p "$state" 2>/dev/null || true

# may_restart <key>: throttles repairs of the same thing to once per RESTART_MIN_INTERVAL_S.
may_restart() {
  local f="$state/$1.restarted" last now
  now="$(pc_now)"; last="$(cat "$f" 2>/dev/null || echo 0)"
  [ $((now - last)) -ge "$RESTART_MIN_INTERVAL_S" ] || return 1
  echo "$now" > "$f"
}

# 1. clock -------------------------------------------------------------------------------------
# OrbStack machines share the VM's kernel clock and cannot set it (tried 2026-12-05: `date -s` as root in a machine
# has no effect), so this only measures. The host watchdog repairs drift through OrbStack's own docker engine.
# Without --host-epoch the reference is the Date header of api.github.com, which was seen up to 17 s off; only a large
# drift (CLOCK_MAX_DRIFT_GITHUB_S) is reported then, as WARN.
check_clock() {
  local ref drift now
  now="${PALS_CI_FAKE_NOW:-$(pc_now)}"
  if [ -n "$host_epoch" ]; then
    drift=$((now - host_epoch)); [ "$drift" -lt 0 ] && drift=$((-drift))
    if [ "$drift" -le "$CLOCK_MAX_DRIFT_S" ]; then ok "clock: within ${drift}s of host"; else fail "clock: ${drift}s off host"; fi
    return
  fi
  ref="$(curl -sSI -m 10 https://api.github.com 2>/dev/null | tr -d '\r' | sed -n 's/^[Dd]ate: //p' | head -1)"
  [ -n "$ref" ] && ref="$(date -d "$ref" +%s 2>/dev/null)"
  if [ -z "$ref" ]; then echo "WARN clock: no reference (no host epoch, api.github.com unreachable)"; return; fi
  drift=$((now - ref)); [ "$drift" -lt 0 ] && drift=$((-drift))
  if [ "$drift" -le "${CLOCK_MAX_DRIFT_GITHUB_S:-60}" ]; then ok "clock: within ${drift}s of github (coarse)"
  else echo "WARN clock: ${drift}s off github (coarse; the host watchdog checks precisely)"; pc_log health "clock ${drift}s off github"; fi
}

# 2. docker ------------------------------------------------------------------------------------
check_docker() {
  command -v docker >/dev/null 2>&1 || { ok "docker: not installed"; return; }
  if timeout 20 docker info >/dev/null 2>&1; then ok "docker: responding"; return; fi
  local n; n="$(pc_other_jobs "")"
  if [ "$fix" = 1 ] && may_restart docker; then
    # A job using docker is failing anyway when the daemon does not answer.
    systemctl restart docker.service >/dev/null 2>&1
    if timeout 30 docker info >/dev/null 2>&1; then fixed "docker: not responding, restarted (jobs running: $n)"; return; fi
  fi
  fail "docker: not responding (jobs running: $n)"
}

# 3. runner services and listeners --------------------------------------------------------------
check_runners() {
  local d unit name log age tailtxt any=0 now was
  now="$(pc_now)"
  for d in $(pc_runner_dirs); do
    any=1
    name="$(pc_runner_name "$d")"; unit="$(pc_runner_unit "$d")"
    if [ -z "$unit" ]; then fail "runner $name: no systemd service installed ($d/.service missing)"; continue; fi
    if ! systemctl is-active --quiet "$unit"; then
      if [ -f "$PALS_CI_STATE_DIR/paused" ]; then echo "WARN runner $name: paused by the disk guard (host disk low)"; continue; fi
      if [ "$fix" = 1 ] && may_restart "$unit"; then
        was="$(systemctl show -p ActiveState --value "$unit" 2>/dev/null)"
        systemctl reset-failed "$unit" >/dev/null 2>&1; systemctl start "$unit" >/dev/null 2>&1; sleep 3
        if systemctl is-active --quiet "$unit"; then fixed "runner $name: service was $was, started"; else fail "runner $name: service does not start"; fi
      else
        fail "runner $name: service $(systemctl show -p ActiveState --value "$unit" 2>/dev/null)"
      fi
      continue
    fi
    log="$(ls -t "$d"/_diag/Runner_*.log 2>/dev/null | head -1)"
    if [ -z "$log" ]; then ok "runner $name: active (no listener log yet)"; continue; fi
    tailtxt="$(tail -n 80 "$log" 2>/dev/null)"
    # Timeouts and back-offs of the long poll are normal; only registration/auth loss is fatal.
    if printf '%s\n' "$tailtxt" | grep -qiE 'registration (has been|was) deleted|runner registration .*not found|Failed to create a session.*(Unauthorized|Forbidden)|Http response code: (Unauthorized|Forbidden)'; then
      fail "runner $name: GitHub no longer accepts this registration; re-register it (ci-mini register)"
      continue
    fi
    age=$((now - $(stat -c %Y "$log" 2>/dev/null || echo "$now")))
    if [ "$age" -gt "$LISTENER_STALE_S" ]; then
      if [ "$fix" = 1 ] && ! pgrep -f -- "^$d/bin/Runner[.]Worker( |$)" >/dev/null && may_restart "$unit"; then
        systemctl restart "$unit" >/dev/null 2>&1
        fixed "runner $name: listener log silent for ${age}s, service restarted"
      else
        fail "runner $name: listener log silent for ${age}s"
      fi
      continue
    fi
    ok "runner $name: active, listener log ${age}s old"
  done
  [ "$any" = 1 ] || ok "runners: none registered in this machine"
}

# 4. disk ----------------------------------------------------------------------------------------
check_disk() {
  local reason; reason="$(pc_pressure_reason)"
  if [ -z "$reason" ]; then ok "disk: no pressure"; else echo "WARN disk: pressure ($reason)"; fi
}

check_clock
check_docker
check_runners
check_disk
[ "$fails" = 0 ]
