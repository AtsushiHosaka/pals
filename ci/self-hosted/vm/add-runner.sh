#!/usr/bin/env bash
# Registers one persistent GitHub Actions runner in this machine and installs it as a systemd service.
# Idempotent: an existing registration with the same name and repository is kept (service, hooks and drop-in are
# re-applied); a different existing registration is an error. Run as root after provision.sh.
#
# usage: add-runner.sh OWNER/REPO RUNNER_NAME CUSTOM_LABELS LINUX_USER [--docker yes|no] [--sudo yes|no] [--replace]
#   The registration token is read from stdin (one line). It is never printed or written to a file; it is passed to
#   the runner's config.sh as an argument for the few seconds of registration (visible to root in `ps` only).
#   --replace  take over a runner of the same name that GitHub still lists (offline). bin/ci-mini passes it only
#              when GitHub shows that name offline, so an online runner elsewhere is never stolen.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib.sh
. "$here/lib.sh"
[ $# -ge 4 ] || { sed -n '5,9p' "$0" >&2; exit 2; }
repo="$1"; name="$2"; labels="$3"; user="$4"; shift 4
want_docker=no; want_sudo=no; replace=0
while [ $# -gt 0 ]; do
  case "$1" in
    --docker) want_docker="${2:?}"; shift ;;
    --sudo) want_sudo="${2:?}"; shift ;;
    --replace) replace=1 ;;
    *) echo "add-runner.sh: unknown argument $1" >&2; exit 2 ;;
  esac
  shift
done
[ "$(id -u)" = 0 ] || { echo "add-runner.sh: run as root" >&2; exit 1; }
[[ "$repo" =~ ^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$ ]] || { echo "add-runner.sh: bad repository $repo" >&2; exit 2; }
[[ "$name" =~ ^[A-Za-z0-9_.-]+$ ]] || { echo "add-runner.sh: bad runner name $name" >&2; exit 2; }
[[ "$user" =~ ^[a-z][a-z0-9-]{0,30}$ ]] || { echo "add-runner.sh: bad user name $user" >&2; exit 2; }
[[ "$labels" =~ ^[A-Za-z0-9_.,-]+$ ]] || { echo "add-runner.sh: bad labels $labels" >&2; exit 2; }
say() { echo "[add-runner $name] $*"; }

version="${RUNNER_VERSION:-2.338.2}"
tarball="/opt/pals-ci-cache/actions-runner-linux-arm64-$version.tar.gz"
[ -f "$tarball" ] || { echo "add-runner.sh: $tarball missing; run provision.sh first" >&2; exit 1; }
home="/home/$user"; dir="$home/actions-runner"; url="https://github.com/$repo"

# 1. user -------------------------------------------------------------------------------------
if ! id "$user" >/dev/null 2>&1; then
  useradd --create-home --shell /bin/bash "$user"; say "user $user created"
fi
[ -d "$home" ] || { install -d -o "$user" -g "$user" -m 0750 "$home"; cp -rT /etc/skel "$home" 2>/dev/null; chown -R "$user:$user" "$home"; }
chmod 750 "$home"
usermod -aG "$PALS_CI_GROUP" "$user"
if [ "$want_docker" = yes ]; then usermod -aG docker "$user"; else gpasswd -d "$user" docker >/dev/null 2>&1 || true; fi
if [ "$want_sudo" = yes ]; then
  echo "$user ALL=(ALL) NOPASSWD:ALL" > "/etc/sudoers.d/$user.tmp"; chmod 0440 "/etc/sudoers.d/$user.tmp"
  visudo -cf "/etc/sudoers.d/$user.tmp" >/dev/null && mv "/etc/sudoers.d/$user.tmp" "/etc/sudoers.d/$user"
else
  rm -f "/etc/sudoers.d/$user"
fi

# 2. registration ----------------------------------------------------------------------------
if [ -f "$dir/.runner" ]; then
  have_name="$(pc_runner_name "$dir")"; have_url="$(pc_runner_url "$dir")"
  if [ "$have_name" != "$name" ] || [ "$have_url" != "$url" ]; then
    echo "add-runner.sh: $dir is already registered as '$have_name' for $have_url, not '$name' for $url." >&2
    echo "  Remove it first (vm/remove-runner.sh) or pick another Linux user." >&2
    exit 3
  fi
  say "already registered ($have_url); keeping it"
  # Drain stdin so the caller's token pipe closes cleanly.
  cat >/dev/null || true
else
  IFS= read -r token || true
  [ -n "${token:-}" ] || { echo "add-runner.sh: no registration token on stdin" >&2; exit 2; }
  if [ ! -x "$dir/config.sh" ]; then
    install -d -o "$user" -g "$user" -m 0755 "$dir"
    runuser -u "$user" -- tar -xzf "$tarball" -C "$dir"
    say "runner $version unpacked"
  fi
  "$dir/bin/installdependencies.sh" >/dev/null 2>&1 || true
  args=(--unattended --url "$url" --name "$name" --labels "$labels" --work _work)
  [ "$replace" = 1 ] && args+=(--replace)
  # Runner auto-update stays on: GitHub refuses runners that fall too far behind.
  # runuser, not sudo: sudo writes the whole command line (with the token) to the journal.
  ( cd "$dir" && runuser -u "$user" -- ./config.sh "${args[@]}" --token "$token" ) >/tmp/pals-ci-config-$$.log 2>&1 || {
    sed 's/[A-Z0-9]\{29,\}/<redacted>/g' /tmp/pals-ci-config-$$.log >&2; rm -f /tmp/pals-ci-config-$$.log
    echo "add-runner.sh: config.sh failed" >&2; exit 1; }
  rm -f /tmp/pals-ci-config-$$.log
  unset token
  say "registered for $url with labels $labels"
fi

# 3. environment and hooks ---------------------------------------------------------------------
envfile="$dir/.env"
touch "$envfile"; chown "$user:$user" "$envfile"
set_env() {
  if grep -q "^$1=" "$envfile"; then sed -i "s|^$1=.*|$1=$2|" "$envfile"; else echo "$1=$2" >> "$envfile"; fi
}
set_env LANG en_US.UTF-8
set_env ACTIONS_RUNNER_HOOK_JOB_STARTED "$PALS_CI_ROOT/vm/hooks/job-started.sh"
set_env ACTIONS_RUNNER_HOOK_JOB_COMPLETED "$PALS_CI_ROOT/vm/hooks/job-completed.sh"

# 4. systemd service + drop-in -------------------------------------------------------------------
if [ ! -f "$dir/.service" ] || ! systemctl cat "$(cat "$dir/.service")" >/dev/null 2>&1; then
  ( cd "$dir" && ./svc.sh install "$user" >/dev/null )
  say "service installed: $(cat "$dir/.service")"
fi
unit="$(cat "$dir/.service")"
mkdir -p "/etc/systemd/system/$unit.d"
if ! cmp -s "$here/systemd/runner-dropin.conf" "/etc/systemd/system/$unit.d/10-pals-ci.conf" 2>/dev/null; then
  install -m 0644 "$here/systemd/runner-dropin.conf" "/etc/systemd/system/$unit.d/10-pals-ci.conf"
  systemctl daemon-reload
fi
systemctl enable "$unit" >/dev/null 2>&1
if systemctl is-active --quiet "$unit"; then
  # .env and the drop-in are read at start; restart only while this runner has no job.
  if ! pgrep -f -- "^$dir/bin/Runner[.]Worker( |$)" >/dev/null; then systemctl restart "$unit"; fi
else
  systemctl start "$unit"
fi
say "service $unit: $(systemctl is-active "$unit")"
