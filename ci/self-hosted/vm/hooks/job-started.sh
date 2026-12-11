#!/usr/bin/env bash
# ACTIONS_RUNNER_HOOK_JOB_STARTED: runs as the runner user before the first step of every job.
#  1. remove what a fresh GitHub-hosted runner would never carry over (~/pytest-*, the pals-agent sibling symlink);
#  2. wait for one of MAX_JOBS machine-wide slots (flock) and, for at most MEM_WAIT_MAX_S, for enough free memory
#     in the VM, so the machine never runs more jobs than it can hold;
#  3. if the disk is under pressure, clean up before the job starts (docker only when no other job runs).
set -u
here="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=../lib.sh
. "$here/lib.sh"
pc_load_conf
C=job-started
runner="${RUNNER_NAME:-$(id -un)}"

# 0. disk guard: the host watchdog sets this when the Mac's disk is nearly full -------------------
if [ -f "$PALS_CI_STATE_DIR/refuse-jobs" ]; then
  pc_log "$C" "refusing the job: the CI host's disk is nearly full (disk guard)"
  echo "::error::pals-ci: the CI host's disk is nearly full; this runner refuses new jobs until space is freed. Re-run later." >&2
  exit 1
fi

# 1. state left by earlier jobs ------------------------------------------------------------
rm -rf "$HOME"/pytest-* 2>/dev/null || true
if [ -n "${GITHUB_WORKSPACE:-}" ]; then
  sibling="$(dirname "$GITHUB_WORKSPACE")/pals-agent"
  [ -L "$sibling" ] && rm -f "$sibling"
fi

# 2. machine-wide job slot -------------------------------------------------------------------
worker="$(pc_self_worker_pid)"
[ -n "$worker" ] || worker="$PPID"
slots="$PALS_CI_RUN_DIR/slots"
held="$PALS_CI_RUN_DIR/held"
if [ ! -d "$slots" ] || [ ! -w "$held" ]; then
  pc_log "$C" "slot directory $PALS_CI_RUN_DIR missing or not writable; running without the job limit"
else
  # The maintenance lock is taken exclusively while docker is being pruned; wait for it to end.
  if ! flock -s -w 3900 "$PALS_CI_RUN_DIR/maint.lock" true 2>/dev/null; then
    # Never run beside a cleanup that may prune docker: fail visibly instead.
    pc_log "$C" "maintenance still running after 65 min; failing this job so it can be re-run"
    echo "::error::pals-ci: machine maintenance did not finish within 65 min; re-run this job" >&2
    exit 1
  fi
  start="$(pc_now)"; last_log=0; got=""
  need="$(pc_mem_need_mib "$runner")"; mem_since=""
  while :; do
    avail="$(pc_mem_available_mib)"; short=""
    if [ -n "$avail" ] && [ "$avail" -lt "$need" ]; then
      [ -n "$mem_since" ] || mem_since="$(pc_now)"
      [ $(( $(pc_now) - mem_since )) -lt "$MEM_WAIT_MAX_S" ] && short=1
    fi
    if [ -z "$short" ]; then
      for i in $(seq 1 "$MAX_JOBS"); do
        lock="$slots/$i.lock"
        [ -r "$lock" ] || continue
        exec 9<"$lock"   # no 2>/dev/null here: on `exec` it would silence the rest of the script
        if flock -n 9; then got="$i"; break; fi
        exec 9<&-
      done
    fi
    [ -n "$got" ] && break
    now="$(pc_now)"
    if [ $((now - start)) -ge "$SLOT_WAIT_MAX_S" ]; then
      pc_log "$C" "no free job slot after ${SLOT_WAIT_MAX_S}s (MAX_JOBS=$MAX_JOBS, held: $(cat "$held"/* 2>/dev/null | awk '{print $1}' | tr '\n' ' ')); failing this job so it can be re-run"
      echo "::error::pals-ci: the machine stayed busy for ${SLOT_WAIT_MAX_S}s; re-run this job" >&2
      exit 1
    fi
    if [ $((now - last_log)) -ge "$SLOT_WAIT_LOG_S" ]; then
      if [ -n "$short" ]; then
        pc_log "$C" "waiting for memory: ${avail}MiB available, ${need}MiB wanted (waited $((now - start))s)"
      else
        pc_log "$C" "waiting for a job slot: $MAX_JOBS in use by $(cat "$held"/* 2>/dev/null | awk '{print $1}' | tr '\n' ' ')(waited $((now - start))s)"
      fi
      last_log="$now"
    fi
    sleep 5
  done
  # The disk guard may have switched to refuse while this job waited; the slot is released when the hook exits.
  if [ -f "$PALS_CI_STATE_DIR/refuse-jobs" ]; then
    pc_log "$C" "refusing the job after the slot wait: the CI host's disk is nearly full (disk guard)"
    echo "::error::pals-ci: the CI host's disk is nearly full; this runner refuses new jobs until space is freed. Re-run later." >&2
    exit 1
  fi
  marker="$held/$got"
  printf '%s %s %s\n' "$runner" "$worker" "$(pc_now)" > "$marker"
  # The lock lives as long as fd 9 is open. Hand it to a detached holder that keeps it until the job-completed hook
  # removes the marker or the worker exits (crash, cancel). RUNNER_TRACKING_ID is dropped so the runner's orphan
  # cleanup does not end the holder early; it ends by itself within 5 s of the job.
  # The holder also samples the machine's memory (every process and container in it, page cache included) and logs the
  # highest value when the job ends: `journalctl -t pals-ci-job-mem`. With two jobs in the machine it covers both.
  job="runner=$runner repo=${GITHUB_REPOSITORY:-?} job=${GITHUB_JOB:-?} run=${GITHUB_RUN_ID:-?}"
  # shellcheck disable=SC2016
  setsid env -u RUNNER_TRACKING_ID bash -c '
    peak=0; jobs=0
    while [ -f "$1" ] && [ -d "/proc/$2" ] && [ "$(awk "{print \$2}" "$1" 2>/dev/null)" = "$2" ]; do
      v="$(cat /sys/fs/cgroup/memory.current 2>/dev/null)"; [ "${v:-0}" -gt "$peak" ] && peak="$v"
      n="$(ls "${1%/*}" | wc -l)"; [ "$n" -gt "$jobs" ] && jobs="$n"
      sleep 5
    done
    [ "$(awk "{print \$2}" "$1" 2>/dev/null)" = "$2" ] && rm -f "$1"
    logger -t pals-ci-job-mem -- "$3 machine_peak_mib=$((peak / 1048576)) max_jobs_seen=$((jobs))" 2>/dev/null
    exit 0' pals-ci-slot-holder "$marker" "$worker" "$job" </dev/null >/dev/null 2>&1 &
  exec 9<&-
  waited=$(( $(pc_now) - start ))
  pc_log "$C" "runner $runner got job slot $got/$MAX_JOBS (waited ${waited}s)"
  if [ -n "$avail" ] && [ "$avail" -lt "$need" ]; then
    pc_log "$C" "starting with low memory after ${MEM_WAIT_MAX_S}s: ${avail}MiB available, ${need}MiB wanted"
  fi
fi

# 3. disk pressure -----------------------------------------------------------------------------
reason="$(pc_pressure_reason)"
if [ -n "$reason" ]; then
  pc_log "$C" "disk pressure before the job ($reason): cleaning up"
  PALS_CI_SELF_WORKER_PID="$worker" "$here/cleanup.sh" --aggressive --caller-job || true
fi
exit 0
