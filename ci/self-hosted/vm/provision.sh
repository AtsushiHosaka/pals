#!/usr/bin/env bash
# Prepares one CI machine (Ubuntu 24.04 arm64 OrbStack machine). Idempotent: running it again only fixes drift.
# Run as root inside the machine, with this directory installed at /opt/pals-ci/vm (bin/ci-mini does both).
#
# usage: provision.sh [--max-jobs N] [--skip-apt]
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib.sh
. "$here/lib.sh"
max_jobs=""; skip_apt=0
while [ $# -gt 0 ]; do
  case "$1" in
    --max-jobs) max_jobs="${2:?}"; shift ;;
    --skip-apt) skip_apt=1 ;;
    -h|--help) sed -n '2,5p' "$0"; exit 0 ;;
    *) echo "provision.sh: unknown argument $1" >&2; exit 2 ;;
  esac
  shift
done
[ "$(id -u)" = 0 ] || { echo "provision.sh: run as root" >&2; exit 1; }
say() { echo "[provision] $*"; }

RUNNER_VERSION="${RUNNER_VERSION:-2.338.2}"
RUNNER_SHA256="${RUNNER_SHA256:-670adb2f268fe21dcbb58b3db0e0aa9d5b3bddfe2c651481336e561ff86de945}"
RUNNER_CACHE=/opt/pals-ci-cache

# What the current runners have (apt-mark showmanual on the old machines, 2026-12-05) minus the base image.
# Node, Python toolchains and uv come from the workflows' setup-* actions into _work/_tool.
PACKAGES=(
  docker.io git jq curl ca-certificates unzip zstd xz-utils build-essential python3 python3-venv python3-pip
  util-linux procps locales language-pack-en
  libicu74 libnss3 libgbm1 libasound2t64 libatk1.0-0t64 libatk-bridge2.0-0t64 libcups2t64 libxkbcommon0
  libxcomposite1 libxdamage1 libxrandr2 libpango-1.0-0 libcairo2 xvfb
  fonts-liberation fonts-noto-color-emoji fonts-ipafont-gothic fonts-wqy-zenhei fonts-unifont fonts-freefont-ttf
  fonts-tlwg-loma-otf xfonts-cyrillic xfonts-scalable
  # pals-api OCR tests run the same Tesseract and language data as the API image (pals-api/Dockerfile).
  tesseract-ocr tesseract-ocr-eng tesseract-ocr-jpn tesseract-ocr-chi-sim tesseract-ocr-chi-tra
)

# 1. packages ---------------------------------------------------------------------------------
if [ "$skip_apt" = 0 ]; then
  missing=()
  for p in "${PACKAGES[@]}"; do dpkg -s "$p" >/dev/null 2>&1 || missing+=("$p"); done
  if [ "${#missing[@]}" -gt 0 ]; then
    say "installing ${#missing[@]} packages: ${missing[*]}"
    export DEBIAN_FRONTEND=noninteractive
    apt-get update -qq
    apt-get install -y -qq --no-install-recommends "${missing[@]}" >/dev/null
    apt-get clean
  else
    say "packages: all present"
  fi
fi
locale -a 2>/dev/null | grep -qi '^en_US.utf8$' || locale-gen en_US.UTF-8 >/dev/null

# 2. shared group for the runner users (slot markers) ------------------------------------------
getent group "$PALS_CI_GROUP" >/dev/null || { groupadd --system "$PALS_CI_GROUP"; say "group $PALS_CI_GROUP created"; }

# 3. docker: log size limits; restart only when no job runs --------------------------------------
mkdir -p /etc/docker
if ! cmp -s "$here/systemd/docker-daemon.json" /etc/docker/daemon.json 2>/dev/null; then
  install -m 0644 "$here/systemd/docker-daemon.json" /etc/docker/daemon.json
  # Hold the maintenance lock (job-started hooks wait for it) while checking for jobs and restarting.
  restarted=0
  if [ -f "$PALS_CI_RUN_DIR/maint.lock" ]; then exec 8<"$PALS_CI_RUN_DIR/maint.lock"; flock -x -w 60 8 || true; fi
  if [ "$(pc_other_jobs "")" = 0 ]; then systemctl restart docker.service; restarted=1; fi
  if [ -f "$PALS_CI_RUN_DIR/maint.lock" ]; then exec 8<&-; fi
  if [ "$restarted" = 1 ]; then say "docker: log limits set, engine restarted"
  else say "docker: log limits written; a job is running, they apply at the next engine restart"; fi
