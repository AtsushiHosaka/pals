#!/bin/bash
# CI host watchdog, run by launchd every 5 minutes (host/launchd/dev.pals.ci-watchdog.plist).
#  - starts OrbStack and stopped CI machines;
#  - runs vm/health.sh --fix in every machine with the host clock (fixes VM clock drift, dead runner services, docker);
#  - guards the Mac's free disk in three levels (clean / pause runners / refuse jobs, see section 3);
#  - notifies the owner (host/notify.sh) of problems, at most once per 6 hours per message, and of recovery.
# Keeps its own log at ~/.local/state/pals-ci/watchdog.log (1 MB x 3). A run that is still going makes the next skip.
#
# usage: ci-watchdog.sh [--dry-run] [--machines "m1 m2"]
#   --dry-run   change nothing: no orb start, health without --fix, no cleanup, no notification (printed instead)
set -u
# shellcheck source=common.sh
. "$(cd "$(dirname "$0")" && pwd)/common.sh"
# shellcheck source=notify.sh
. "$PALS_CI_HOME/host/notify.sh"

HOST_MIN_FREE_GB="${HOST_MIN_FREE_GB:-80}"
HOST_PAUSE_FREE_GB="${HOST_PAUSE_FREE_GB:-50}"
HOST_REFUSE_FREE_GB="${HOST_REFUSE_FREE_GB:-30}"
HOST_RESUME_MARGIN_GB="${HOST_RESUME_MARGIN_GB:-10}"
HOST_MIN_MEM_FREE_PCT="${HOST_MIN_MEM_FREE_PCT:-10}"
# shellcheck disable=SC1091
[ -r "$PALS_CI_HOST_CONF/watchdog.conf" ] && . "$PALS_CI_HOST_CONF/watchdog.conf"
dry=0; machines=""
while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) dry=1 ;;
    --machines) machines="${2:-}"; shift ;;
    -h|--help) sed -n '2,13p' "$0"; exit 0 ;;
    *) echo "ci-watchdog.sh: unknown argument $1" >&2; exit 2 ;;
  esac
  shift
done
[ -n "$machines" ] || machines="$(machine_names | tr '\n' ' ')"

mkdir -p "$PALS_CI_HOST_STATE"
LOG="$PALS_CI_HOST_STATE/watchdog.log"
log() {
  if [ "$dry" = 1 ]; then printf '%s %s\n' "$(date '+%F %T')" "$*"; return 0; fi
  printf '%s %s\n' "$(date '+%F %T')" "$*" >> "$LOG"
}
rotate_log() {
  [ -f "$LOG" ] || return 0
  local size; size="$(stat -f %z "$LOG" 2>/dev/null || echo 0)"
  [ "$size" -gt 1048576 ] || return 0
  rm -f "$LOG.2"; [ -f "$LOG.1" ] && mv "$LOG.1" "$LOG.2"; mv "$LOG" "$LOG.1"
}
if [ "$dry" = 1 ]; then
  notify() { echo "dry-run: would notify: $1"; }
else
  notify_load
fi
do_or_say() {  # do_or_say <description> <command...>
  local d="$1"; shift
  if [ "$dry" = 1 ]; then log "dry-run: would $d"; return 0; fi
  log "$d"; "$@"
}

# one run at a time; a long run makes the next one skip -------------------------------------------
LOCK="$PALS_CI_HOST_STATE/watchdog.lock"
if ! mkdir "$LOCK" 2>/dev/null; then
  pid="$(cat "$LOCK/pid" 2>/dev/null || true)"
  if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
    log "previous run (pid $pid) still active; skipping this run"; exit 0
  fi
  log "removing stale lock of pid ${pid:-?}"; rm -rf "$LOCK"; mkdir "$LOCK" || exit 0
fi
echo $$ > "$LOCK/pid"
trap 'rm -rf "$LOCK"' EXIT
# launchd discards stdout/stderr; unexpected errors go to the same capped log.
if [ "$dry" = 0 ]; then rotate_log; exec 2>>"$LOG"; fi

