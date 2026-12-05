#!/bin/bash
# Static checks. Runs on macOS without installing anything:
#   - bash -n of every script with macOS /bin/bash 3.2 (host/ and bin/ must run there);
#   - plutil -lint of the rendered launchd plist;
#   - shellcheck: local binary if present, otherwise inside MACHINE (Ubuntu's shellcheck from apt) when given.
# usage: tests/lint.sh [MACHINE]
set -u
HERE="$(cd "$(dirname "$0")/.." && pwd)"
cd "$HERE" || exit 1
rc=0
files="bin/ci-mini $(ls host/*.sh vm/*.sh vm/hooks/*.sh tests/*.sh)"
for f in $files; do
  /bin/bash -n "$f" || { echo "FAIL bash -n $f"; rc=1; }
done
[ "$rc" = 0 ] && echo "PASS bash -n (macOS /bin/bash $BASH_VERSION) on $(echo "$files" | wc -w | tr -d ' ') scripts"
# bash 3.2 has no associative arrays, mapfile or ${x,,}; the macOS-side scripts must not use them.
if grep -nE 'declare -A|mapfile|readarray|\$\{[A-Za-z_]+,,\}|\$\{[A-Za-z_]+\^\^\}' bin/ci-mini host/*.sh | grep -vE '^[^:]+:[0-9]+:[[:space:]]*#'; then
  echo "FAIL bash 4+ features in macOS-side scripts"; rc=1
else
  echo "PASS no bash 4+ features in bin/ and host/"
fi
tmp="$(mktemp)"; trap 'rm -f "$tmp"' EXIT
if host/install-watchdog.sh --render-only "$tmp" >/dev/null && plutil -lint "$tmp" >/dev/null; then echo "PASS launchd plist lint"
else echo "FAIL launchd plist lint"; rc=1; fi
if command -v shellcheck >/dev/null 2>&1; then
  # shellcheck disable=SC2086
  shellcheck -x -S warning $files && echo "PASS shellcheck (local)" || rc=1
elif [ -n "${1:-}" ]; then
  # shellcheck disable=SC2086
  COPYFILE_DISABLE=1 tar --no-xattrs --no-mac-metadata -cf - $files | orb -m "$1" -u root bash -c '
    command -v shellcheck >/dev/null || DEBIAN_FRONTEND=noninteractive apt-get install -y -qq shellcheck >/dev/null 2>&1
    d=$(mktemp -d); tar -C "$d" -xf - && cd "$d" && shellcheck -x -S warning $(find . -type f -name "*.sh" -o -type f -name ci-mini)
    r=$?; rm -rf "$d"; exit $r' && echo "PASS shellcheck (in $1)" || { echo "FAIL shellcheck"; rc=1; }
else
  echo "SKIP shellcheck (not installed; give a disposable machine name to run it there)"
fi
exit $rc
