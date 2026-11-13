# PALS Draft Admin

`pals-draft-admin` is a standalone, read-only Next.js application for inspecting
the DSP draft catalog. It does not import, proxy, or share runtime code with
`pals-webfront`.

This is an internal operations surface. Do not expose it publicly without an
authentication and network-access layer.

## Requirements

- Node.js 20.9 or newer. The repository currently uses Node.js 22.
- PostgreSQL with the approved API PFI catalog migration and active
  `public.dsp_drafts` read view applied.
- A server-side `PALS_DATABASE_URL` authenticated exactly as
  `pals_draft_reader`.

The application may read only these columns from `public.dsp_drafts`:

```text
id
canonical_statement
openmath_xml
proof_strategy
sketch_steps
```

Search performs a literal, case-insensitive match over `id`,
`canonical_statement`, and `proof_strategy`. The embedding value is never
selected or serialized. The API repository exclusively owns the underlying
relations, active-generation view, readiness function, migration, grants,
quarantine, and recovery.

## Setup

```bash
cd pals-draft-admin
npm install
cp .env.example .env.local
npm run dev
```

Open `http://localhost:3001/drafts`. For a host process connecting to the repository's
local Compose PostgreSQL service, use:

```dotenv
PALS_DATABASE_URL=postgresql://pals_draft_reader:pals-draft-reader-local@localhost:55432/pals
```

Inside Compose, the host is normally `postgres:5432`. The
`postgresql+psycopg://` scheme used by Python services is accepted and normalized
for the Node PostgreSQL client.

`PALS_DATABASE_URL` is accessed only from modules marked `server-only`. It is
never sent to a client component or exposed through a `NEXT_PUBLIC_*` variable.
The API-owned database role grants only the five display columns and the
content-free readiness function. This repository does not create, alter, or
grant that role. As a second guard, every pool connection sets
`default_transaction_read_only=on` for its PostgreSQL session.

## Commands

```bash
npm run dev             # Next.js on port 3001
npm run lint
npm run typecheck
npm test
npm run test:unit
npm run test:component
npm run test:story
npm run build
npm start               # production server on port 3001
```

From the parent repository, the full gates are:

```bash
make draft-admin-test              # unit, component, story, lint, typecheck, build
make draft-admin-integration       # isolated real PostgreSQL contract
make draft-admin-e2e               # browser flow against the real catalog
make draft-admin-smoke             # readiness, page, SELECT, denied UPDATE
make draft-admin-production-smoke  # multi-stage production image
```

`GET /api/ready` returns only
`{"status":"ready","checks":{"database":true,"schema":true}}` or a content-free
closed failure containing `kind` and `correlation_id`. It calls only the
API-owned schema-version readiness function after the read-only schema check.
Embedding/provider readiness remains outside this admin surface.

## Failure behavior

Runtime screens never fall back to fixtures or seed records. Missing
configuration, connection failures, missing tables, and incomplete migrations
render fixed content-free operational errors. Recovery is owned by the API PFI
catalog operator; this application remains unavailable and never repairs,
seeds, activates, quarantines, or mutates catalog data. Rollback redeploys the
last Green read-only application build. Test fixtures live only under `tests/`.
