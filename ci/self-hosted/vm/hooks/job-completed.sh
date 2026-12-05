#!/usr/bin/env bash
# ACTIONS_RUNNER_HOOK_JOB_COMPLETED: runs as the runner user after the last step of every job (also after failures).
#  1. give the job slot back;
#  2. remove this runner's temporary files;
#  3. prune docker objects older than DOCKER_KEEP_HOURS, only when no other job runs in the machine.
set -u
here="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=../lib.sh
. "$here/lib.sh"
pc_load_conf
C=job-completed
runner="${RUNNER_NAME:-$(id -un)}"
worker="$(pc_self_worker_pid)"
[ -n "$worker" ] || worker="$PPID"

# 1. slot: remove the marker this job's worker owns; the detached holder sees it and releases the lock.
for f in "$PALS_CI_RUN_DIR"/held/*; do
  [ -f "$f" ] || continue
  if [ "$(awk '{print $2}' "$f" 2>/dev/null)" = "$worker" ]; then
    rm -f "$f" && pc_log "$C" "runner $runner released job slot $(basename "$f")"
  fi
done

# 2 + 3.
PALS_CI_SELF_WORKER_PID="$worker" "$here/cleanup.sh" --job-completed --caller-job || true
exit 0
