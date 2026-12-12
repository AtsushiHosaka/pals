#!/usr/bin/env bash
# Behaviour tests for vm/ (hooks, cleanup, health) inside a DISPOSABLE machine, as root, after provision.sh.
# Uses its own run/etc directories and a throw-away user; fake jobs are processes whose argv[0] looks like
# <runner>/bin/Runner.Worker. Docker objects are built locally (FROM scratch), nothing is downloaded.
# Never run it in a machine that serves real jobs: it prunes docker.
#
# usage: vm-unit.sh            (prints PASS/FAIL per case; exit 1 on any FAIL)
set -u
[ "$(id -u)" = 0 ] || { echo "run as root" >&2; exit 1; }
case "$(hostname)" in pals-ci-selftest*) ;; *) echo "refusing: hostname $(hostname) is not a pals-ci-selftest machine" >&2; exit 1 ;; esac
VM=/opt/pals-ci/vm
export PALS_CI_RUN_DIR=/run/pals-ci-test PALS_CI_ETC=/etc/pals-ci-test PALS_CI_STATE_DIR=/var/lib/pals-ci-test
# shellcheck source=../vm/lib.sh
. "$VM/lib.sh"
U=pals-ci-unit
pass=0; failn=0
ok() { echo "PASS $*"; pass=$((pass + 1)); }
bad() { echo "FAIL $*"; failn=$((failn + 1)); }
check() { local d="$1"; shift; if "$@"; then ok "$d"; else bad "$d"; fi; }

workers=()
fake_worker() {  # starts a fake job; prints its pid
  local p
  setsid bash -c "exec -a /home/$U/actions-runner/bin/Runner.Worker sleep 600" </dev/null >/dev/null 2>&1 &
  p=$!; workers+=("$p"); sleep 0.3; echo "$p"
}
wait_for_log() {  # wait_for_log <file> <fixed text> [seconds=15]: poll until the text shows up
  local t=0
  while ! grep -qF -- "$2" "$1" 2>/dev/null && [ "$t" -lt "${3:-15}" ]; do sleep 0.5; t=$((t + 1)); done
  grep -qF -- "$2" "$1" 2>/dev/null
}
as_user() {  # as_user <worker pid> <command...>: run like a hook of runner $U
  local w="$1"; shift
  sudo -u "$U" env HOME="/home/$U" RUNNER_NAME="$U" PALS_CI_RUN_DIR="$PALS_CI_RUN_DIR" PALS_CI_ETC="$PALS_CI_ETC" \
    PALS_CI_STATE_DIR="$PALS_CI_STATE_DIR" PALS_CI_SELF_WORKER_PID="$w" \
    PALS_CI_FAKE_FREE_GB="${PALS_CI_FAKE_FREE_GB:-}" PALS_CI_FAKE_USED_PCT="${PALS_CI_FAKE_USED_PCT:-}" \
    PALS_CI_FAKE_DOCKER_GB="${PALS_CI_FAKE_DOCKER_GB:-}" PALS_CI_FAKE_AVAIL_MIB="${PALS_CI_FAKE_AVAIL_MIB:-}" "$@"
}
cleanup_all() {
  for p in "${workers[@]}"; do kill "$p" 2>/dev/null; done
  pkill -f "/home/$U/actions-runner/bin/Runner.Worker" 2>/dev/null; pkill -f pals-ci-slot-holder 2>/dev/null
  docker image rm -f pals-ci-unit:1 >/dev/null 2>&1; docker network rm pals-ci-unit-net >/dev/null 2>&1
  pkill -u "$U" 2>/dev/null; sleep 1; userdel -r "$U" >/dev/null 2>&1
  rm -rf "$PALS_CI_RUN_DIR" "$PALS_CI_ETC" "$PALS_CI_STATE_DIR" /tmp/pals-ci-unit-* /tmp/pals-ci-unit-build
}
trap cleanup_all EXIT

