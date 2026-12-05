#!/bin/bash
# Tests of the macOS side that can run on any Mac with OrbStack, against a DISPOSABLE machine (pals-ci-selftest*)
# that has been provisioned (tests/selftest.sh does that). State and notifications go to a temporary directory;
# launchd is not touched (the plist is only rendered and linted).
#
# usage: tests/host-unit.sh MACHINE
set -u
M="${1:?machine}"
case "$M" in pals-ci-selftest*) ;; *) echo "refusing: $M is not a pals-ci-selftest machine" >&2; exit 1 ;; esac
HERE="$(cd "$(dirname "$0")/.." && pwd)"
T="$(mktemp -d)"
export PALS_CI_HOME="$HERE" PALS_CI_HOST_STATE="$T/state" PALS_CI_HOST_CONF="$T/conf"
mkdir -p "$PALS_CI_HOST_CONF"
printf 'NOTIFY_CMD='\''cat >> %s/sent'\''\n' "$T" > "$PALS_CI_HOST_CONF/notify.conf"
WD="$HERE/host/ci-watchdog.sh"
pass=0; failn=0
ok() { echo "PASS $*"; pass=$((pass + 1)); }
bad() { echo "FAIL $*"; failn=$((failn + 1)); }
check() { local d="$1"; shift; if "$@"; then ok "$d"; else bad "$d"; fi; }
trap 'rm -rf "$T"' EXIT
sent() { cat "$T/sent" 2>/dev/null; }

# 1. plist -----------------------------------------------------------------------------------------
"$HERE/host/install-watchdog.sh" --render-only "$T/wd.plist" >/dev/null
check "rendered launchd plist passes plutil -lint" plutil -lint "$T/wd.plist"
check "plist runs the watchdog from this toolkit" grep -q "$HERE/host/ci-watchdog.sh" "$T/wd.plist"
check "plist: every 300 s and at load" bash -c "plutil -extract StartInterval raw '$T/wd.plist' | grep -qx 300 && plutil -extract RunAtLoad raw '$T/wd.plist' | grep -qx true"

# 2. dry run ------------------------------------------------------------------------------------------
out="$("$WD" --dry-run --machines "$M" 2>&1)"
check "dry run checks the machine's health" grep -q "$M: OK docker: responding" <<<"$out"
check "dry run ends ok" grep -q 'run finished: ok' <<<"$out"
check "dry run wrote no state" [ ! -e "$PALS_CI_HOST_STATE/last-status" ]

out="$(PALS_CI_TEST_EPOCH_OFFSET=-40 "$WD" --dry-run --machines "$M" 2>&1)"
check "dry run: a 40 s clock drift is planned to be fixed through OrbStack's docker" grep -q 'dry-run: would set the VM clock' <<<"$out"

