"""Check exact weighted reference, static admission, and AI evidence controls."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tools")]
from foundation import Blocked
import evidence_calibration as calibration
import go_source
import go_static_worker
import live_review
from providers import ProviderError
import relations
import spec_library


class Phase19Tests(unittest.TestCase):
    def test_weighted_bracket_matches_independent_fraction(self):
        for x in range(1, 21):
            for y in range(1, 24):
                for net in (0, 1, 3, 5, 9):
                    gross = Fraction(y) * (1 - Fraction(x, x + net)**2)
                    observed = relations.weighted_floor(x, y, net)
                    self.assertEqual(observed, gross.numerator // gross.denominator)
                    self.assertGreaterEqual((x + net)**2 * (y - observed), x**2 * y)
                    self.assertLess((x + net)**2 * (y - observed - 1), x**2 * y)

    def test_weighted_wrong_rounding_is_detected_and_uint64_bound_is_enforced(self):
        rule = {"property": "G19-CONTROL", "operator": "weighted_floor", "origin": "independent_reference"}
        spec = {"checks": [rule]}
        self.assertEqual(relations.compare([[1, 169, 1000, 1000, 97]], spec)[0]["verdict"], "match")
        self.assertEqual(relations.compare([[1, 170, 1000, 1000, 97]], spec)[0]["verdict"], "mismatch")
        self.assertEqual(relations.compare([[1, 168, 1000, 1000, 97]], spec)[0]["verdict"], "mismatch")
        with self.assertRaises(ValueError):
            relations.weighted_floor(2**64 - 1, 1, 1)

    def test_go_admission_blocks_modified_and_external_dependency_manifest(self):
        source = "assessments/p19-go-ledger"
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            directory = root / source
            shutil.copytree(ROOT / source, directory)
            manifest = directory / go_source.MANIFEST
            digest = hashlib.sha256(manifest.read_bytes()).hexdigest()
            files, details = go_source.approve(root, source, digest)
            self.assertEqual(set(files), {"go.mod", "clean/ledger.go", "seeded/ledger.go"})
            self.assertEqual(details["module"], "example.invalid/ledger")
            mod = directory / "go.mod"
            mod.write_bytes(mod.read_bytes() + b"\nrequire example.invalid/remote v1.0.0\n")
            with self.assertRaises(Blocked):
                go_source.approve(root, source, digest)
            revised = json.loads(manifest.read_bytes())
            revised["files"]["go.mod"] = hashlib.sha256(mod.read_bytes()).hexdigest()
            raw = json.dumps(revised).encode()
            manifest.write_bytes(raw)
            with self.assertRaises(Blocked):
                go_source.approve(root, source, hashlib.sha256(raw).hexdigest())

    def test_staticcheck_cannot_pass_unknown_paths_or_compile_output(self):
        files = ["clean/ledger.go", "seeded/ledger.go"]
        row = {"code": "SA4006", "location": {"file": "./seeded/ledger.go", "line": 4, "column": 5}}
        self.assertEqual(go_static_worker.findings(json.dumps(row), files, 1)[files[1]][0]["line"], 4)
        for invalid in (dict(row, code="compile"), dict(row, location=dict(row["location"], file="other.go"))):
            with self.assertRaises(ValueError):
                go_static_worker.findings(json.dumps(invalid), files, 1)
        with self.assertRaises(ValueError):
            go_static_worker.findings("", files, 1)

    def test_reply_marks_unsupported_even_when_citation_is_correct(self):
        labels = json.loads((ROOT / "tests/labels/p19-evidence-controls.json").read_bytes())["cases"]
        task = calibration.packet({"E1": {"test": 43}})
        body = calibration.payload(task)
        self.assertNotIn(b"verdict_correct", body)
        self.assertNotIn(b"local_evidence_sha256", body)
        rows = [{"claim": claim, "verdict": verdict, "ref": ref} for claim, (verdict, ref) in labels.items()]
        rows[-1]["verdict"] = "supported"
        result = calibration.grade(task, {"id": task["id"], "items": rows}, labels)
        self.assertEqual(result["verdicts_correct"], 6)
        self.assertEqual(result["citations_correct"], 7)
        self.assertEqual(result["unsupported_claims_rejected"], 5)
        rows[-1]["ref"] = "unlisted"
        with self.assertRaisesRegex(ProviderError, "invalid_calibration_reply"):
            calibration.grade(task, {"id": task["id"], "items": rows}, labels)

    def test_billing_metadata_keeps_only_valid_numeric_usage(self):
        data = {"usage": {"prompt_tokens": 2, "completion_tokens": 1, "cost": 0.000003},
                "choices": [{"finish_reason": "stop", "message": {"content": "{\"ready\":true}"}}]}
        receipt = {}
        self.assertEqual(live_review.unpack_reply("chat", json.dumps(data), billing=receipt), ({"ready": True}, (2, 1)))
        self.assertEqual(receipt, {"provider_reported_cost_usd": "3e-06"})
        data["usage"]["cost"] = "untrusted provider text"
        receipt = {}
        live_review.unpack_reply("chat", json.dumps(data), billing=receipt)
        self.assertEqual(receipt, {})
        self.assertEqual(live_review.http_error(429, b'{"error":{"code":"insufficient_quota"}}'), "provider_quota")
        self.assertEqual(live_review.http_error(429, b'{}'), "provider_rate_limit")

    def test_provider_timeout_closes_transport_without_exposing_provider_text(self):
        with patch("live_review.http.client.HTTPSConnection") as factory:
            connection = factory.return_value
            connection.getresponse.side_effect = TimeoutError("synthetic private response")
            with self.assertRaisesRegex(ProviderError, "^provider_timeout$"):
                live_review.send(calibration.PROFILE, "local-test-key", b"{}")
            connection.close.assert_called_once()

    def test_historical_catalog_remains_pinned(self):
        self.assertEqual(spec_library.sixth(ROOT)["version"], "6.0.0")
        self.assertEqual(len(spec_library.latest(ROOT)["requirements"]),
                         len(spec_library.sixth(ROOT)["requirements"]) + 2)


if __name__ == "__main__":
    unittest.main()
