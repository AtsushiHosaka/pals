#!/bin/bash
# Runs ON the CI host (Mac mini); bin/ci-mini calls it over ssh. Talks to OrbStack only, never to GitHub.
#
# usage: mini.sh COMMAND [args]
#   doctor                         host facts: macOS, memory, disk, OrbStack, power settings, machines
#   create-machines                create missing machines from config/machines.conf, then push + provision each
#   push MACHINE                   copy config/ and vm/ to /opt/pals-ci in the machine
#   provision MACHINE              push, then vm/provision.sh with the machine's max_jobs
#   add-runner MACHINE REPO NAME LABELS USER DOCKER SUDO [--replace]
#                                  vm/add-runner.sh in the machine; the registration token comes on stdin
#   remove-runner MACHINE USER     vm/remove-runner.sh in the machine
#   health [MACHINE...]            vm/health.sh (read-only) with the host clock
#   cleanup MACHINE MODE [--dry-run]
#   status                         machines, runner services, job slots
#   logs [watchdog | MACHINE [UNIT]]
set -u
# shellcheck source=common.sh
. "$(cd "$(dirname "$0")" && pwd)/common.sh"
cmd="${1:-help}"; [ $# -gt 0 ] && shift

need_running() {
  [ "$(orb_state "$1")" = running ] || { echo "machine $1 is $(orb_state "$1")" >&2; exit 1; }
}

case "$cmd" in
  doctor)
    echo "host: $(hostname -s)  macOS $(sw_vers -productVersion)  $(uname -m)"
    echo "memory: $(( $(sysctl -n hw.memsize) / 1073741824 )) GiB, free now $(sysctl -n kern.memorystatus_level 2>/dev/null)%"
    echo "cpus: $(sysctl -n hw.ncpu)"
    df -h "$HOME" | awk 'NR==2 {print "disk: " $4 " free of " $2}'
    pmset -g | awk '$1=="sleep"||$1=="disksleep"||$1=="autorestart"||$1=="womp"||$1=="displaysleep" {printf "pmset %s=%s\n", $1, $2}'
    echo "automatic login: $(defaults read /Library/Preferences/com.apple.loginwindow autoLoginUser 2>/dev/null || echo none)"
    echo "FileVault: $(fdesetup status 2>/dev/null | head -1)"
    if command -v orb >/dev/null 2>&1; then
      echo "OrbStack: $(orb version 2>/dev/null | head -1), status $(orb status 2>/dev/null)"
      for k in memory_mib cpu app.start_at_login; do echo "  orb $k = $(orb config get "$k" 2>/dev/null)"; done
      orb list 2>/dev/null | sed 's/^/  /'
    else
      echo "OrbStack: not installed (brew install --cask orbstack)"
    fi
    launchctl print "gui/$(id -u)/dev.pals.ci-watchdog" >/dev/null 2>&1 && echo "watchdog: loaded" || echo "watchdog: not loaded"
    ;;
  push)
    m="${1:?machine}"; need_running "$m"; push_to_machine "$m" && echo "pushed to $m:/opt/pals-ci"
    ;;
  provision)
    m="${1:?machine}"; need_running "$m"
    jobs="$(machine_field "$m" 5)"; [ -n "$jobs" ] || { echo "$m is not in $PALS_CI_MACHINES_FILE" >&2; exit 1; }
    push_to_machine "$m" && orb -m "$m" -u root /opt/pals-ci/vm/provision.sh --max-jobs "$jobs"
    ;;
  create-machines)
    for m in $(machine_names); do
      s="$(orb_state "$m")"
      if [ "$s" = missing ]; then
        cpus="$(machine_field "$m" 2)"; mem="$(machine_field "$m" 3)"; disk="$(machine_field "$m" 4)"
        echo "creating $m (cpus $cpus, memory ${mem}MiB, disk ${disk}GiB)"
        orb create --isolated --cpus "$cpus" --memory "${mem}M" --disk "${disk}G" --user pals-ci ubuntu:noble "$m" || exit 1
      else
        echo "$m exists ($s); limits are not changed here (orb config set machine.$m.memory_mib ... if needed)"
        [ "$s" = running ] || orb start "$m"
      fi
      "$0" provision "$m" || exit 1
    done
    ;;
  add-runner)
    m="${1:?machine}"; need_running "$m"
    # stdin (the token) goes straight through to the machine.
    orb -m "$m" -u root /opt/pals-ci/vm/add-runner.sh "$2" "$3" "$4" "$5" --docker "$6" --sudo "$7" ${8:+"$8"}
    ;;
  remove-runner)
    m="${1:?machine}"; need_running "$m"; orb -m "$m" -u root /opt/pals-ci/vm/remove-runner.sh "${2:?user}"
    ;;
  health)
    ms="$*"; [ -n "$ms" ] || ms="$(machine_names | tr '\n' ' ')"
    rc=0
    for m in $ms; do
      echo "== $m ($(orb_state "$m"))"
      [ "$(orb_state "$m")" = running ] || { rc=1; continue; }
      orb -m "$m" -u root /opt/pals-ci/vm/health.sh --host-epoch "$(date +%s)" || rc=1
    done
    exit $rc
    ;;
  cleanup)
    m="${1:?machine}"; need_running "$m"; orb -m "$m" -u root /opt/pals-ci/vm/cleanup.sh "--${2:?mode}" ${3:+"$3"}
    ;;
  status)
    orb list
    for m in $(machine_names); do
      [ "$(orb_state "$m")" = running ] || continue
      echo "== $m"
      orb -m "$m" -u root bash -c '
        systemctl list-units --all --type=service "actions.runner.*" --no-legend --plain | awk "{print \"  \" \$1, \$3, \$4}"
        echo "  job slots in use: $(ls /run/pals-ci/held 2>/dev/null | wc -l) / $(. /opt/pals-ci/vm/lib.sh; pc_load_conf; echo $MAX_JOBS)"
        for f in /run/pals-ci/held/*; do [ -f "$f" ] && echo "    slot $(basename "$f"): $(cat "$f")"; done
        echo "  disk guard: $(/opt/pals-ci/vm/pause.sh status)"
        df -h / | awk "NR==2 {print \"  disk (shared VM disk): \" \$4 \" free\"}"
        docker system df 2>/dev/null | sed "s/^/  /"'
    done
    ;;
  logs)
    what="${1:-watchdog}"
    if [ "$what" = watchdog ]; then tail -n 100 "$PALS_CI_HOST_STATE/watchdog.log"
    else
      need_running "$what"
      if [ -n "${2:-}" ]; then orb -m "$what" -u root journalctl -u "$2" -n 200 --no-pager
      else orb -m "$what" -u root journalctl -t pals-ci-health -t pals-ci-cleanup -t pals-ci-job-started -t pals-ci-job-completed -t pals-ci-job-mem -n 200 --no-pager
      fi
    fi
    ;;
  *) sed -n '2,17p' "$0"; [ "$cmd" = help ] ;;
esac
