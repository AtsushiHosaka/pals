# Design: Draft Catalog Inspection

## Boundary

The server-side repository opens one read-only database session using `pals_draft_reader` and
projects only the fields named by PFI-DA-002. The browser never receives a connection string,
embedding, or provider payload.

## Failure and Privacy

Configuration, connection, schema, and query failures map to fixed, content-free UI/readiness
states. Diagnostic details stay server-side. No fallback data is rendered.

## Ingress Boundary

`pals-infra` owns the production authentication and network perimeter described by
`pals/specs/platform-architecture#ARCH-036`; this repository neither implements a second identity
system nor treats its database role as HTTP access control. The application is reachable only from
that trusted ingress. The perimeter rejects callers that are not authenticated and network-allowed
before any Draft query or response. Readiness remains content-free and non-public.

## Interface and Accessibility

The UI has list and detail views plus explicit empty, not-found, and error states. Stored text is
rendered unchanged with automatic direction. Controls and feedback use names, roles, focus, and
live-region/alert semantics appropriate to the state (PFI-DA-002--PFI-DA-006).

## Verification

Use component/browser tests for rendering and accessibility, source checks for the closed surface,
and a real role test for denied writes.

## Traceability

PFI-DA-002, PFI-DA-003, PFI-DA-004, PFI-DA-005, PFI-DA-006, and PFI-DA-007 are implemented by
the data boundary, ingress boundary, failure projection, and accessible interface above.
