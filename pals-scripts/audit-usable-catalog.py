#!/usr/bin/env python3
"""Count the distinct problems in the Recipe catalog of a pals-agent checkout (pals#139).

Read-only and offline: it reads JSON files and, if present, the commit id of the checkout.
It never imports or runs the audited code. The counting rules are in
docs/usable-catalog-counting.md.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

MANIFEST_SCHEMA = "pals.recipe-authoring-manifest.v1"
CARDS = "testdata/textbook-recipes-v1/cards"
VERIFIED = "testdata/textbook-recipes-v1/verified.json"
TARGET = 1100


def normalized(text: str) -> str:
    return " ".join(text.split())


def source_sha256(target: str, proof: str) -> str:
    """The closed source that verify.py of textbook-recipes-v1 records."""
    return hashlib.sha256(f"import Mathlib\n\nexample : {target} := {proof}\n".encode()).hexdigest()


def load_items(root: Path) -> tuple[list[dict], str]:
    """Return every catalog row and one digest over the files that were read."""
    digest = hashlib.sha256()

    def read(path: Path) -> str:
        data = path.read_bytes()
        digest.update(f"{path.relative_to(root).as_posix()}\0{len(data)}\0".encode() + data)
        return data.decode()

    items = []
    verified_path = root / VERIFIED
    verified = json.loads(read(verified_path)) if verified_path.is_file() else {}
    for path in sorted((root / CARDS).glob("*.jsonl")):
        for line in read(path).splitlines():
            card = json.loads(line)
            items.append({
                "id": card["id"], "revision": 1, "target": card["target"],
                "statement": card["statement"], "proof": card["proof"],
                "path": path.relative_to(root).as_posix(),
                "compiled": verified.get(card["id"]) == source_sha256(card["target"], card["proof"]),
            })
    for path in sorted((root / "testdata").rglob("*.json")):
        if MANIFEST_SCHEMA.encode() not in path.read_bytes():
            continue
        manifest = json.loads(read(path))
        if not isinstance(manifest, dict) or manifest.get("schema_version") != MANIFEST_SCHEMA:
            continue
        items.append({
            "id": manifest["recipe_id"], "revision": manifest["revision"],
            "target": manifest["target_source"], "statement": None,
            "proof": manifest["proof_body"], "path": path.relative_to(root).as_posix(),
            "compiled": False,  # no per-manifest compile record is committed
        })
    if not items:
        raise ValueError(f"no catalog rows under {root}")
    return items, digest.hexdigest()


def current_revisions(items: list[dict]) -> list[dict]:
    """Keep the highest revision of each id; one id and revision must have one content."""
    versions: dict[tuple[str, int], dict] = {}
    for item in items:
        key = (item["id"], item["revision"])
        old = versions.get(key)
        if old is None:
            versions[key] = item
            continue
        statements = {normalized(row["statement"]) for row in (item, old)
                      if row["statement"] is not None}
        if len(statements) > 1 or any(
            normalized(item[field]) != normalized(old[field]) for field in ("target", "proof")
        ):
            raise ValueError(f"conflicting content for {key[0]} revision {key[1]}")
        # Keep the row that carries the statement and the compile record of either row.
        kept = item if old["statement"] is None else old
        versions[key] = {**kept, "compiled": old["compiled"] or item["compiled"]}
    latest: dict[str, dict] = {}
    for (card_id, revision), item in versions.items():
        if card_id not in latest or revision > latest[card_id]["revision"]:
            latest[card_id] = item
    return list(latest.values())


def group(items: list[dict]) -> list[list[dict]]:
    """Merge rows that share the exact Lean target or the exact Japanese statement."""
    parent = list(range(len(items)))

    def find(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    first: dict[tuple[str, str], int] = {}
    for index, item in enumerate(items):
        for key in ("target", "statement"):
            if item[key] is not None:
                other = first.setdefault((key, normalized(item[key])), index)
                parent[find(index)] = find(other)
    groups = defaultdict(list)
    for index, item in enumerate(items):
        groups[find(index)].append(item)
    return sorted(groups.values(), key=lambda rows: min(row["id"] for row in rows))


def flagged_ids(data: bytes) -> set[str]:
    """Card ids that a review flagged DUPLICATE (the ALL_FINDINGS.json form of the 2026-11 audit)."""
    return {
        f"textbook.{finding['domain']}.{finding['id']}"
        for finding in json.loads(data)
        if "DUPLICATE" in finding.get("codes", [])
    }


def audit(root: Path, duplicate_findings: Path | None = None) -> dict:
    items, digest = load_items(root)
    current = current_revisions(items)
    groups = group(current)
    compiled = [rows for rows in groups if any(row["compiled"] for row in rows)]
    flagged = findings_sha256 = None
    if duplicate_findings is not None:
        findings = duplicate_findings.read_bytes()
        findings_sha256 = hashlib.sha256(findings).hexdigest()
        ids = flagged_ids(findings)
        flagged = [rows for rows in groups if any(row["id"] in ids for row in rows)]
    commit = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "HEAD"],
        check=False, capture_output=True, text=True,
    )
    return {
        "as_of": datetime.now(UTC).isoformat(timespec="seconds"),
        "snapshot": {
            "commit": commit.stdout.strip() if commit.returncode == 0 else None,
            "content_sha256": digest,
            "duplicate_findings_sha256": findings_sha256,
        },
        "target": TARGET,
        "counts": {
            "rows": len(items),
            "current_rows": len(current),
            "distinct_candidates": len(groups),
            "distinct_with_compile_record": len(compiled),
            "suspected_duplicates": None if flagged is None else len(flagged),
            # Review, publication and retrieval are not recorded in the repository.
            "distinct_available": None,
        },
        "problems": [
            {
                "ids": sorted(row["id"] for row in rows),
                "paths": sorted({row["path"] for row in rows}),
                "compile_record": any(row["compiled"] for row in rows),
                "suspected_duplicate": None if flagged is None else rows in flagged,
            }
            for rows in groups
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agent-root", type=Path, required=True, help="a pals-agent checkout")
    parser.add_argument("--duplicate-findings", type=Path, help="review findings JSON (optional)")
    parser.add_argument("--json", action="store_true", help="include every problem and its ids")
    args = parser.parse_args()
    result = audit(args.agent_root.resolve(), args.duplicate_findings)
    if not args.json:
        del result["problems"]
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
