import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "audit-usable-catalog.py"
SPEC = importlib.util.spec_from_file_location("audit_usable_catalog", SCRIPT)
tool = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(tool)


def card(name, target, statement=None, proof="by trivial"):
    return {"id": f"textbook.d.{name}", "target": target,
            "statement": statement or name, "proof": proof}


def manifest(name, target, revision=1, proof="by trivial"):
    return {"schema_version": tool.MANIFEST_SCHEMA, "recipe_id": name, "revision": revision,
            "target_source": target, "proof_body": proof}


class CountingRules(unittest.TestCase):
    def catalog(self, cards=(), manifests=(), verified=None):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        (root / tool.CARDS).mkdir(parents=True)
        (root / tool.CARDS / "d.jsonl").write_text(
            "".join(json.dumps(c) + "\n" for c in cards))
        if verified is None:
            verified = {c["id"]: tool.source_sha256(c["target"], c["proof"]) for c in cards}
        (root / tool.VERIFIED).write_text(json.dumps(verified))
        for index, value in enumerate(manifests):
            (root / "testdata" / f"m{index}.json").write_text(json.dumps(value))
        return root

    def test_the_same_target_or_statement_is_one_problem(self):
        # a and b share a target, c repeats the statement of a, m repeats the target of c.
        result = tool.audit(self.catalog(
            [card("a", "1 = 1"), card("b", "1   =  1"), card("c", "2 = 2", statement="a")],
            [manifest("m", "2 = 2"), manifest("n", "3 = 3")]))
        self.assertEqual(result["counts"]["rows"], 5)
        self.assertEqual(result["counts"]["distinct_candidates"], 2)
        self.assertEqual(sorted(len(problem["ids"]) for problem in result["problems"]), [1, 4])

    def test_an_old_revision_is_not_counted(self):
        result = tool.audit(self.catalog(
            manifests=[manifest("m", "1 = 1"), manifest("m", "2 = 2", revision=2)]))
        self.assertEqual((result["counts"]["rows"], result["counts"]["current_rows"],
                          result["counts"]["distinct_candidates"]), (2, 1, 1))

    def test_conflicting_content_of_one_revision_fails(self):
        root = self.catalog(manifests=[manifest("m", "1 = 1"), manifest("m", "2 = 2")])
        with self.assertRaisesRegex(ValueError, "conflicting content"):
            tool.audit(root)

    def test_a_conflict_in_a_superseded_revision_fails_in_any_file_order(self):
        first, newer, other = (manifest("m", "1 = 1"), manifest("m", "2 = 2", revision=2),
                               manifest("m", "3 = 3"))
        for order in ([first, newer, other], [first, other, newer]):
            with self.assertRaisesRegex(ValueError, "conflicting content"):
                tool.audit(self.catalog(manifests=order))

    def test_whitespace_in_a_proof_is_not_a_conflict(self):
        root = self.catalog(manifests=[manifest("m", "1 = 1"),
                                       manifest("m", "1 = 1", proof="by  trivial")])
        self.assertEqual(tool.audit(root)["counts"]["current_rows"], 1)

    def test_equivalent_rows_keep_the_compile_record_of_either_row(self):
        cards = [card("a", "1 = 1", statement="X"), card("a", "1   = 1", statement="X")]
        verified = {"textbook.d.a": tool.source_sha256("1   = 1", "by trivial")}
        for order in (cards, cards[::-1]):
            counts = tool.audit(self.catalog(order, verified=verified))["counts"]
            self.assertEqual(counts["distinct_with_compile_record"], 1)

    def test_an_old_compile_record_is_not_carried_to_a_newer_revision(self):
        root = self.catalog([card("a", "1 = 1", statement="X")],
                            [manifest("textbook.d.a", "2 = 2", revision=2)])
        self.assertEqual(tool.audit(root)["counts"]["distinct_with_compile_record"], 0)

    def test_a_flagged_candidate_without_a_compile_record_is_counted(self):
        root = self.catalog([card("a", "1 = 1")], verified={})
        findings = root / "findings.json"
        findings.write_text(json.dumps([{"domain": "d", "id": "a", "codes": ["DUPLICATE"]}]))
        self.assertEqual(tool.audit(root, findings)["counts"]["suspected_duplicates"], 1)

    def test_conflicting_statements_of_one_revision_fail(self):
        root = self.catalog([card("a", "1 = 1", statement="X"), card("a", "1 = 1", statement="Y")])
        with self.assertRaisesRegex(ValueError, "conflicting content"):
            tool.audit(root)

    def test_a_manifest_without_a_statement_does_not_drop_the_card_statement(self):
        root = self.catalog([card("a", "1 = 1", statement="X"), card("b", "2 = 2", statement="X")],
                            [manifest("textbook.d.a", "1 = 1")])
        self.assertEqual(tool.audit(root)["counts"]["distinct_candidates"], 1)

    def test_a_stale_or_missing_compile_record_does_not_count(self):
        cards = [card("a", "1 = 1"), card("b", "2 = 2")]
        root = self.catalog(cards, [manifest("m", "3 = 3")],
                            {"textbook.d.a": tool.source_sha256("1 = 1", "by simp")})
        counts = tool.audit(root)["counts"]
        self.assertEqual((counts["distinct_candidates"], counts["distinct_with_compile_record"]),
                         (3, 0))

    def test_compiled_candidates_are_never_reported_as_available(self):
        counts = tool.audit(self.catalog([card("a", "1 = 1")]))["counts"]
        self.assertEqual(counts["distinct_with_compile_record"], 1)
        self.assertIsNone(counts["distinct_available"])
        self.assertIsNone(counts["suspected_duplicates"])

    def test_flagged_duplicates_are_reported_separately(self):
        root = self.catalog([card("a", "1 = 1"), card("b", "2 = 2")])
        findings = root / "findings.json"
        findings.write_text(json.dumps([
            {"domain": "d", "id": "a", "codes": ["DUPLICATE"]},
            {"domain": "d", "id": "b", "codes": ["OM_FORMAT"]},
            {"domain": "d", "id": "gone", "codes": ["DUPLICATE"]},
        ]))
        result = tool.audit(root, findings)
        self.assertEqual(result["counts"]["suspected_duplicates"], 1)
        self.assertEqual(result["snapshot"]["duplicate_findings_sha256"],
                         tool.hashlib.sha256(findings.read_bytes()).hexdigest())


if __name__ == "__main__":
    unittest.main()