fi
systemctl enable --now docker.service >/dev/null 2>&1 || true

# 4. journal size cap ---------------------------------------------------------------------------
mkdir -p /etc/systemd/journald.conf.d
if ! cmp -s "$here/systemd/journald.conf" /etc/systemd/journald.conf.d/10-pals-ci.conf 2>/dev/null; then
  install -m 0644 "$here/systemd/journald.conf" /etc/systemd/journald.conf.d/10-pals-ci.conf
  systemctl restart systemd-journald.service; say "journald: capped at 200M"
fi

# 5. machine settings ----------------------------------------------------------------------------
mkdir -p "$PALS_CI_ETC" "$PALS_CI_STATE_DIR"
touch "$PALS_CI_ETC/ci.conf"
if [ -n "$max_jobs" ]; then
  if grep -q '^MAX_JOBS=' "$PALS_CI_ETC/ci.conf"; then sed -i "s/^MAX_JOBS=.*/MAX_JOBS=$max_jobs/" "$PALS_CI_ETC/ci.conf"
  else echo "MAX_JOBS=$max_jobs" >> "$PALS_CI_ETC/ci.conf"; fi
fi
pc_load_conf
say "MAX_JOBS=$MAX_JOBS"

# 6. runtime directory: job slots, slot markers, maintenance lock (recreated at every boot) ----------
{
  echo "d $PALS_CI_RUN_DIR 0755 root root -"
  echo "d $PALS_CI_RUN_DIR/slots 0755 root root -"
  echo "d $PALS_CI_RUN_DIR/held 1775 root $PALS_CI_GROUP -"
  echo "f $PALS_CI_RUN_DIR/maint.lock 0644 root root -"
  for i in $(seq 1 "$MAX_JOBS"); do echo "f $PALS_CI_RUN_DIR/slots/$i.lock 0644 root root -"; done
} > /etc/tmpfiles.d/pals-ci.conf
systemd-tmpfiles --create /etc/tmpfiles.d/pals-ci.conf

# 7. runner download cache --------------------------------------------------------------------------
mkdir -p "$RUNNER_CACHE"
tarball="$RUNNER_CACHE/actions-runner-linux-arm64-$RUNNER_VERSION.tar.gz"
if [ ! -f "$tarball" ] || ! echo "$RUNNER_SHA256  $tarball" | sha256sum -c --status; then
  say "downloading actions-runner $RUNNER_VERSION"
  curl -fsSL -o "$tarball.part" "https://github.com/actions/runner/releases/download/v$RUNNER_VERSION/actions-runner-linux-arm64-$RUNNER_VERSION.tar.gz"
  echo "$RUNNER_SHA256  $tarball.part" | sha256sum -c --status || { rm -f "$tarball.part"; echo "provision.sh: runner tarball checksum mismatch" >&2; exit 1; }
  mv "$tarball.part" "$tarball"
fi
say "runner tarball: $tarball (sha256 ok)"

# 8. timers -------------------------------------------------------------------------------------------
for u in pals-ci-cleanup-hourly pals-ci-cleanup-daily pals-ci-health; do
  install -m 0644 "$here/systemd/$u.service" "/etc/systemd/system/$u.service"
  install -m 0644 "$here/systemd/$u.timer" "/etc/systemd/system/$u.timer"
done
systemctl daemon-reload
systemctl enable --now pals-ci-cleanup-hourly.timer pals-ci-cleanup-daily.timer pals-ci-health.timer >/dev/null 2>&1
say "timers: $(systemctl list-timers 'pals-ci-*' --no-legend 2>/dev/null | wc -l) active"

chmod 0755 "$here"/*.sh "$here"/hooks/*.sh
say "done"