# setup -----------------------------------------------------------------------------------------
id "$U" >/dev/null 2>&1 || useradd --create-home --shell /bin/bash "$U"
usermod -aG docker,"$PALS_CI_GROUP" "$U"
mkdir -p "$PALS_CI_RUN_DIR/slots" "$PALS_CI_RUN_DIR/held" "$PALS_CI_ETC" "$PALS_CI_STATE_DIR"
chgrp "$PALS_CI_GROUP" "$PALS_CI_RUN_DIR/held"; chmod 1775 "$PALS_CI_RUN_DIR/held"
touch "$PALS_CI_RUN_DIR/maint.lock" "$PALS_CI_RUN_DIR/slots/1.lock" "$PALS_CI_RUN_DIR/slots/2.lock"
printf 'MAX_JOBS=2\nSLOT_WAIT_MAX_S=40\nSLOT_WAIT_LOG_S=2\n' > "$PALS_CI_ETC/ci.conf"
export PALS_CI_FAKE_FREE_GB=500 PALS_CI_FAKE_USED_PCT=10 PALS_CI_FAKE_DOCKER_GB=1 PALS_CI_FAKE_AVAIL_MIB=6000
pc_load_conf
mkdir -p "/home/$U/actions-runner/_work/_temp" "/home/$U/actions-runner/_diag"
echo '{"agentName": "pals-ci-unit", "gitHubUrl": "https://github.com/example/unit"}' > "/home/$U/actions-runner/.runner"
chown -R "$U:$U" "/home/$U"
mkdir -p /tmp/pals-ci-unit-build && echo x > /tmp/pals-ci-unit-build/f
printf 'FROM scratch\nCOPY f /f\n' > /tmp/pals-ci-unit-build/Dockerfile
make_docker_objects() {
  docker build -q -t pals-ci-unit:1 /tmp/pals-ci-unit-build >/dev/null 2>&1
  docker network create pals-ci-unit-net >/dev/null 2>&1
}
have_image() { docker image inspect pals-ci-unit:1 >/dev/null 2>&1; }
have_net() { docker network inspect pals-ci-unit-net >/dev/null 2>&1; }

# 1. job detection ---------------------------------------------------------------------------------
check "no job: other jobs = 0" [ "$(pc_other_jobs "")" = 0 ]
w1="$(fake_worker)"
check "one job: other jobs = 1" [ "$(pc_other_jobs "")" = 1 ]
check "the caller's own job is not 'other'" [ "$(pc_other_jobs "$w1")" = 0 ]
check "pc_idle_except is false while another job runs" bash -c "! (. $VM/lib.sh; pc_idle_except '')"

# 2. docker prune refused during a job ----------------------------------------------------------------
make_docker_objects
check "test image and network exist" bash -c 'docker image inspect pals-ci-unit:1 >/dev/null && docker network inspect pals-ci-unit-net >/dev/null'
out="$("$VM/cleanup.sh" --aggressive 2>&1)"
check "aggressive cleanup skips docker while a job runs (log)" grep -q 'docker cleanup skipped: 1 other job' <<<"$out"
check "image kept during the job" have_image
check "network kept during the job" have_net
out="$(as_user "$w1" "$VM/cleanup.sh" --job-completed --caller-job 2>&1)"
check "the job's own completed hook may prune (only itself runs)" bash -c '! grep -q "skipped" <<<"$1"' _ "$out"
check "normal prune keeps a fresh tagged image" have_image
w2="$(fake_worker)"
out="$(as_user "$w1" "$VM/cleanup.sh" --job-completed --caller-job 2>&1)"
check "completed hook skips docker while another job runs" grep -q 'docker cleanup skipped: 1 other job' <<<"$out"
kill "$w1" "$w2" 2>/dev/null; sleep 0.5
out="$("$VM/cleanup.sh" --aggressive --dry-run 2>&1)"
check "dry-run aggressive lists docker removals" grep -q 'dry-run: would docker: remove all unused images' <<<"$out"
check "dry-run removed nothing" have_image
"$VM/cleanup.sh" --aggressive >/dev/null 2>&1
check "idle aggressive cleanup removes the unused image" bash -c '! docker image inspect pals-ci-unit:1 >/dev/null 2>&1'
check "idle aggressive cleanup removes the unused network" bash -c '! docker network inspect pals-ci-unit-net >/dev/null 2>&1'

