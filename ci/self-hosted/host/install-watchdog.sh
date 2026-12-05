#!/bin/bash
# Installs (or re-installs) the watchdog launch agent for the logged-in user. No sudo.
# usage: install-watchdog.sh [--render-only FILE] [--uninstall]
#   --render-only FILE  write the rendered plist to FILE and stop (used by tests)
set -eu
# shellcheck source=common.sh
. "$(cd "$(dirname "$0")" && pwd)/common.sh"
LABEL=dev.pals.ci-watchdog
dest="$HOME/Library/LaunchAgents/$LABEL.plist"
render() {
  sed -e "s|@PALS_CI_HOME@|$PALS_CI_HOME|g" -e "s|@HOME@|$HOME|g" "$PALS_CI_HOME/host/launchd/$LABEL.plist.in" > "$1"
  plutil -lint "$1" >/dev/null
}
case "${1:-}" in
  --render-only) render "${2:?file}"; echo "rendered $2"; exit 0 ;;
  --uninstall)
    launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
    rm -f "$dest"; echo "watchdog removed"; exit 0 ;;
esac
mkdir -p "$HOME/Library/LaunchAgents" "$PALS_CI_HOST_STATE" "$PALS_CI_HOST_CONF"
chmod +x "$PALS_CI_HOME/host/"*.sh
tmp="$(mktemp)"; render "$tmp"; mv "$tmp" "$dest"; chmod 0644 "$dest"
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
# The gui domain exists only while the user is logged in at the screen (auto-login keeps it after a reboot).
if ! launchctl bootstrap "gui/$(id -u)" "$dest" 2>/dev/null; then
  echo "launchctl bootstrap gui/$(id -u) failed: is $(id -un) logged in on the Mac's screen? The agent loads at the next login." >&2
  exit 1
fi
echo "watchdog installed: $dest (every 300 s, log $PALS_CI_HOST_STATE/watchdog.log)"
[ -r "$PALS_CI_HOST_CONF/notify.conf" ] || echo "note: no $PALS_CI_HOST_CONF/notify.conf yet; problems are only logged (see README: 通知)"
