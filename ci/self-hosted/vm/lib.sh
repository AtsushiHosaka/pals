#!/usr/bin/env bash
# Shared helpers for the scripts that run inside a CI machine (Ubuntu). Sourced, not executed.
# Paths can be moved for tests with PALS_CI_ROOT / PALS_CI_ETC / PALS_CI_RUN_DIR / PALS_CI_STATE_DIR.

PALS_CI_ROOT="${PALS_CI_ROOT:-/opt/pals-ci}"
PALS_CI_ETC="${PALS_CI_ETC:-/etc/pals-ci}"
PALS_CI_RUN_DIR="${PALS_CI_RUN_DIR:-/run/pals-ci}"
PALS_CI_STATE_DIR="${PALS_CI_STATE_DIR:-/var/lib/pals-ci}"
PALS_CI_GROUP="${PALS_CI_GROUP:-pals-ci-runners}"
# A running job is a Runner.Worker process; match its path so `grep` and editors never count.
PALS_CI_WORKER_PATTERN="${PALS_CI_WORKER_PATTERN:-/bin/Runner[.]Worker( |$)}"

pc_load_conf() {
  # shellcheck disable=SC1091
  [ -r "$PALS_CI_ROOT/vm/ci.conf.default" ] && . "$PALS_CI_ROOT/vm/ci.conf.default"
  # shellcheck disable=SC1091
  [ -r "$PALS_CI_ETC/ci.conf" ] && . "$PALS_CI_ETC/ci.conf"
  : "${MAX_JOBS:=2}" "${SLOT_WAIT_MAX_S:=7200}" "${SLOT_WAIT_LOG_S:=60}"
  : "${MIN_AVAIL_MIB_RELEASE:=2048}" "${MIN_AVAIL_MIB_PR:=1024}" "${MEM_WAIT_MAX_S:=180}"
  : "${MIN_FREE_GB:=40}" "${MAX_USED_PCT:=85}" "${DOCKER_MAX_GB:=30}" "${DOCKER_KEEP_HOURS:=24}"
  : "${ORPHAN_CONTAINER_HOURS:=12}" "${TMP_MAX_DAYS:=1}" "${PYTEST_MAX_DAYS:=1}" "${DIAG_MAX_DAYS:=7}"
  : "${ACTIONS_MAX_DAYS:=14}" "${CLOCK_MAX_DRIFT_S:=5}" "${CLOCK_MAX_DRIFT_GITHUB_S:=60}" "${LISTENER_STALE_S:=7200}" "${RESTART_MIN_INTERVAL_S:=900}"
}

# pc_log <component> <message...>: to stderr (job log / terminal) and to the journal (capped by journald).
pc_log() {
  local component="$1"; shift
  printf '[pals-ci %s %s] %s\n' "$component" "$(date -u +%H:%M:%SZ)" "$*" >&2
  # Under systemd stderr already goes to the journal (JOURNAL_STREAM is set); do not log twice.
  [ -z "${JOURNAL_STREAM:-}" ] && command -v logger >/dev/null 2>&1 && logger -t "pals-ci-$component" -- "$*" 2>/dev/null
  return 0
}

pc_now() { date +%s; }

# MemAvailable of the whole VM in MiB, or empty when unknown. Test override: PALS_CI_FAKE_AVAIL_MIB.
pc_mem_available_mib() {
  if [ -n "${PALS_CI_FAKE_AVAIL_MIB:-}" ]; then printf '%s\n' "$PALS_CI_FAKE_AVAIL_MIB"; return 0; fi
  awk '/^MemAvailable:/ {printf "%d\n", $2/1024}' /proc/meminfo 2>/dev/null
}
# MiB that must be available before the runner <name> may start a job.
pc_mem_need_mib() {
  case "$1" in
    *-pr|*-pr-*) printf '%s\n' "$MIN_AVAIL_MIB_PR" ;;
    *) printf '%s\n' "$MIN_AVAIL_MIB_RELEASE" ;;
  esac
}

# The Runner.Worker that started this process (a hook's ancestor), or empty.
pc_self_worker_pid() {
  if [ -n "${PALS_CI_SELF_WORKER_PID:-}" ]; then printf '%s\n' "$PALS_CI_SELF_WORKER_PID"; return 0; fi
  local pid=$$ comm ppid
  while [ "$pid" -gt 1 ] 2>/dev/null; do
    comm="$(cat "/proc/$pid/comm" 2>/dev/null)" || return 0
    if [ "$comm" = "Runner.Worker" ]; then printf '%s\n' "$pid"; return 0; fi
    ppid="$(awk '/^PPid:/ {print $2}' "/proc/$pid/status" 2>/dev/null)" || return 0
    [ -n "$ppid" ] || return 0
    pid="$ppid"
  done
  return 0
}

# All Runner.Worker pids in this machine (every runner user shares the pid namespace).
# Exit status 2 means "could not tell" so callers can stay on the safe side.
pc_worker_pids() {
  local out rc
  out="$(pgrep -f -- "$PALS_CI_WORKER_PATTERN" 2>/dev/null)"; rc=$?
  if [ "$rc" -gt 1 ]; then return 2; fi
  [ -n "$out" ] && printf '%s\n' "$out"
  return 0
}