# 3. maintenance lock makes docker cleanup wait/skip -------------------------------------------------
make_docker_objects
( exec 7<"$PALS_CI_RUN_DIR/maint.lock"; flock -x 7; sleep 30 ) &
holder=$!; sleep 0.5
out="$(PALS_CI_MAINT_WAIT_S=2 "$VM/cleanup.sh" --aggressive 2>&1)"
check "cleanup skips docker when the maintenance lock is held" grep -q 'maintenance lock busy' <<<"$out"
check "...and the image survives" have_image
h="$(fake_worker)"
t0=$(date +%s); as_user "$h" "$VM/hooks/job-started.sh" >/dev/null 2>&1 & js=$!
sleep 3
check "a starting job waits while maintenance holds the lock" kill -0 "$js"
kill "$holder" 2>/dev/null; pkill -f 'sleep 30' 2>/dev/null; wait "$js"; t1=$(date +%s)
check "...and starts once it is released ($((t1 - t0))s)" [ "$(find "$PALS_CI_RUN_DIR/held" -type f | wc -l)" = 1 ]
as_user "$h" "$VM/hooks/job-completed.sh" >/dev/null 2>&1; kill "$h" 2>/dev/null; sleep 6
kill "$holder" 2>/dev/null; wait "$holder" 2>/dev/null

# 4. job slots ------------------------------------------------------------------------------------
a="$(fake_worker)"; b="$(fake_worker)"; c="$(fake_worker)"
as_user "$a" "$VM/hooks/job-started.sh" >/dev/null 2>&1
as_user "$b" "$VM/hooks/job-started.sh" >/dev/null 2>&1
check "two jobs hold the two slots" [ "$(find "$PALS_CI_RUN_DIR/held" -type f | wc -l)" = 2 ]
as_user "$c" "$VM/hooks/job-started.sh" > /tmp/pals-ci-unit-c.log 2>&1 &
cpid=$!
check "the waiting job says it is waiting" wait_for_log /tmp/pals-ci-unit-c.log 'waiting for a job slot'
check "a third job waits while both slots are taken" kill -0 "$cpid"
as_user "$a" "$VM/hooks/job-completed.sh" >/dev/null 2>&1
t=0; while kill -0 "$cpid" 2>/dev/null && [ $t -lt 20 ]; do sleep 1; t=$((t + 1)); done
check "the waiting job starts after job-completed frees a slot (${t}s)" bash -c "! kill -0 $cpid 2>/dev/null"
check "the third job got a slot" grep -q 'got job slot' /tmp/pals-ci-unit-c.log
# crash: worker b dies without job-completed; its holder must notice and free the slot
kill "$b"
d="$(fake_worker)"
t0=$(date +%s); as_user "$d" "$VM/hooks/job-started.sh" > /tmp/pals-ci-unit-d.log 2>&1; t1=$(date +%s)
check "a crashed job's slot is freed by its holder ($((t1 - t0))s)" grep -q 'got job slot' /tmp/pals-ci-unit-d.log
# timeout: both slots busy (c and d), a new job gives up after SLOT_WAIT_MAX_S
sed -i 's/^SLOT_WAIT_MAX_S=.*/SLOT_WAIT_MAX_S=6/' "$PALS_CI_ETC/ci.conf"
e="$(fake_worker)"
as_user "$e" "$VM/hooks/job-started.sh" > /tmp/pals-ci-unit-e.log 2>&1; rc=$?
check "waiting longer than SLOT_WAIT_MAX_S fails the job (exit $rc)" [ "$rc" = 1 ]
check "the failure explains itself" grep -q 'no free job slot after 6s' /tmp/pals-ci-unit-e.log
sed -i 's/^SLOT_WAIT_MAX_S=.*/SLOT_WAIT_MAX_S=40/' "$PALS_CI_ETC/ci.conf"
as_user "$c" "$VM/hooks/job-completed.sh" >/dev/null 2>&1; as_user "$d" "$VM/hooks/job-completed.sh" >/dev/null 2>&1
sleep 6
check "all slots free after the jobs complete" [ "$(find "$PALS_CI_RUN_DIR/held" -type f | wc -l)" = 0 ]
check "no slot holder left" bash -c '! pgrep -f "[p]als-ci-slot-holder" >/dev/null'
for p in "$a" "$c" "$d" "$e"; do kill "$p" 2>/dev/null; done

