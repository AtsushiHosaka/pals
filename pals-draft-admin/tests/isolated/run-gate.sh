#!/usr/bin/env bash
set -euo pipefail

MODE="${1:?usage: run-gate.sh integration|e2e|smoke|production-smoke}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/../../.." && pwd)"
FIXTURE_COMPOSE="${SCRIPT_DIR}/docker-compose.yml"
ROOT_COMPOSE="${ROOT_DIR}/docker-compose.yml"
ENV_FILE="${COMPOSE_ENV_FILE:-${ROOT_DIR}/.env.example}"
SAFE_MODE="${MODE//[^a-zA-Z0-9]/-}"
FIXTURE_PROJECT="pals-da-pfi-${SAFE_MODE}-$$"
APP_PROJECT="${FIXTURE_PROJECT}-app"
READER_PASSWORD="pals-test-reader"

fixture_compose() {
  docker compose -p "${FIXTURE_PROJECT}" -f "${FIXTURE_COMPOSE}" "$@"
}

app_compose() {
  docker compose \
    -p "${APP_PROJECT}" \
    --env-file "${ENV_FILE}" \
    -f "${ROOT_COMPOSE}" \
    --profile production-smoke \
    "$@"
}

cleanup() {
  app_compose down --volumes --remove-orphans >/dev/null 2>&1 || true
  fixture_compose down --volumes --remove-orphans >/dev/null 2>&1 || true
}
trap cleanup EXIT INT TERM

fixture_compose up -d --wait postgres
fixture_compose run --rm --no-deps reader-preprovision
fixture_compose run --rm --no-deps api-pfi-migrate
fixture_compose run --rm --no-deps catalog-seed

DATABASE_ENDPOINT="$(fixture_compose port postgres 5432)"
DATABASE_PORT="${DATABASE_ENDPOINT##*:}"
HOST_ADMIN_DATABASE_URL="postgresql://pals_test_admin:pals-test-admin@127.0.0.1:${DATABASE_PORT}/pals"
HOST_READER_DATABASE_URL="postgresql://pals_draft_reader:${READER_PASSWORD}@127.0.0.1:${DATABASE_PORT}/pals"
CONTAINER_READER_DATABASE_URL="postgresql://pals_draft_reader:${READER_PASSWORD}@host.docker.internal:${DATABASE_PORT}/pals"

case "${MODE}" in
  integration)
    cd "${ROOT_DIR}/pals-draft-admin"
    PALS_TEST_ADMIN_DATABASE_URL="${HOST_ADMIN_DATABASE_URL}" \
      PALS_TEST_DATABASE_URL="${HOST_READER_DATABASE_URL}" \
      npm run test:integration
    ;;
  e2e|smoke|production-smoke)
    export PALS_DRAFT_ADMIN_DATABASE_URL="${CONTAINER_READER_DATABASE_URL}"
    if [ "${MODE}" = "production-smoke" ]; then
      export PALS_DRAFT_ADMIN_PRODUCTION_HOST_PORT=0
      APP_SERVICE="pals-draft-admin-production"
      APP_CONTAINER_PORT=3001
    else
      export PALS_DRAFT_ADMIN_HOST_PORT=0
      APP_SERVICE="pals-draft-admin"
      APP_CONTAINER_PORT=3001
    fi
    app_compose up -d --build --wait "${APP_SERVICE}"
    APP_ENDPOINT="$(app_compose port "${APP_SERVICE}" "${APP_CONTAINER_PORT}")"
    APP_PORT="${APP_ENDPOINT##*:}"
    BASE_URL="http://127.0.0.1:${APP_PORT}"

    if [ "${MODE}" = "e2e" ]; then
      cd "${ROOT_DIR}/pals-draft-admin"
      PALS_DRAFT_ADMIN_E2E_BASE_URL="${BASE_URL}" npm run test:e2e
    else
      curl -sS --retry 10 --retry-delay 1 --retry-all-errors \
        --fail "${BASE_URL}/api/ready" >/dev/null
      curl -sS --retry 10 --retry-delay 1 --retry-all-errors \
        --fail "${BASE_URL}/drafts" >/dev/null
      fixture_compose exec -T postgres sh -ec \
        "PGPASSWORD='${READER_PASSWORD}' psql -U pals_draft_reader -d pals -c 'SELECT count(*) FROM public.dsp_drafts' >/dev/null"
      if fixture_compose exec -T postgres sh -ec \
        "PGPASSWORD='${READER_PASSWORD}' psql -U pals_draft_reader -d pals -c 'UPDATE public.dsp_drafts SET proof_strategy = proof_strategy' >/dev/null 2>&1"; then
        printf '%s\n' 'pals_draft_reader unexpectedly mutated the API-owned catalog' >&2
        exit 1
      fi
    fi
    ;;
  *)
    printf 'unknown Draft-admin gate: %s\n' "${MODE}" >&2
    exit 64
    ;;
esac