# pc_other_jobs [self_worker_pid]: prints how many jobs other than the caller's own are running.
# Counts Runner.Worker processes and slot markers whose worker is alive. Returns 2 when unsure.
pc_other_jobs() {
  local self="${1:-}" pids n=0 p f owner_pid
  pids="$(pc_worker_pids)" || { echo unknown; return 2; }
  for p in $pids; do
    [ "$p" = "$self" ] && continue
    n=$((n + 1))
  done
  if [ -d "$PALS_CI_RUN_DIR/held" ]; then
    for f in "$PALS_CI_RUN_DIR"/held/*; do
      [ -f "$f" ] || continue
      owner_pid="$(awk '{print $2}' "$f" 2>/dev/null)"
      [ -n "$owner_pid" ] || continue
      [ "$owner_pid" = "$self" ] && continue
      # A marker of a live worker that pgrep missed (other pid namespace view) still counts.
      if [ -d "/proc/$owner_pid" ] && ! printf '%s\n' "$pids" | grep -qx "$owner_pid"; then n=$((n + 1)); fi
    done
  fi
  echo "$n"
  return 0
}

# True (0) only when it is certain that no job other than the caller's is running.
pc_idle_except() {
  local n
  n="$(pc_other_jobs "${1:-}")" || return 1
  [ "$n" = 0 ]
}

pc_free_gb() { df -Pk "${1:-/}" 2>/dev/null | awk 'NR==2 {printf "%d\n", $4/1048576}'; }
pc_used_pct() { df -Pk "${1:-/}" 2>/dev/null | awk 'NR==2 {gsub("%","",$5); print $5}'; }

pc_docker_ok() { command -v docker >/dev/null 2>&1 && timeout 20 docker info >/dev/null 2>&1; }

# Size of docker images + containers + volumes + build cache in whole GB (0 when docker is not usable).
pc_docker_gb() {
  pc_docker_ok || { echo 0; return 0; }
  timeout 60 docker system df --format '{{.Size}}' 2>/dev/null | awk '
    function bytes(s,   n, u) {
      n = s + 0; u = s; sub(/^[0-9.]+/, "", u)
      if (u == "kB" || u == "KB") return n * 1e3
      if (u == "MB") return n * 1e6
      if (u == "GB") return n * 1e9
      if (u == "TB") return n * 1e12
      return n
    }
    { total += bytes($1) }
    END { printf "%d\n", total / 1e9 }'
}

# Prints why the disk counts as under pressure, or nothing. Test overrides: PALS_CI_FAKE_FREE_GB, _USED_PCT, _DOCKER_GB.
pc_pressure_reason() {
  local free used dgb root reasons=""
  root="$(timeout 20 docker info --format '{{.DockerRootDir}}' 2>/dev/null || true)"
  [ -n "$root" ] && [ -d "$root" ] || root=/
  free="${PALS_CI_FAKE_FREE_GB:-$(pc_free_gb "$root")}"
  used="${PALS_CI_FAKE_USED_PCT:-$(pc_used_pct "$root")}"
  dgb="${PALS_CI_FAKE_DOCKER_GB:-$(pc_docker_gb)}"
  [ -f "$PALS_CI_RUN_DIR/host-pressure" ] && reasons="$reasons host-disk-low"
  [ -n "$free" ] && [ "$free" -lt "$MIN_FREE_GB" ] && reasons="$reasons free=${free}GB<${MIN_FREE_GB}GB"
  [ -n "$used" ] && [ "$used" -gt "$MAX_USED_PCT" ] && reasons="$reasons used=${used}%>${MAX_USED_PCT}%"
  [ -n "$dgb" ] && [ "$dgb" -gt "$DOCKER_MAX_GB" ] && reasons="$reasons docker=${dgb}GB>${DOCKER_MAX_GB}GB"
  printf '%s\n' "${reasons# }"
}

# Runner directories in this machine: /home/<user>/actions-runner with a .runner file.
pc_runner_dirs() {
  local d
  for d in /home/*/actions-runner; do
    [ -f "$d/.runner" ] && printf '%s\n' "$d"
  done
  return 0
}

pc_runner_name() { tr -d '\000\357\273\277' < "$1/.runner" 2>/dev/null | sed -n 's/.*"agentName": *"\([^"]*\)".*/\1/p' | head -1; }
pc_runner_url() { tr -d '\000\357\273\277' < "$1/.runner" 2>/dev/null | sed -n 's/.*"gitHubUrl": *"\([^"]*\)".*/\1/p' | head -1; }
# The service of a runner directory, found in root-owned unit files (never from the runner-writable .service).
pc_runner_unit() {
  local f
  for f in /etc/systemd/system/actions.runner.*.service; do
    [ -f "$f" ] || continue
    if grep -qxF "WorkingDirectory=$1" "$f"; then basename "$f"; return 0; fi
  done
  return 0
}