# 4b. memory admission ------------------------------------------------------------------------------
check "a release runner wants more memory than a pr runner" [ "$(pc_mem_need_mib x-rel-mini)" -gt "$(pc_mem_need_mib x-pr-mini)" ]
printf 'MEM_WAIT_MAX_S=8\n' >> "$PALS_CI_ETC/ci.conf"
m="$(fake_worker)"
mem_job="mem-unit-$$"   # a name only this job logs, so the memory record below cannot be an earlier test's
PALS_CI_FAKE_AVAIL_MIB=100 as_user "$m" env GITHUB_JOB="$mem_job" "$VM/hooks/job-started.sh" > /tmp/pals-ci-unit-m.log 2>&1 &
mpid=$!
check "...and says so" wait_for_log /tmp/pals-ci-unit-m.log 'waiting for memory'
check "a job waits while memory is short, even with free slots" bash -c "kill -0 $mpid && [ \$(find $PALS_CI_RUN_DIR/held -type f | wc -l) = 0 ]"
wait "$mpid"
check "...and starts after MEM_WAIT_MAX_S" grep -q 'starting with low memory' /tmp/pals-ci-unit-m.log
as_user "$m" "$VM/hooks/job-completed.sh" >/dev/null 2>&1
mem_peak_logged() {  # the holder logs within 5 s of job-completed; poll for this job's own record
  local t=0
  while [ "$t" -lt 30 ]; do
    journalctl -t pals-ci-job-mem --since "-5 min" --no-pager | grep -F "job=$mem_job " | grep -q 'machine_peak_mib=' && return 0
    sleep 0.5; t=$((t + 1))
  done
  return 1
}
check "the job's memory peak is logged under its own name" mem_peak_logged
kill "$m" 2>/dev/null

# 5. disk thresholds ---------------------------------------------------------------------------------
r="$(PALS_CI_FAKE_FREE_GB=20 pc_pressure_reason)";  check "free < MIN_FREE_GB is pressure ($r)" grep -q 'free=20GB<40GB' <<<"$r"
r="$(PALS_CI_FAKE_USED_PCT=90 pc_pressure_reason)"; check "used > MAX_USED_PCT is pressure ($r)" grep -q 'used=90%>85%' <<<"$r"
r="$(PALS_CI_FAKE_DOCKER_GB=40 pc_pressure_reason)"; check "docker > DOCKER_MAX_GB is pressure ($r)" grep -q 'docker=40GB>30GB' <<<"$r"
r="$(pc_pressure_reason)"; check "no pressure under the limits" [ -z "$r" ]
touch "$PALS_CI_RUN_DIR/host-pressure"; r="$(pc_pressure_reason)"; rm -f "$PALS_CI_RUN_DIR/host-pressure"
check "the host watchdog flag is pressure ($r)" grep -q 'host-disk-low' <<<"$r"
make_docker_objects
other="$(fake_worker)"; f="$(fake_worker)"
out="$(PALS_CI_FAKE_FREE_GB=20 as_user "$f" "$VM/hooks/job-started.sh" 2>&1)"
check "job-started under pressure runs the cleanup" grep -q 'disk pressure before the job' <<<"$out"
check "...but not docker while another job runs" grep -q 'docker cleanup skipped: 1 other job' <<<"$out"
check "...so the image is still there" have_image
as_user "$f" "$VM/hooks/job-completed.sh" >/dev/null 2>&1; kill "$other" 2>/dev/null; sleep 0.5
out="$(PALS_CI_FAKE_FREE_GB=20 as_user "$f" "$VM/hooks/job-started.sh" 2>&1)"
check "job-started under pressure with no other job prunes docker" bash -c '! docker image inspect pals-ci-unit:1 >/dev/null 2>&1'
as_user "$f" "$VM/hooks/job-completed.sh" >/dev/null 2>&1; kill "$f" 2>/dev/null

