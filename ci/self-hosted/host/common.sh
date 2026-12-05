#!/bin/bash
# Shared helpers for the macOS side (CI host). Sourced. Written for macOS /bin/bash 3.2: no associative arrays,
# no mapfile, no ${var,,}.

PALS_CI_HOME="${PALS_CI_HOME:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
PALS_CI_MACHINES_FILE="${PALS_CI_MACHINES_FILE:-$PALS_CI_HOME/config/machines.conf}"
PALS_CI_RUNNERS_FILE="${PALS_CI_RUNNERS_FILE:-$PALS_CI_HOME/config/runners.conf}"
PALS_CI_HOST_STATE="${PALS_CI_HOST_STATE:-$HOME/.local/state/pals-ci}"
PALS_CI_HOST_CONF="${PALS_CI_HOST_CONF:-$HOME/.config/pals-ci}"
# launchd and non-interactive ssh start with a short PATH without orb (seen on the Mac mini, 2026-12-05):
# name OrbStack's own directories explicitly.
PATH="$HOME/.orbstack/bin:/Applications/OrbStack.app/Contents/MacOS/bin:/Applications/OrbStack.app/Contents/MacOS/xbin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:$PATH"
export PATH

# Non-comment, non-empty lines of a config file.
conf_rows() { grep -vE '^[[:space:]]*(#|$)' "$1"; }
machine_names() { conf_rows "$PALS_CI_MACHINES_FILE" | awk '{print $1}'; }
machine_field() {  # machine_field <name> <column 2..5>
  conf_rows "$PALS_CI_MACHINES_FILE" | awk -v m="$1" -v c="$2" '$1==m {print $c}'
}

# run_timeout <seconds> <command...>: macOS has no timeout(1); perl's alarm ends the command.
run_timeout() {
  local s="$1"; shift
  perl -e 'alarm shift; exec @ARGV or die "exec: $!"' "$s" "$@"
}

orb_state() {  # running / stopped / missing
  local s
  s="$(orb list 2>/dev/null | awk -v m="$1" '$1==m {print $2}')"
  printf '%s\n' "${s:-missing}"
}

# Copy config/ and vm/ into /opt/pals-ci of a machine (whole-directory swap; stdin carries a tar stream).
push_to_machine() {
  local m="$1"
  COPYFILE_DISABLE=1 tar --no-xattrs --no-mac-metadata -C "$PALS_CI_HOME" -cf - config vm | orb -m "$m" -u root bash -c '
    set -e
    rm -rf /opt/pals-ci.new && mkdir -p /opt/pals-ci.new && tar -C /opt/pals-ci.new -xf - --no-same-owner
    chmod 0755 /opt/pals-ci.new/vm/*.sh /opt/pals-ci.new/vm/hooks/*.sh
    rm -rf /opt/pals-ci.old; if [ -d /opt/pals-ci ]; then mv /opt/pals-ci /opt/pals-ci.old; fi
    mv /opt/pals-ci.new /opt/pals-ci; rm -rf /opt/pals-ci.old'
}
