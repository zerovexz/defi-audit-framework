import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import assessment
import dashboard
import engine_results
import evidence_review
from foundation import Blocked
import package_gate
from phase2 import Queue
import vault


class Phase9Tests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def package(self, *, name="src/ledger/A.sol", content=b"pragma solidity ^0.8.0; contract A {}"):
        package = self.root / "assessments/local"
        file = package / "src/ledger/A.sol"
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(content)
        manifest = {"schema": 1, "compiler": "0.8.30", "build": "solc", "source_root": "src",
                    "sources": {name: hashlib.sha256(content).hexdigest()}, "tests": {},
                    "documentation": {}, "review": None}
        data = json.dumps(manifest).encode()
        (package / "assessment.json").write_bytes(data)
        return package, hashlib.sha256(data).hexdigest()

    def test_arbitrary_reviewed_manifest_stages_only_approved_files(self):
        package, pin = self.package()
        (package / "build.js").write_text("throw Error('must never execute')", encoding="utf-8")
        (package / ".env").write_text("redaction-canary", encoding="utf-8")
        record = package_gate.make_scope(self.root, "example", "assessments/local", pin)
        self.assertEqual(record["capabilities"], ["compile", "architecture"])
        target = self.root / "stage"
        self.addCleanup(lambda: self.unfreeze(target))
        package_gate.stage(self.root, "assessments/local", pin, target)
        self.assertEqual(sorted(path.relative_to(target).as_posix() for path in target.rglob("*") if path.is_file()),
                         ["assessment.json", "src/ledger/A.sol"])
        self.assertNotIn(".env", json.dumps(record))

    @staticmethod
    def unfreeze(target):
        if target.is_dir():
            target.chmod(0o755)
            for path in target.rglob("*"):
                path.chmod(0o755 if path.is_dir() else 0o644)

    def test_manifest_digest_traversal_and_mutated_source_are_blocked(self):
        _, pin = self.package(name="src/../other/A.sol")
        with self.assertRaises(Blocked):
            package_gate.read_plan(self.root, "assessments/local", pin)
        package, pin = self.package()
        with self.assertRaises(Blocked):
            package_gate.read_plan(self.root, "assessments/local", "0" * 64)
        (package / "src/ledger/A.sol").write_text("contract B {}", encoding="utf-8")
        with self.assertRaises(Blocked):
            package_gate.read_plan(self.root, "assessments/local", pin)

    def test_queue_package_requires_attached_admitted_scope(self):
        queue = Queue(self.root / "queue.sqlite3")
        self.addCleanup(queue.db.close)
        job = queue.submit("vault-package", "0" * 64)
        with self.assertRaises(Blocked):
            package_gate.bound_scope(queue, job)
        with self.assertRaises(Blocked):
            vault.input_digest(ROOT, "vault-package")
        package, pin = self.package()
        (self.root / "projects").mkdir()
        scope = package_gate.make_scope(self.root, "local", package.relative_to(self.root).as_posix(), pin)
        assessment.save_project(self.root, "local", scope)
        attached = queue.submit("vault-package", "0" * 64,
                                on_create=lambda identifier: assessment.attach_scope(queue, identifier, scope))
        self.assertEqual(assessment.report(queue, attached)["scope"], scope)

    def test_contradictions_preserve_distinct_support(self):
        common = {"property": "RWD-001", "case": "one", "source": "src/A.sol", "line": 7,
                  "assumptions": "single epoch", "kind": "verified_deterministic_evidence"}
        first = dict(common, support={"engine": "forge", "verdict": "observed_mismatch", "row": 1})
        second = dict(common, support={"engine": "fraction", "verdict": "matched", "row": 1})
        claim, = engine_results.consolidate([first, first, second])
        self.assertEqual(claim["verification_status"], "contradictory_evidence")
        self.assertEqual(len(claim["support"]), 2)

    def test_calibration_review_detects_exact_epoch_and_rounding_controls(self):
        base = evidence_review.reward_states()
        early = [[1, 5, 6, 4, 0, 1], *base[1:]]
        rounded = [base[0], [1, 5, 7, 4, 0, 0], [1, 5, 0, 4, 7, 0], [1, 5, 0, 0, 11, 0]]
        values = base + early + rounded + [[1, 0, 0, 0, 0, 11]]
        source = {"tools": [{"tool": "pashov-package",
                             "declarations": [{"source": "src/A.sol", "line": 20, "symbol": "closeEpoch"}]}]}
        deltas, support = evidence_review.rewards(source, [[i, *row] for i, row in enumerate(values, 1)])
        findings = engine_results.consolidate(support)
        self.assertEqual([(row["property"], len(row["support"])) for row in findings], [("RWD-001", 1), ("RWD-002", 3)])
        self.assertTrue(all(row["line"] == 20 for row in findings))
        self.assertFalse(deltas[-1]["mismatches"])

    def test_engine_output_shape_includes_error_resources_and_pointer(self):
        obs = {"tools": [{"tool": "solc-package", "status": "failed", "code": "compiler_rejected_package",
                         "stdout": "not exposed", "wall_ms": 16}], "versions": {"solc": "0.8.30"}}
        row, = engine_results.normalized(obs, "a" * 64)
        self.assertEqual(row["engine"], "solc")
        self.assertEqual(row["status"], "failed")
        self.assertEqual(row["resources"]["wall_ms"], 16)
        self.assertIsNone(row["resources"]["child_cpu_ms"])
        self.assertNotIn("not exposed", json.dumps(row))
        self.assertEqual(row["evidence"], {"sha256": "a" * 64, "tool_index": 0})

    def test_dashboard_debug_omits_raw_error_and_provider_credentials(self):
        row, = engine_results.normalized({"tools": [{"tool": "forge-package", "status": "failed",
             "code": "compile_failed", "stderr": "credential-canary", "wall_ms": 5}]}, None)
        text = dashboard.overview("demo", {"source": "fixtures/demo"}, [{"id": "test", "status": "failed",
            "code": "incomplete", "engine_results": [row]}], {}, {"boongle": "unavailable"}, debug=True)
        self.assertIn("compile_failed", text)
        self.assertIn("wall_ms=5", text)
        self.assertNotIn("credential-canary", text)


if __name__ == "__main__":
    unittest.main()
