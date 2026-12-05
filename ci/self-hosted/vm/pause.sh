#!/usr/bin/env bash
# Disk guard states of a machine, set by the host watchdog from the Mac's free disk (run as root):
#   pause   stop every runner service that has no job (GitHub keeps new jobs queued); busy runners are stopped by a
#           later call once their job ends. health.sh does not restart paused runners.
#   refuse  pause + the job-started hook fails any job that still starts, before it writes anything.
#   resume  clear both and start the runner services again.
#   status  print the current state.
# The state is kept in $PALS_CI_STATE_DIR (survives a reboot; the watchdog re-evaluates it every 5 minutes).
# usage: pause.sh pause|refuse|resume|status
set -u
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib.sh
. "$here/lib.sh"
[ "$(id -u)" = 0 ] || { echo "pause.sh: run as root" >&2; exit 1; }
mkdir -p "$PALS_CI_STATE_DIR"
P="$PALS_CI_STATE_DIR/paused"; R="$PALS_CI_STATE_DIR/refuse-jobs"

stop_idle() {
  local d unit busy=0
  for d in $(pc_runner_dirs); do
    unit="$(pc_runner_unit "$d")"; [ -n "$unit" ] || continue
    if pgrep -f -- "^$d/bin/Runner[.]Worker( |$)" >/dev/null; then busy=$((busy + 1)); continue; fi
    systemctl is-active --quiet "$unit" && systemctl stop "$unit" && echo "stopped $unit"
  done
  echo "runners still finishing a job: $busy"
}

case "${1:-status}" in
  pause)  touch "$P"; rm -f "$R"; stop_idle; pc_log pause "paused (host disk low)" ;;
  refuse) touch "$P" "$R"; stop_idle; pc_log pause "refusing new jobs (host disk very low)" ;;
  resume)
    if [ -f "$P" ] || [ -f "$R" ]; then
      rm -f "$P" "$R"
      for d in $(pc_runner_dirs); do
        unit="$(pc_runner_unit "$d")"; [ -n "$unit" ] && systemctl start "$unit" && echo "started $unit"
      done
      pc_log pause "resumed"
    fi
    ;;
  status)
    if [ -f "$R" ]; then echo refuse; elif [ -f "$P" ]; then echo pause; else echo running; fi ;;
  *) sed -n '2,10p' "$0"; exit 2 ;;
esac
