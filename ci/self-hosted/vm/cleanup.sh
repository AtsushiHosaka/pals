#!/usr/bin/env bash
# Keeps a CI machine from filling up. Safe to run at any time: docker objects are only pruned when it is certain
# that no job (Runner.Worker) other than the caller's own runs in the machine, under an exclusive maintenance lock
# that the job-started hook waits for.
#
# usage: cleanup.sh MODE [--dry-run] [--caller-job]
#   --light          hourly (root): old /tmp files, ~/pytest-*, _temp of idle runners, old _diag logs
#   --daily          light + apt cache, journal, old _work/_actions, docker prune of objects older than DOCKER_KEEP_HOURS,
#                    containers left running with no job for ORPHAN_CONTAINER_HOURS
#   --aggressive     daily + every unused docker image, volume and build cache (disk pressure)
#   --job-completed  from the job-completed hook (runner user): own temp files, docker prune like --daily if idle
#   --dry-run        print what would be removed, remove nothing
#   --caller-job     called from a job hook: the caller's own Runner.Worker (PALS_CI_SELF_WORKER_PID) is not "another job"
set -u
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib.sh
. "$here/lib.sh"
pc_load_conf
C=cleanup
mode=""; dry=0; self=""
for a in "$@"; do
  case "$a" in
    --light|--daily|--aggressive|--job-completed) mode="${a#--}" ;;
    --dry-run) dry=1 ;;
    --caller-job) self="${PALS_CI_SELF_WORKER_PID:-}" ;;
    -h|--help) sed -n '2,13p' "$0"; exit 0 ;;
    *) echo "cleanup.sh: unknown argument $a" >&2; exit 2 ;;
  esac
done
[ -n "$mode" ] || { echo "cleanup.sh: give --light, --daily, --aggressive or --job-completed" >&2; exit 2; }
is_root=0; [ "$(id -u)" = 0 ] && is_root=1

act() {  # act <description> <command...>
  local d="$1"; shift
  if [ "$dry" = 1 ]; then pc_log "$C" "dry-run: would $d"; return 0; fi
  pc_log "$C" "$d"
  "$@" >/dev/null 2>&1 || pc_log "$C" "  (failed: $d)"
  return 0
}

# Runner directories this caller may clean: all of them as root, otherwise only the caller's own.
dirs() {
  if [ "$is_root" = 1 ]; then pc_runner_dirs
  elif [ -f "$HOME/actions-runner/.runner" ]; then printf '%s\n' "$HOME/actions-runner"
  fi
}
runner_busy() {  # a Runner.Worker started from this runner directory (other than the caller) is running
  local p
  for p in $(pgrep -f -- "^$1/bin/Runner[.]Worker( |$)" 2>/dev/null); do
    [ "$p" = "$self" ] || return 0
  done
  return 1
}
old_entries() {  # old_entries <dir> <find tests...>: direct children matching the tests
  local d="$1"; shift
  [ -d "$d" ] && find "$d" -mindepth 1 -maxdepth 1 "$@" -print 2>/dev/null
  return 0
}
remove_list() {  # remove_list <what>; paths on stdin
  local what="$1" p n=0
  while IFS= read -r p; do
    [ -n "$p" ] || continue
    n=$((n + 1))
    if [ "$dry" = 1 ]; then pc_log "$C" "dry-run: would remove $what $p"; else rm -rf -- "$p" 2>/dev/null || true; fi
  done
  [ "$dry" = 1 ] || [ "$n" = 0 ] || pc_log "$C" "removed $n $what"
  return 0
}

