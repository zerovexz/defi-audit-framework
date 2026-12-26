"""Require measured coverage, exact defect accounting and immutable combination evidence."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tools")]
import coverage_benchmark
import coverage_reconciliation
import platform_inventory
import requirement_coverage


class Phase21Tests(unittest.TestCase):
    def test_catalog_support_alone_does_not_count_as_verified(self):
        result = requirement_coverage.report(ROOT, lambda _job: {})
        self.assertEqual(result["with_executable_support"], 0)
        self.assertEqual(result["verified_anchors"], 0)
        self.assertEqual(len(result["unresolved_anchors"]), result["total"])
        self.assertEqual(result["requirements"]["token-transfer-outcome"]["status"], "unverified")

    def test_partial_transfer_evidence_never_counts_as_complete(self):
        ledger = json.loads((ROOT / requirement_coverage.PHASE21).read_bytes())
        row = next(item for item in ledger["anchors"] if item["requirement"] == "token-transfer-outcome")
        origin = "independent_reference"
        props = [*row["properties"], "B11-BALANCE"]
        artifact = {
            "artifact_verified": True, "status": "completed", "evidence_hash": row["sha256"],
            "scope": {"type": "admitted_package", "project": row["project"],
                      "specification": {"checks": [{"property": prop, "origin": origin} for prop in props]}},
            "engine_results": [{"tool": row["tool"], "status": "completed"}],
            "evidence_review": {"observations": [{"property": prop, "verdict": "match", "origin": origin}
                                                for prop in props]},
        }
        result = requirement_coverage.report(ROOT, lambda job: artifact if job == row["job"] else {})
        self.assertEqual(result["partially_supported"], ["token-transfer-outcome"])
        self.assertEqual(result["verified_anchors"], 2)
        self.assertEqual(result["with_executable_support"], 1)
        artifact["evidence_review"]["observations"][0]["origin"] = "calibration_control"
        self.assertFalse(coverage_reconciliation.check(artifact, row))

    def test_mislocated_finding_is_a_false_positive_and_a_miss(self):
        result = coverage_benchmark.score_cases(
            {"seeded": [("rule", 4, 5)], "clean": [], "not_run": [("rule", 7, 4)]},
            {"seeded": [("rule", 5, 5)], "clean": []},
        )
        self.assertEqual(result["detected_seeded_discrepancies"], 0)
        self.assertEqual(result["verified_correct_rows"], 1)
        self.assertEqual(result["false_positives"], 1)
        self.assertEqual(result["missed_seeded_discrepancies"], 1)
        self.assertEqual(result["unassessed"], 1)

    def test_legacy_export_is_reconstructed_but_tampered_payload_is_excluded(self):
        job = "a" * 32
        payload = {"observation": {"value": True}}
        digest = sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
        tools = [{"tool": name, "status": "completed"} for name in ("solc", "forge")]
        export = {"id": job, "evidence_hash": digest, "artifact": payload, "scope": {}, "status": "completed"}
        verified = dict(export, artifact_verified=True, engine_results=tools)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "docs").mkdir()
            (root / "runs/exports").mkdir(parents=True)
            (root / "docs/PHASE3_RESULTS.md").write_text(f"[run](../runs/exports/{job}.json)", encoding="utf-8")
            path = root / f"runs/exports/{job}.json"
            path.write_text(json.dumps(export), encoding="utf-8")
            with patch("platform_inventory.engine_results.normalized", return_value=tools):
                combinations, audit = platform_inventory.known_combinations(root, lambda _: verified)
                self.assertEqual(combinations, {("forge", "solc"): [job]})
                self.assertEqual(audit["legacy_reconstructed"], 1)
                # Python equality treats True and 1 alike. The signed artifact hash must still reject this change.
                path.write_text(json.dumps(dict(export, artifact={"observation": {"value": 1}})), encoding="utf-8")
                combinations, audit = platform_inventory.known_combinations(root, lambda _: verified)
                self.assertEqual(combinations, {})
                self.assertEqual(audit["export_mismatch_or_missing"], 1)


if __name__ == "__main__":
    unittest.main()
