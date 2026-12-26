"""Guard the new offline adapters against admission and evidence regressions."""
from contextlib import redirect_stdout
import hashlib
from io import StringIO
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tools")]
import assessment
import curve_fee_worker
import evmone_worker
from foundation import Blocked
import model_scope
import native_batch_worker
import native_cases
import research_review
import semgrep_worker
import vyper_package


class Phase18Tests(unittest.TestCase):
    def test_vyper_bundle_is_closed_and_rejects_modified_source(self):
        source = "assessments/p18-vyper-tree"
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            directory = root / source
            shutil.copytree(ROOT / source, directory)
            manifest = directory / vyper_package.MANIFEST
            pin = hashlib.sha256(manifest.read_bytes()).hexdigest()
            raw, record = vyper_package.approve(root, source, pin)
            self.assertEqual(set(json.loads(raw)["sources"]), set(record["files"]))
            source_file = directory / "components/ShareMath.vy"
            source_file.write_bytes(source_file.read_bytes() + b"\n")
            with self.assertRaises(Blocked):
                vyper_package.approve(root, source, pin)

    def test_vyper_case_collision_blocks(self):
        directory = ROOT / "assessments/p18-vyper-tree"
        manifest = json.loads((directory / vyper_package.MANIFEST).read_bytes())
        manifest["files"]["components/sharemath.vy"] = manifest["files"]["components/ShareMath.vy"]
        with self.assertRaises(Blocked):
            vyper_package.standard_bundle(directory, manifest)

    def test_semgrep_requires_complete_scanned_paths_and_no_parser_errors(self):
        paths = ["/package/root.sol", "/package/math.sol"]
        data = {"version": semgrep_worker.VERSION, "engine_requested": "OSS", "errors": [],
                "paths": {"scanned": paths}, "results": []}
        self.assertEqual(semgrep_worker.scanned(json.dumps(data), paths), dict.fromkeys(paths, []))
        for incomplete in (dict(data, errors=[{"type": "ParseError"}]),
                           dict(data, paths={"scanned": paths[:1]}),
                           dict(data, results=[{"path": paths[0], "check_id": "unreviewed"}])):
            with self.assertRaises(ValueError):
                semgrep_worker.scanned(json.dumps(incomplete), paths)

    def test_evmone_output_requires_distinct_and_complete_bytes(self):
        row = {"status": "completed", "exit_code": 0, "stdout": "Result: revert\nOutput: 554e4954\n"}
        self.assertEqual(evmone_worker.from_evmone(row), ("revert", "554e4954"))
        for raw in ("Result: success\nOutput: 1", "Result: success\nOutput: 01\nOutput: 02", "partial"):
            with self.assertRaises(ValueError):
                evmone_worker.from_evmone(dict(row, stdout=raw))
        self.assertEqual(evmone_worker.expected({"program": "half", "input": "15"}),
                         ("success", "0" * 63 + "a"))

    def test_curve_fee_observation_requires_exact_reserve_and_admin(self):
        worker = curve_fee_worker
        case = {"id": "test", "coin": 0, "reserve": 1000, "amount": 100, "amp": 100,
                "fee": 10**9, "admin": 5 * 10**9}
        gross = worker.gross_bound(1000, 100, 100)
        fee = gross // 10
        admin = fee // 2
        observation = {"case": "test", "received": gross - fee, "fee": fee,
                       "balances": [1100, 1000 + fee - admin - gross], "admin": [0, admin]}
        self.assertTrue(worker.assess(case, observation)["matched"])
        self.assertFalse(worker.assess(case, dict(observation, admin=[0, admin + 1]))["matched"])
        self.assertFalse(worker.assess(case, dict(observation, balances=[1100, 1000]))["matched"])

    def test_native_checkpoint_rejects_bad_sequence_and_modified_bytes(self):
        package = native_cases.read((ROOT / "assessments/p18-native-journal/native-assessment.json").read_bytes())
        self.assertEqual(len(package["transactions"]), 4)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "checkpoint.json"
            digest = native_batch_worker.checkpoint(path, [2, 1, 0], 1, "test-pin")
            self.assertEqual(native_batch_worker.read_checkpoint(path, digest, 1, "test-pin"), [2, 1, 0])
            with self.assertRaises(ValueError):
                native_batch_worker.read_checkpoint(path, digest, 2, "test-pin")
            path.write_bytes(path.read_bytes() + b"\n")
            with self.assertRaises(ValueError):
                native_batch_worker.read_checkpoint(path, digest, 1, "test-pin")

    def test_profile_resolves_compatible_engines_and_blocks_overrides(self):
        modules, engines = model_scope.ASSESSMENT_PROFILES["evm-rounding"]
        self.assertEqual(model_scope.selection(modules, engines)["engines"],
                         ["spec-assurance", "hevm", "evmone"])
        with redirect_stdout(StringIO()):
            self.assertEqual(assessment.main(["models", "p18-test-selection", "--profile", "evm-rounding",
                                              "--engine", "none", "--preview"]), 2)

    def test_archive_uses_separately_attributed_claims(self):
        old = research_review.review(ROOT, phase17=True)
        new = research_review.review(ROOT, phase18=True)
        self.assertEqual(new["distinct_defensive_claims"], old["distinct_defensive_claims"] + 2)
        self.assertEqual(new["incident_claims_confirmed"], 0)


if __name__ == "__main__":
    unittest.main()