problems=""; clock_machine=""
problem() { problems="$problems$1
"; log "PROBLEM $1"; }

# 1. OrbStack ------------------------------------------------------------------------------------
if ! command -v orb >/dev/null 2>&1; then
  problem "orb command not found (is OrbStack installed?)"
else
  st="$(run_timeout 30 orb status 2>/dev/null || true)"
  if [ "$st" != "Running" ]; then
    do_or_say "OrbStack is '${st:-unknown}'; starting it" run_timeout 180 orb start >/dev/null 2>&1
    if [ "$dry" = 0 ]; then
      i=0; while [ $i -lt 24 ] && [ "$(run_timeout 10 orb status 2>/dev/null)" != Running ]; do sleep 5; i=$((i + 1)); done
      [ "$(run_timeout 10 orb status 2>/dev/null)" = Running ] || problem "OrbStack does not start"
    fi
  fi
fi

# 2. machines -------------------------------------------------------------------------------------
for m in $machines; do
  s="$(orb_state "$m")"
  case "$s" in
    running) ;;
    missing) problem "machine $m does not exist (run: ci-mini create-machines)"; continue ;;
    *)
      do_or_say "machine $m is $s; starting it" run_timeout 120 orb start "$m" >/dev/null 2>&1
      [ "$dry" = 1 ] || [ "$(orb_state "$m")" = running ] || { problem "machine $m does not start"; continue; }
      ;;
  esac
  [ "$(orb_state "$m")" = running ] || continue
  fixarg="--fix"; [ "$dry" = 1 ] && fixarg=""
  out="$(run_timeout 240 orb -m "$m" -u root /opt/pals-ci/vm/health.sh $fixarg --host-epoch "$(( $(date +%s) + ${PALS_CI_TEST_EPOCH_OFFSET:-0} ))" 2>/dev/null)"; rc=$?
  if [ -z "$out" ]; then problem "machine $m: health check gave no answer (exit $rc)"; continue; fi
  echo "$out" | while IFS= read -r line; do log "$m: $line"; done
  # 0 = healthy, 1 = FAIL lines below; anything else (timeout 142, killed, crashed) is a problem even with output.
  case "$rc" in 0|1) ;; *) problem "machine $m: health check ended abnormally (exit $rc)" ;; esac
  echo "$out" | grep '^FIXED ' | sed "s/^FIXED /$m: repaired: /" | while IFS= read -r line; do notify "$line" >/dev/null; done
  echo "$out" | grep -q '^FAIL clock: ' && clock_machine="$m"
  fails="$(echo "$out" | grep -E '^FAIL ' | grep -v '^FAIL clock: ' | sed "s/^FAIL /$m: /")"
  if [ -n "$fails" ]; then
    while IFS= read -r line; do problem "$line"; done <<EOF
$fails
EOF
  fi
done

# 2b. VM clock -----------------------------------------------------------------------------------------
# All machines share the OrbStack VM's kernel clock, which they cannot set themselves. A container of OrbStack's own
# docker engine with CAP_SYS_TIME can (the manual fix used on 2026-12-01 after a 71-minute drift).
if [ -n "${clock_machine:-}" ]; then
  img="${PALS_CI_CLOCK_IMAGE:-alpine:3}"
  drift_of() { echo $(( $(orb -m "$1" date +%s 2>/dev/null || echo 0) - $(date +%s) )); }
  d0="$(drift_of "$clock_machine")"
  if [ "$dry" = 1 ]; then
    log "dry-run: would set the VM clock (${d0}s off) with: docker --context orbstack run --rm --cap-add SYS_TIME $img date -u -s @<host epoch>"
  else
    log "VM clock ${d0}s off the host; setting it through OrbStack's docker engine ($img)"
    run_timeout 300 docker --context orbstack run --rm --cap-add SYS_TIME "$img" date -u -s "@$(date +%s)" >/dev/null 2>&1 \
      || log "clock: the docker command failed"
    d1="$(drift_of "$clock_machine")"; a1="${d1#-}"
    if [ "$a1" -le 5 ]; then
      notify "repaired: VM clock was ${d0}s off the host, set from the host clock" >/dev/null
    else
      problem "VM clock is ${d1}s off the host and could not be set (try: orb stop; orb start when no job runs)"
    fi
  fi
fi

