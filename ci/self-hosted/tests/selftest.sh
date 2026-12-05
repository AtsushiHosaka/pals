#!/bin/bash
# End-to-end self test on THIS Mac with a disposable OrbStack machine. Touches nothing else: it never runs
# `orb config set`, never touches other machines, and registers one runner on AtsushiHosaka/pals-infra with a unique
# label no workflow uses (pals-ci-selftest-<random>), removed again at the end.
#   1. create pals-ci-selftest (2 CPUs, 3 GiB, 20 GiB)       5. register the test runner (bin/ci-mini register)
#   2. provision it twice (bin/ci-mini, idempotency)           6. host-side tests (watchdog, notify, launchd plist)
#   3. lint (bash -n, plist, shellcheck in the machine)       7. register again (idempotent), deregister
#   4. vm unit tests (slots, prune refusal, thresholds, health) 8. orb delete the machine (also on failure)
# usage: tests/selftest.sh [--keep]   (--keep leaves the machine and runner for inspection; remove them yourself)
set -u
HERE="$(cd "$(dirname "$0")/.." && pwd)"
M=pals-ci-selftest
REPO=AtsushiHosaka/pals-infra
R="$(openssl rand -hex 3)"; NAME="$M-$R"
T="$(mktemp -d)"
keep=0; [ "${1:-}" = --keep ] && keep=1
export CI_MINI_HOST=local CI_MINI_MACHINES_FILE="$T/machines.conf" CI_MINI_RUNNERS_FILE="$T/runners.conf"
echo "$M 2 3072 20 2" > "$CI_MINI_MACHINES_FILE"
echo "$M $REPO $NAME $NAME $M yes no" > "$CI_MINI_RUNNERS_FILE"
results=""
step() { echo; echo "===== $*"; }
record() { results="$results$1|$2
"; }

finish() {
  if [ "$keep" = 0 ]; then
    step "cleanup"
    id="$(gh api "repos/$REPO/actions/runners" --jq ".runners[] | select(.name==\"$NAME\") | .id" 2>/dev/null)"
    [ -n "$id" ] && gh api -X DELETE "repos/$REPO/actions/runners/$id" && echo "deleted runner $NAME on GitHub"
    # only a machine this run created
    [ "$created" = 1 ] && orb list | awk '{print $1}' | grep -qx "$M" && orb delete -f "$M" && echo "deleted machine $M"
  fi
  rm -rf "$T"
  echo; echo "===== summary"; printf '%s' "$results" | awk -F'|' '{printf "  %-6s %s\n", $1, $2}'
}
orb list | awk '{print $1}' | grep -qx "$M" && { echo "$M already exists; delete it first (orb delete $M)"; exit 1; }
created=0
trap finish EXIT
step "1. create $M"
created=1
orb create --isolated --cpus 2 --memory 3G --disk 20G --user pals-ci ubuntu:noble "$M" >/dev/null && record PASS "create machine" || { record FAIL "create machine"; exit 1; }
step "2. provision (twice)"
"$HERE/bin/ci-mini" provision "$M" && record PASS "provision" || { record FAIL "provision"; exit 1; }
out="$("$HERE/bin/ci-mini" provision "$M" 2>&1)"; echo "$out" | tail -3
if echo "$out" | grep -q 'packages: all present' && ! echo "$out" | grep -qE 'engine restarted|capped at'; then record PASS "provision is idempotent"; else record FAIL "provision is idempotent"; fi
step "3. lint"
"$HERE/tests/lint.sh" "$M" && record PASS "lint (bash -n, plist, shellcheck)" || record FAIL "lint"
step "4. vm unit tests"
out="$(orb -m "$M" -u root bash -s < "$HERE/tests/vm-unit.sh" 2>&1)"; echo "$out" | grep -E '^(PASS|FAIL|----)'
echo "$out" | grep -q -- '---- .* 0 failed' && record PASS "vm unit tests ($(echo "$out" | grep -c '^PASS') cases)" || record FAIL "vm unit tests"
step "5. register $NAME on $REPO"
"$HERE/bin/ci-mini" register && record PASS "register + online + labels" || { record FAIL "register"; exit 1; }
orb -m "$M" -u root bash -c 'journalctl --no-pager | grep -q -- "--token"' && record FAIL "token absent from the machine journal" || record PASS "token absent from the machine journal"
out="$(orb -m "$M" -u root /opt/pals-ci/vm/health.sh --host-epoch "$(date +%s)")"; echo "$out"
echo "$out" | grep -q "^OK runner $NAME: active" && record PASS "health sees the live runner" || record FAIL "health sees the live runner"
step "6. host-side tests"
"$HERE/tests/host-unit.sh" "$M" && record PASS "host-side tests (watchdog, notify, plist)" || record FAIL "host-side tests"
step "7. idempotent register, deregister"
out="$("$HERE/bin/ci-mini" register 2>&1)"; echo "$out" | tail -3
echo "$out" | grep -q 'already registered' && record PASS "register again keeps the runner" || record FAIL "register again keeps the runner"
"$HERE/bin/ci-mini" deregister "$NAME" && record PASS "deregister" || record FAIL "deregister"
[ -z "$(gh api "repos/$REPO/actions/runners" --jq ".runners[] | select(.name==\"$NAME\") | .id")" ] \
  && record PASS "runner gone from GitHub" || record FAIL "runner gone from GitHub"
printf '%s' "$results" | grep -q '^FAIL' && exit 1
exit 0