files_cleanup() {
  local d home
  if [ "$mode" = job-completed ]; then
    # This job's own temp files; entries younger than 10 min may belong to the hook that is running now.
    old_entries "$HOME/actions-runner/_work/_temp" -mmin +10 | remove_list "temp entries"
    old_entries "$HOME" -name 'pytest-*' -mmin +10 | remove_list "pytest dirs"
    return 0
  fi
  if [ "$is_root" = 1 ]; then
    old_entries /tmp -mtime +"$((TMP_MAX_DAYS - 1))" ! -name 'systemd-private-*' ! -name '.X11-unix' ! -name '.ICE-unix' \
      ! -name 'snap-private-tmp' | remove_list "old /tmp entries"
    old_entries /var/tmp -mtime +"$((TMP_MAX_DAYS - 1))" ! -name 'systemd-private-*' | remove_list "old /var/tmp entries"
  fi
  for d in $(dirs); do
    home="$(dirname "$d")"
    old_entries "$home" -name 'pytest-*' -mtime +"$((PYTEST_MAX_DAYS - 1))" | remove_list "pytest dirs ($home)"
    find "$d/_diag" -maxdepth 1 -type f -name '*.log' -mtime +"$((DIAG_MAX_DAYS - 1))" -print 2>/dev/null | remove_list "old _diag logs ($d)"
    if ! runner_busy "$d"; then
      old_entries "$d/_work/_temp" -mmin +30 | remove_list "temp entries ($d)"
      if [ "$mode" = aggressive ] && [ -n "$self" ] && [ "$(dirname "$(readlink -f "/proc/$self/exe" 2>/dev/null || echo /)")" = "$d/bin" ]; then
        :  # the calling job already downloaded its actions here; keep them
      elif [ "$mode" = aggressive ] && [ -n "$self" ] && [ "$is_root" = 0 ]; then
        :  # a job hook running as this runner: same reason
      elif [ "$mode" = aggressive ]; then
        old_entries "$d/_work/_actions" | remove_list "action caches ($d)"
      elif [ "$mode" = daily ]; then
        # _work/_actions/<owner>/<repo>/<ref>: drop refs not refreshed for ACTIONS_MAX_DAYS (re-downloaded when needed).
        find "$d/_work/_actions" -mindepth 3 -maxdepth 3 -type d -mtime +"$((ACTIONS_MAX_DAYS - 1))" -print 2>/dev/null \
          | remove_list "old action refs ($d)"
      fi
    fi
  done
  if [ "$is_root" = 1 ] && { [ "$mode" = daily ] || [ "$mode" = aggressive ]; }; then
    act "clean the apt cache" apt-get clean
    act "vacuum the journal to 200M" journalctl --vacuum-size=200M
  fi
}

docker_cleanup() {
  local level="$1" ids c created age now n h="${DOCKER_KEEP_HOURS}h"
  pc_docker_ok || { pc_log "$C" "docker not usable by $(id -un); docker cleanup skipped"; return 0; }
  # Exclusive maintenance lock: a starting job waits in its job-started hook until this ends.
  # (No 2>/dev/null on `exec`: it would silence the rest of the script.)
  [ -r "$PALS_CI_RUN_DIR/maint.lock" ] || { pc_log "$C" "no maintenance lock file; docker cleanup skipped"; return 0; }
  exec 8<"$PALS_CI_RUN_DIR/maint.lock"
  if ! flock -x -w "${PALS_CI_MAINT_WAIT_S:-60}" 8; then pc_log "$C" "maintenance lock busy; docker cleanup skipped"; exec 8<&-; return 0; fi
  n="$(pc_other_jobs "$self")"
  if [ "$n" != 0 ]; then
    pc_log "$C" "docker cleanup skipped: $n other job(s) running (never prune during a job)"
    exec 8<&-; return 0
  fi
  if [ "$level" = aggressive ]; then
    act "docker: remove all stopped containers" docker container prune -f
    act "docker: remove all unused images" docker image prune -af
    act "docker: remove all unused volumes" docker volume prune -af
    act "docker: remove all build cache" docker builder prune -af
    act "docker: remove unused networks" docker network prune -f
  else
    act "docker: remove containers stopped for $h" docker container prune -f --filter "until=$h"
    act "docker: remove dangling images older than $h" docker image prune -f --filter "until=$h"
    act "docker: remove unused anonymous volumes" docker volume prune -f
    act "docker: trim build cache unused for $h" docker builder prune -f --filter "until=$h"
    act "docker: remove unused networks older than $h" docker network prune -f --filter "until=$h"
  fi
  if [ "$level" != job-completed ]; then
    # Containers still running with no job in the machine are leftovers of a crashed job.
    now="$(pc_now)"
    ids="$(docker ps -q 2>/dev/null)"
    for c in $ids; do
      created="$(docker inspect -f '{{.Created}}' "$c" 2>/dev/null)" || continue
      age=$(( (now - $(date -d "$created" +%s 2>/dev/null || echo "$now")) / 3600 ))
      [ "$age" -ge "$ORPHAN_CONTAINER_HOURS" ] && act "docker: remove container $c left running for ${age}h with no job" docker rm -f "$c"
    done
  fi
  exec 8<&-
}

if [ "$mode" = aggressive ]; then
  reason="$(pc_pressure_reason)"
  pc_log "$C" "aggressive cleanup (${reason:-requested})"
fi
files_cleanup
case "$mode" in
  light) ;;
  daily|job-completed) docker_cleanup "$mode" ;;
  aggressive) docker_cleanup aggressive ;;
esac
if [ "$mode" = aggressive ]; then
  after="$(pc_pressure_reason)"
  pc_log "$C" "after aggressive cleanup: ${after:-no pressure left}"
fi
exit 0
