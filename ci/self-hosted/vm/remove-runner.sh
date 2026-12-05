#!/usr/bin/env bash
# Removes a runner's service, files and Linux user from this machine. Run as root.
# The GitHub side is removed first by the caller (bin/ci-mini: DELETE /repos/<repo>/actions/runners/<id>), so no
# removal token is needed here. Nothing in the runner-owned directory is executed or trusted: the service is found in
# the root-owned unit files and stopped with systemctl.
#
# usage: remove-runner.sh LINUX_USER [--keep-user]
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib.sh
. "$here/lib.sh"
[ $# -ge 1 ] || { sed -n '7p' "$0" >&2; exit 2; }
user="$1"; keep_user=0; [ "${2:-}" = --keep-user ] && keep_user=1
[[ "$user" =~ ^[a-z][a-z0-9-]{0,30}$ ]] || { echo "remove-runner.sh: bad user name $user" >&2; exit 2; }
[ "$(id -u)" = 0 ] || { echo "remove-runner.sh: run as root" >&2; exit 1; }
dir="/home/$user/actions-runner"
if pgrep -f -- "^$dir/bin/Runner[.]Worker( |$)" >/dev/null; then
  echo "remove-runner.sh: $user is running a job; try again when it ends" >&2; exit 3
fi
unit="$(pc_runner_unit "$dir")"
if [ -n "$unit" ]; then
  [[ "$unit" =~ ^actions\.runner\.[A-Za-z0-9_.-]+\.service$ ]] || { echo "remove-runner.sh: unexpected unit $unit" >&2; exit 1; }
  systemctl disable --now "$unit" >/dev/null 2>&1 || true
  rm -f "/etc/systemd/system/$unit"
  rm -rf "/etc/systemd/system/$unit.d"
  systemctl daemon-reload
  echo "[remove-runner] service $unit removed"
fi
if [ "$keep_user" = 1 ]; then
  runuser -u "$user" -- rm -f "$dir/.runner" "$dir/.credentials" "$dir/.credentials_rsaparams" "$dir/.service"
  echo "[remove-runner] registration files of $user removed (user kept)"
elif id "$user" >/dev/null 2>&1; then
  for _ in 1 2 3 4 5 6 7 8 9 10; do
    pkill -KILL -u "$user" >/dev/null 2>&1 || break
    sleep 1
  done
  userdel -r "$user" >/dev/null 2>&1 || true
  if id "$user" >/dev/null 2>&1; then echo "remove-runner.sh: could not delete user $user" >&2; exit 1; fi
  rm -rf "/home/${user:?}"
  rm -f "/etc/sudoers.d/$user"
  echo "[remove-runner] user $user and its home removed"
fi
