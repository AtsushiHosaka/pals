#!/usr/bin/env bash
set -euo pipefail
script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"

# Start Node and Chromium without inherited startup hooks, proxy settings,
# TLS debugging, or browser overrides from the caller.
exec /usr/bin/env -i PATH="$PATH" HOME="$HOME" TMPDIR="${TMPDIR:-/tmp}" LANG="${LANG:-C}" \
  node "$script_dir/release-billing-preflight-browser.cjs"
