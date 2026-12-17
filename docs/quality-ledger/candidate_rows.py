#!/usr/bin/env python3
"""Turn generation-eval run records into candidate ledger rows (pals#216).

Input is the JSONL written by pals-agent ``scripts/eval/`` (``pals.generation-eval.*.v1``).
One row per (run_id, arm) goes to stdout as CSV. The ledger is never changed: a person checks
the candidate, classifies failures and appends it. Standard library only.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import statistics
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

from audit_ledger import ENVIRONMENTS, FAMILIES, FIELDS, SOURCE_TYPES, audit

RUN = "pals.generation-eval.run.v1"
ATTEMPT = "pals.generation-eval.attempt.v1"
P95_MIN_N = 20  # below this, p95 is just the largest value


def candidate_rows(records: list[dict], args: argparse.Namespace) -> list[dict[str, str]]:
    runs: dict[tuple[str, str], list[dict]] = defaultdict(list)
    models: dict[tuple[str, str], set[str]] = defaultdict(set)
    for record in records:
        key = (record["run_id"], record["arm"])
        if record["schema"] == RUN:
            runs[key].append(record)
        elif record["schema"] == ATTEMPT:
            if record.get("model"):
                models[key].add(" ".join(filter(None, (record["model"], record.get("effort")))))
        else:
            raise ValueError("unknown record schema")
    if not runs:
        raise ValueError("no run records")
    rows = []
    for (run_id, arm), group in sorted(runs.items()):
        date = min(r["started_at"] for r in group)[:10]
        n, successes = len(group), sum(r["success"] is True for r in group)
        failed = Counter(
            r.get("termination_reason") or r.get("error") or "unknown"
            for r in group if r["success"] is not True
        )
        costs = [r.get("cost_usd") for r in group]
        walls = sorted(r["wall_s"] for r in group if r.get("wall_s") is not None)
        complete = len(walls) == n
        row = dict.fromkeys(FIELDS, "")
        row.update(
            id=f"{date}-{args.experiment}-{arm}-{run_id}",
            date=date,
            family=args.family,
            experiment=args.experiment,
            model_config=" / ".join(sorted(models[run_id, arm])),
            dataset=args.dataset,
            n=str(n),
            successes=str(successes),
            success_rate=str(round(successes / n, 4)),
            failures_json=json.dumps({"unclassified": n - successes}) if failed else "",
            failures_raw_json=json.dumps(dict(sorted(failed.items()))) if failed else "",
            # An unknown cost or time stays empty; it is never filled with zero.
            cost_usd="" if None in costs else str(round(sum(costs), 8)),
            latency_p50_s=str(round(statistics.median(walls), 3)) if complete else "",
            latency_p95_s=(str(round(walls[math.ceil(0.95 * n) - 1], 3))
                           if complete and n >= P95_MIN_N else ""),
            environment=args.environment,
            source=args.source,
            source_type=args.source_type,
            notes=f"候補を自動生成。tier {'/'.join(sorted({str(r['tier']) for r in group}))}。"
                  "日付はUTC。費用は記録値の合計で請求額ではない",
        )
        rows.append(row)
    return rows


def render(rows: list[dict[str, str]]) -> str:
    """CSV with the ledger header, refused when the ledger audit would reject it."""
    out = io.StringIO()
    writer = csv.DictWriter(out, FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "candidate.csv"
        path.write_text(out.getvalue(), encoding="utf-8")
        errors = audit(path)["errors"]
    if errors:
        raise ValueError("candidate rows fail the audit: " + "; ".join(errors))
    return out.getvalue()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("records", type=Path, nargs="+", help="run JSONL files")
    parser.add_argument("--experiment", required=True)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--source", required=True, help="docs path@commit, or PR / issue URL")
    parser.add_argument("--source-type", required=True, choices=sorted(SOURCE_TYPES))
    parser.add_argument("--family", default="proof_generation", choices=sorted(FAMILIES))
    parser.add_argument("--environment", default="", choices=sorted(ENVIRONMENTS))
    args = parser.parse_args(argv)
    records = [
        json.loads(line)
        for path in args.records
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    sys.stdout.write(render(candidate_rows(records, args)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
