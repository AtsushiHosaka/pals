import argparse
import csv
import io
import unittest

import candidate_rows as tool

ARGS = argparse.Namespace(
    experiment="exp", dataset="set-2", source="docs/x.md@abc", source_type="doc",
    family="proof_generation", environment="local macOS",
)


def run(problem, success, **extra):
    return {"schema": tool.RUN, "run_id": "r1", "arm": "base", "problem_id": problem, "tier": 1,
            "success": success, "started_at": "2026-12-17T01:00:00Z", "wall_s": 2.0,
            "cost_usd": 0.01, **extra}


class CandidateRows(unittest.TestCase):
    def rows(self, records):
        return list(csv.DictReader(io.StringIO(tool.render(tool.candidate_rows(records, ARGS)))))

    def test_one_row_per_run_and_arm_with_counts_and_models(self):
        attempt = {"schema": tool.ATTEMPT, "run_id": "r1", "arm": "base", "problem_id": "a",
                   "model": "luna", "effort": "low"}
        row, other = self.rows([
            attempt, run("a", True), run("b", False, wall_s=4.0, termination_reason="deadline"),
            run("a", True, arm="new"),
        ])
        self.assertEqual((row["n"], row["successes"], row["success_rate"]), ("2", "1", "0.5"))
        self.assertEqual(row["model_config"], "luna low")
        self.assertEqual(row["failures_json"], '{"unclassified": 1}')
        self.assertEqual(row["failures_raw_json"], '{"deadline": 1}')
        self.assertEqual((row["cost_usd"], row["latency_p50_s"], row["latency_p95_s"]),
                         ("0.02", "3.0", ""))
        self.assertEqual((other["n"], other["failures_json"]), ("1", ""))

    def test_unknown_cost_and_time_stay_empty(self):
        row, = self.rows([run("a", True, cost_usd=None, wall_s=None), run("b", True)])
        self.assertEqual((row["cost_usd"], row["latency_p50_s"]), ("", ""))

    def test_no_run_records_or_an_unknown_schema_is_refused(self):
        for records in ([], [{"schema": "other", "run_id": "r", "arm": "a"}]):
            with self.assertRaises(ValueError):
                tool.candidate_rows(records, ARGS)


if __name__ == "__main__":
    unittest.main()
