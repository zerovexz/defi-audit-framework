import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import evaluation
from foundation import Blocked
import package_gate
import relations


SPEC = {"schema": 1, "limitations": ["Bounded sample"], "checks": [
    {"property": "TEST-001", "operator": "ceil_mul_div", "symbol": "round",
     "origin": "independent_reference", "assumptions": "Positive divisor."},
]}


class Phase10Tests(unittest.TestCase):
    def test_numeric_relations_are_exact_and_bounded(self):
        rules = relations.validate(SPEC)
        row, = relations.compare([[1, 4, 5, 2, 3]], rules)
        self.assertEqual(row["expected"], 4)
        self.assertEqual(row["verdict"], "match")
        for sample in ([2, 4, 5, 2, 3], [1, 4, 5, 2, 0], [1, 4, -5, 2, 3], [1, True, 5, 2, 3]):
            with self.subTest(sample=sample), self.assertRaises(Blocked):
                relations.compare([sample], rules)

    def test_rules_cannot_run_expressions_or_claim_ai_provenance(self):
        for field, value in (("operator", "__import__"), ("origin", "ai"), ("symbol", "../source")):
            rules = copy.deepcopy(SPEC)
            rules["checks"][0][field] = value
            with self.subTest(field=field), self.assertRaises(Blocked):
                relations.validate(rules)
        duplicate = copy.deepcopy(SPEC)
        duplicate["checks"].append(duplicate["checks"][0])
        with self.assertRaises(Blocked):
            relations.validate(duplicate)

    def test_staged_v2_manifest_omits_specification_and_labels(self):
        name = "assessments/p10-rewards"
        pin = package_gate.sha256((ROOT / name / "assessment.json").read_bytes())
        with tempfile.TemporaryDirectory() as temp:
            stage = Path(temp) / "stage"
            try:
                package_gate.stage(ROOT, name, pin, stage)
                self.assertFalse((stage / "specification.json").exists())
                self.assertFalse((stage / "evaluation").exists())
                self.assertTrue((stage / ".static-analysis").is_file())
                manifest = json.loads((stage / "assessment.json").read_bytes())
                self.assertNotIn("specification", manifest)
                self.assertEqual(manifest["review"], "recorded_relations")
            finally:
                if stage.exists():
                    stage.chmod(0o755)
                    for child in stage.rglob("*"):
                        child.chmod(0o755 if child.is_dir() else 0o644)

    def test_scorer_requires_commitment_and_preserves_denominators(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "evaluation").mkdir()
            label = "seeded_measurement_discrepancy"
            labels = {"schema": 1, "manifest_sha256": "a" * 64,
                      "labels": {"T1": label, "T2": label, "T3": label, "T4": "matched_control"}}
            data = json.dumps(labels).encode()
            (root / "evaluation" / "example.json").write_bytes(data)
            report = {"artifact_verified": True, "scope": {"manifest_sha256": "a" * 64},
                      "id": "test", "evidence_hash": "b" * 64,
                      "evidence_review": {"observations": [
                          {"property": "T1", "verdict": "mismatch"},
                          {"property": "T2", "verdict": "match"},
                          {"property": "T4", "verdict": "mismatch"}]}}
            score = evaluation.score(root, report, "example", package_gate.sha256(data))
            self.assertEqual((score["precision"], score["recall_assessed_seeded_rows"]), (0.5, 0.5))
            self.assertAlmostEqual(score["recall_planned_seeded_rows"], 1 / 3)
            self.assertEqual(score["unassessed"], 1)
            self.assertIsNone(score["protocol_defect_recall"])
            with self.assertRaises(Blocked):
                evaluation.score(root, report, "example", "0" * 64)


if __name__ == "__main__":
    unittest.main()
