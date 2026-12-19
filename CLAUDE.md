# PALS Claude Notes

Follow AGENTS.md for repository-specific conventions.

Read [the shared release reliability contract](docs/release-reliability-policy.md) before implementation or release work. Use the same contract as Codex; keep detailed rules there and in AGENTS.md, not in a separate Claude procedure.

Release with `pals-infra/scripts/deploy.py` once its prerequisites in the contract are met; until then, and until its first success and a reboot test, the old `release-cycle` path remains. Applying anything to production needs the owner's approval. Never bypass signature, image digest, DB admission, drain or pre-admission restore checks, never expose secrets or destroy data, and never use a copied or edited release driver.

A release is `deployed_unverified` until terminal result, persistence, rendering, and reload acceptance are demonstrated. Health, merge, and test counts alone do not establish functional completion. Report missing evidence explicitly.