# 6. job-started removes the leftovers the old hook removed ----------------------------------------------
g="$(fake_worker)"
sudo -u "$U" mkdir -p "/home/$U/pytest-of-x" "/home/$U/actions-runner/_work/repo/repo"
sudo -u "$U" ln -sfn /tmp "/home/$U/actions-runner/_work/repo/pals-agent"
GITHUB_WORKSPACE="/home/$U/actions-runner/_work/repo/repo" as_user "$g" env GITHUB_WORKSPACE="/home/$U/actions-runner/_work/repo/repo" "$VM/hooks/job-started.sh" >/dev/null 2>&1
check "home pytest-* dirs removed at job start" [ ! -e "/home/$U/pytest-of-x" ]
check "pals-agent sibling symlink removed at job start" [ ! -L "/home/$U/actions-runner/_work/repo/pals-agent" ]
as_user "$g" "$VM/hooks/job-completed.sh" >/dev/null 2>&1; kill "$g" 2>/dev/null

# 7. file cleanup ages ------------------------------------------------------------------------------------
touch -d '3 days ago' /tmp/pals-ci-unit-old; touch /tmp/pals-ci-unit-new
sudo -u "$U" touch -d '10 days ago' "/home/$U/actions-runner/_diag/Runner_old.log"
sudo -u "$U" touch "/home/$U/actions-runner/_diag/Runner_new.log"
# The root cleanup only sees runner directories with a .runner file under /home.
out="$("$VM/cleanup.sh" --light --dry-run 2>&1)"
check "dry-run lists the old /tmp entry" grep -q 'would remove old /tmp entries /tmp/pals-ci-unit-old' <<<"$out"
check "dry-run keeps it" [ -e /tmp/pals-ci-unit-old ]
"$VM/cleanup.sh" --light >/dev/null 2>&1
check "old /tmp entry removed" [ ! -e /tmp/pals-ci-unit-old ]
check "new /tmp entry kept" [ -e /tmp/pals-ci-unit-new ]
check "old _diag log removed" [ ! -e "/home/$U/actions-runner/_diag/Runner_old.log" ]
check "new _diag log kept" [ -e "/home/$U/actions-runner/_diag/Runner_new.log" ]

# 8. health ---------------------------------------------------------------------------------------------
now=$(date +%s)
out="$("$VM/health.sh" --host-epoch "$now" 2>&1)"
check "health: clock OK against the host epoch" grep -q '^OK clock' <<<"$out"
check "health: docker OK" grep -q '^OK docker: responding' <<<"$out"
out="$(PALS_CI_FAKE_NOW=$((now + 30)) "$VM/health.sh" --host-epoch "$now" 2>&1)"; rc=$?
check "health: 30 s drift is FAIL (exit $rc)" bash -c 'grep -q "^FAIL clock: 30s off host" <<<"$1" && [ "$2" = 1 ]' _ "$out" "$rc"
out="$(PALS_CI_FAKE_NOW=$((now + 30)) "$VM/health.sh" --fix --host-epoch "$now" 2>&1)"
check "health --fix does not try to set the shared clock from inside a machine" bash -c '! grep -q "^FIXED clock" <<<"$1"' _ "$out"
out="$("$VM/health.sh" 2>&1)"
check "health: without a host epoch the clock is compared coarsely with api.github.com" grep -qE '(OK|WARN) clock: .*github' <<<"$out"

echo "---- $pass passed, $failn failed"
[ "$failn" = 0 ]
