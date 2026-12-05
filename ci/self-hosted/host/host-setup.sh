#!/bin/bash
# One-time setup of the macOS CI host. The OWNER runs it once, at the Mac mini (or over ssh -t), with sudo:
#     sudo ~/pals-ci/host/host-setup.sh
# It changes only what is listed below and prints the rest for the owner to decide.
#   power:     never sleep (system and disk), restart after a power failure, wake on network; display sleep untouched
#   spotlight: do not index OrbStack's data or the pals-ci state
#   OrbStack:  start at login, VM memory 8 GiB, 4 CPUs (16 GB M1 already swapping 4 of 5 GB, 2026-12-05) (as the logged-in user; OrbStack must be installed)
# Not changed (printed with advice): automatic login, FileVault, software update schedule.
#
# usage: sudo host-setup.sh [--dry-run] [--memory-mib N] [--cpus N]
set -u
dry=0; mem=8192; cpus=4
while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) dry=1 ;;
    --memory-mib) mem="${2:?}"; shift ;;
    --cpus) cpus="${2:?}"; shift ;;
    -h|--help) sed -n '2,11p' "$0"; exit 0 ;;
    *) echo "host-setup.sh: unknown argument $1" >&2; exit 2 ;;
  esac
  shift
done
if [ "$dry" = 0 ] && [ "$(id -u)" != 0 ]; then echo "run with sudo (or --dry-run)" >&2; exit 1; fi
user="${SUDO_USER:-$(id -un)}"
uhome="$(dscl . -read "/Users/$user" NFSHomeDirectory 2>/dev/null | awk '{print $2}')"; uhome="${uhome:-$HOME}"
run() { if [ "$dry" = 1 ]; then echo "dry-run: $*"; else echo "+ $*"; "$@" || echo "  (failed, continuing)"; fi; }
as_user() { if [ "$(id -u)" = 0 ]; then sudo -u "$user" -H "$@"; else "$@"; fi; }
ORB="$(PATH="$uhome/.orbstack/bin:/Applications/OrbStack.app/Contents/MacOS/bin:/opt/homebrew/bin:/usr/local/bin:$PATH" command -v orb || true)"

echo "== power"
run pmset -a sleep 0
run pmset -a disksleep 0
run pmset -a autorestart 1
run pmset -a womp 1
run pmset -a powernap 0
run systemsetup -setrestartpowerfailure on
echo "  display sleep is left as is ($(pmset -g | awk '/ displaysleep/ {print $2}') min); it does not stop CI."

echo "== spotlight"
for d in "$uhome/Library/Group Containers/HUAQ24HBR6.dev.orbstack" "$uhome/.orbstack" "$uhome/.local/state/pals-ci"; do
  [ -d "$d" ] || continue
  run touch "$d/.metadata_never_index"
done
echo "  (System Settings > Spotlight > Search Privacy can also exclude these folders; there is no command for that list.)"

echo "== OrbStack (as $user)"
if [ -z "$ORB" ]; then
  echo "  OrbStack is not installed. As $user (not root): brew install --cask orbstack, open it once, then run this again."
else
  run as_user "$ORB" config set app.start_at_login true
  run as_user "$ORB" config set memory_mib "$mem"
  run as_user "$ORB" config set cpu "$cpus"
  echo "  memory and CPU limits apply after OrbStack restarts: as $user run 'orb stop' then 'orb start'"
  echo "  (do it now, before create-machines, or later when no CI job runs)."
fi

echo "== decide yourself (not changed by this script)"
auto="$(defaults read /Library/Preferences/com.apple.loginwindow autoLoginUser 2>/dev/null || echo none)"
fv="$(fdesetup status 2>/dev/null | head -1)"
echo "  automatic login: $auto"
echo "  FileVault: ${fv:-unknown}"
cat <<'EOF'
  OrbStack and the watchdog run in the user's login session. After a power failure or an update reboot, CI comes back
  by itself only with automatic login, and macOS allows automatic login only with FileVault off.
    - keep FileVault on: after every reboot someone must log in at the Mac mini (or via Screen Sharing) before CI runs;
    - or turn FileVault off and enable automatic login for this user (System Settings > Users & Groups), accepting that
      the disk is not encrypted at rest.
EOF
echo "  software update: $(softwareupdate --schedule 2>/dev/null | head -1)"
echo "  Automatic macOS installs reboot the Mac; with FileVault on, CI then waits for a login."
echo "done."