# 3. host disk guard ------------------------------------------------------------------------------
# The Mac mini has a 494 GB disk shared with everything else (about 33 GB free on 2026-12-05), so three levels:
#   < HOST_MIN_FREE_GB     flag pressure in the machines and clean aggressively (docker only where no job runs)
#   < HOST_PAUSE_FREE_GB   (after cleanup) stop idle runners: jobs stay queued on GitHub; notify
#   < HOST_REFUSE_FREE_GB  also make the job-started hook fail any job that still starts; notify
# Runners resume by themselves once free space is back above HOST_PAUSE_FREE_GB + HOST_RESUME_MARGIN_GB.
host_free() { echo "${PALS_CI_FAKE_HOST_FREE_GB:-$(df -k "$HOME" | awk 'NR==2 {printf "%d", $4/1048576}')}"; }
in_machines() {  # in_machines <description> <command...>: run as root in every running machine; fails if any failed
  local d="$1" m bad=0; shift
  for m in $machines; do
    [ "$(orb_state "$m")" = running ] || { [ "$dry" = 1 ] || bad=1; continue; }
    do_or_say "$d in $m" run_timeout 1800 orb -m "$m" -u root "$@" >/dev/null 2>&1 || { log "$d in $m failed"; bad=1; }
  done
  return "$bad"
}
free_gb="$(host_free)"
if [ "$free_gb" -lt "$HOST_MIN_FREE_GB" ]; then
  log "host disk: ${free_gb}GB free < ${HOST_MIN_FREE_GB}GB; flagging pressure and cleaning the machines"
  in_machines "flag disk pressure" touch /run/pals-ci/host-pressure
  in_machines "aggressive cleanup" /opt/pals-ci/vm/cleanup.sh --aggressive
  # OrbStack returns freed blocks to macOS by itself (btrfs mounted with discard); give it a moment.
  [ "$dry" = 1 ] || sleep 20
  free_gb="$(host_free)"
else
  [ "$dry" = 1 ] || in_machines "clear the disk pressure flag" rm -f /run/pals-ci/host-pressure
fi
guard="$(cat "$PALS_CI_HOST_STATE/disk-guard" 2>/dev/null || echo running)"
if [ "$free_gb" -lt "$HOST_REFUSE_FREE_GB" ]; then
  in_machines "refuse new jobs" /opt/pals-ci/vm/pause.sh refuse
  [ "$dry" = 1 ] || echo refuse > "$PALS_CI_HOST_STATE/disk-guard"
  problem "host disk: only ${free_gb}GB free (< ${HOST_REFUSE_FREE_GB}GB): runners stopped and new jobs refused; free space on the Mac"
elif [ "$free_gb" -lt "$HOST_PAUSE_FREE_GB" ] || { [ "$guard" != running ] && [ "$free_gb" -lt $((HOST_PAUSE_FREE_GB + HOST_RESUME_MARGIN_GB)) ]; }; then
  in_machines "pause idle runners" /opt/pals-ci/vm/pause.sh pause
  [ "$dry" = 1 ] || echo pause > "$PALS_CI_HOST_STATE/disk-guard"
  problem "host disk: only ${free_gb}GB free (< $((HOST_PAUSE_FREE_GB + HOST_RESUME_MARGIN_GB))GB): runners paused, jobs wait on GitHub"
else
  if [ "$guard" != running ]; then
    # Keep the paused state until every machine resumed, so the next run tries again.
    if in_machines "resume runners" /opt/pals-ci/vm/pause.sh resume; then
      [ "$dry" = 1 ] || echo running > "$PALS_CI_HOST_STATE/disk-guard"
      log "host disk: ${free_gb}GB free again; runners resumed"
    else
      problem "host disk: ${free_gb}GB free again but not every machine resumed its runners; retrying next run"
    fi
  fi
  [ "$free_gb" -lt "$HOST_MIN_FREE_GB" ] && problem "host disk: only ${free_gb}GB free after cleanup (cleanup limit ${HOST_MIN_FREE_GB}GB; runners pause below ${HOST_PAUSE_FREE_GB}GB)"
fi
mem_free="$(sysctl -n kern.memorystatus_level 2>/dev/null || echo 100)"
log "host: disk ${free_gb}GB free, memory ${mem_free}% free"
[ "$mem_free" -lt "$HOST_MIN_MEM_FREE_PCT" ] && problem "host memory: only ${mem_free}% free"

# 4. notifications and state change ---------------------------------------------------------------
prev="$(cat "$PALS_CI_HOST_STATE/last-status" 2>/dev/null || echo ok)"
if [ -n "$problems" ]; then
  printf '%s' "$problems" | while IFS= read -r p; do [ -n "$p" ] && notify "$p" >/dev/null; done
  [ "$dry" = 1 ] || echo problem > "$PALS_CI_HOST_STATE/last-status"
  log "run finished: problems found"
  exit 1
fi
if [ "$prev" != ok ]; then
  NOTIFY_FORCE=1 notify "recovered: all CI machines healthy" >/dev/null
  [ "$dry" = 1 ] || notify_reset
fi
[ "$dry" = 1 ] || echo ok > "$PALS_CI_HOST_STATE/last-status"
log "run finished: ok"
exit 0