# 3. host disk guard: clean -> pause -> refuse, notification once, recovery ------------------------------
runner_units() { orb -m "$M" -u root bash -c 'systemctl list-units --all --type=service "actions.runner.*" --no-legend --plain | awk "{print \$3}"' ; }
PALS_CI_FAKE_HOST_FREE_GB=70 "$WD" --machines "$M" >/dev/null 2>&1; rc=$?
check "70 GB free (< 80): cleanup only, a problem is reported (exit $rc)" [ "$rc" = 1 ]
check "...the machine got the pressure flag" orb -m "$M" -u root test -f /run/pals-ci/host-pressure
check "...the aggressive cleanup ran in the machine" grep -q "aggressive cleanup in $M" "$PALS_CI_HOST_STATE/watchdog.log"
check "...runners keep running" bash -c "! grep -q inactive <<<\"$(runner_units)\""
check "...the owner was notified" grep -q 'host disk: only 70GB free after cleanup' "$T/sent"
n1="$(sent | grep -c 'host disk')"
PALS_CI_FAKE_HOST_FREE_GB=69 "$WD" --machines "$M" >/dev/null 2>&1
check "the same problem (other number) is not sent again within 6 h" [ "$(sent | grep -c 'host disk')" = "$n1" ]
PALS_CI_FAKE_HOST_FREE_GB=40 "$WD" --machines "$M" >/dev/null 2>&1
check "40 GB free (< 50): idle runners are paused" bash -c "grep -q inactive <<<\"$(runner_units)\" && [ \"\$(orb -m '$M' -u root /opt/pals-ci/vm/pause.sh status)\" = pause ]"
check "...and the owner is told" grep -q 'runners paused, jobs wait on GitHub' "$T/sent"
out="$(orb -m "$M" -u root /opt/pals-ci/vm/health.sh --fix --host-epoch "$(date +%s)")"
check "...health --fix does not restart paused runners" bash -c "grep -q 'paused by the disk guard' <<<\"\$1\" && grep -q inactive <<<\"$(runner_units)\"" _ "$out"
PALS_CI_FAKE_HOST_FREE_GB=55 "$WD" --machines "$M" >/dev/null 2>&1
check "55 GB free: still paused (resume needs 60 GB)" [ "$(orb -m "$M" -u root /opt/pals-ci/vm/pause.sh status)" = pause ]
PALS_CI_FAKE_HOST_FREE_GB=20 "$WD" --machines "$M" >/dev/null 2>&1
check "20 GB free (< 30): new jobs are refused" [ "$(orb -m "$M" -u root /opt/pals-ci/vm/pause.sh status)" = refuse ]
check "...and the owner is told" grep -q 'new jobs refused' "$T/sent"
"$WD" --machines "$M" >/dev/null 2>&1; rc=$?
check "back to normal (exit $rc)" [ "$rc" = 0 ]
check "...runners resumed" bash -c "[ \"\$(orb -m '$M' -u root /opt/pals-ci/vm/pause.sh status)\" = running ] && ! grep -q inactive <<<\"$(runner_units)\""
check "...recovery is notified" grep -q 'recovered: all CI machines healthy' "$T/sent"
check "...the pressure flag is cleared" bash -c "! orb -m '$M' -u root test -f /run/pals-ci/host-pressure"
PALS_CI_FAKE_HOST_FREE_GB=70 "$WD" --machines "$M" >/dev/null 2>&1
check "after a recovery the problem is news again" [ "$(sent | grep -c 'after cleanup')" -ge 2 ]
"$WD" --machines "$M" >/dev/null 2>&1

# 4. one run at a time ------------------------------------------------------------------------------
mkdir -p "$PALS_CI_HOST_STATE/watchdog.lock"; sleep 300 & sp=$!; echo "$sp" > "$PALS_CI_HOST_STATE/watchdog.lock/pid"
"$WD" --machines "$M" >/dev/null 2>&1
check "a run is skipped while the previous one is alive" grep -q "previous run (pid $sp) still active" "$PALS_CI_HOST_STATE/watchdog.log"
kill "$sp"; wait "$sp" 2>/dev/null
"$WD" --machines "$M" >/dev/null 2>&1
check "a stale lock is taken over" grep -q "removing stale lock of pid $sp" "$PALS_CI_HOST_STATE/watchdog.log"

# 5. log rotation ------------------------------------------------------------------------------------
head -c 1100000 /dev/zero | tr '\0' x > "$PALS_CI_HOST_STATE/watchdog.log"
"$WD" --machines "$M" >/dev/null 2>&1
check "a log over 1 MB is rotated" bash -c "[ -f '$PALS_CI_HOST_STATE/watchdog.log.1' ] && [ \$(stat -f %z '$PALS_CI_HOST_STATE/watchdog.log') -lt 100000 ]"

# 6. a stopped machine is started again --------------------------------------------------------------
orb stop "$M" >/dev/null 2>&1
"$WD" --machines "$M" >/dev/null 2>&1
check "the watchdog starts a stopped machine" [ "$(orb list | awk -v m="$M" '$1==m {print $2}')" = running ]
check "...and logs it" grep -q "machine $M is stopped; starting it" "$PALS_CI_HOST_STATE/watchdog.log"

echo "---- $pass passed, $failn failed"
[ "$failn" = 0 ]
