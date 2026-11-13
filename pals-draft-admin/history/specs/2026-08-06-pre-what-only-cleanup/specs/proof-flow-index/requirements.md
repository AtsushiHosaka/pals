# Requirements: Draft Catalog Inspection

## Purpose

`pals-draft-admin` provides a private, read-only interface for inspecting Draft catalog content. It
is not a catalog writer, retrieval service, or product-facing candidate-selection path.

## Requirements

| ID | Requirement |
|---|---|
| PFI-DA-002 | The UI may display a Draft's identity, canonical statement, OpenMath, proof strategy, and ordered Sketch steps. It must not serialize embeddings to a browser response. |
| PFI-DA-003 | Database access must use the read-only `pals_draft_reader` capability. This repository must not contain catalog writes, schema changes, migrations, grants, provider calls, or privilege administration. |
| PFI-DA-004 | The repository must expose no candidate-selection endpoint, public catalog route, Agent import, embedding/reranker call, or fixture fallback. Configuration, connection, schema, and query failures must fail closed without Draft content. |
| PFI-DA-005 | Error UI, readiness output, logs, and metrics must use closed, content-free operational projections. They must not disclose credentials, Draft content, embeddings, SQL/driver diagnostics, or provider data. |
| PFI-DA-006 | Displayed human-readable content must preserve stored Unicode without translation, trimming, or normalization. List/detail, empty, not-found, and operational-error states must be keyboard accessible, programmatically labelled, and not communicated by color alone. |
| PFI-DA-007 | Production access must remain behind the authenticated, network-restricted infrastructure perimeter required by `pals/specs/platform-architecture#ARCH-036`. An unauthenticated or non-allowed caller must be rejected before Draft content is queried or returned; `pals_draft_reader` is not an HTTP authorization mechanism. |

## Acceptance Criteria

- **AC-DA-002 (PFI-DA-002, PFI-DA-003):** Tests prove the browser receives only the permitted
  fields and the database role cannot mutate the catalog.
- **AC-DA-003 (PFI-DA-004):** Route and dependency checks find no writer, retrieval, provider, or
  fallback surface.
- **AC-DA-004 (PFI-DA-004, PFI-DA-005):** Missing configuration, unavailable database,
  incompatible schema, and denied reads return only a fixed, content-free error projection.
- **AC-DA-005 (PFI-DA-006):** Unicode and keyboard/semantic tests cover list, detail, empty,
  not-found, and each operational-error state.
- **AC-DA-006 (PFI-DA-007):** Deployment verification proves that only an authenticated,
  network-allowed caller can reach the Draft application, while external callers cannot reach
  content routes or readiness. The permitted readiness projection contains no Draft content.

## Non-Goals

- Creating, updating, deleting, activating, quarantining, or migrating Draft data.
- Canonicalization, embedding, reranking, or runtime retrieval.
- Public catalog access or a new paid dependency.
