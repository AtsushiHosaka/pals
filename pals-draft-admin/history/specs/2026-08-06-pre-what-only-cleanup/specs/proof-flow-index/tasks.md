# Tasks: Draft Catalog Inspection

- [ ] 1. Add failing checks for the permitted field projection, denied writes, closed routes, and
  content-free failure output. Covers PFI-DA-002--PFI-DA-005.
- [ ] 2. Implement the smallest read-only UI and database boundary that satisfies the checks.
  Covers PFI-DA-002--PFI-DA-006.
- [ ] 3. Run component, accessibility, integration, lint, type, and build checks. Covers
  AC-DA-002--AC-DA-005.
- [ ] 4. With `pals-infra`, deploy and verify the authenticated, network-restricted ingress;
  prove external callers cannot reach Draft content or readiness, and permitted readiness is
  content-free. Covers PFI-DA-007 and AC-DA-006.

## Traceability

Tasks 1--3 cover PFI-DA-002, PFI-DA-003, PFI-DA-004, PFI-DA-005, and PFI-DA-006. Task 4 covers
PFI-DA-007.
