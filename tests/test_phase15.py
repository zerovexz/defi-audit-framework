"""Regression cases for assurance, requirement versions, and checkpoint semantics."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tools")]

from foundation import Blocked
import model_scope
import proof_framing_worker
import receipt_lab
import relations
import spec_assurance
import spec_library


class Phase15Tests(unittest.TestCase):
    def test_historical_catalogs_keep_their_versions_and_cards(self):
        self.assertEqual(len(spec_library.extended(ROOT)["requirements"]), 49)
        current = spec_library.current(ROOT)
        self.assertEqual(current["parent"], "2.0.0")
        self.assertEqual(len(current["requirements"]), 61)

    def test_combined_category_registration_requires_the_new_pin(self):
        path = ROOT / "assessments/p15-index-and-funding/specification.json"
        reviewed = relations.validate(json.loads(path.read_bytes()))
        binding = spec_library.binding(ROOT, "credit-operations", reviewed)
        self.assertEqual(binding["sha256"], spec_library.CURRENT_PIN)
        with self.assertRaises(Blocked):
            spec_library.binding(ROOT, "credit-operations", dict(reviewed, schema=3))

    def test_assurance_input_is_explicitly_pinned_inside_the_model_plan(self):
        with tempfile.TemporaryDirectory() as temp:
            scope = Path(temp, "selected")
            model_scope.stage(ROOT, "E", "spec-assurance", scope)
            raw = (scope / "assurance-v1.json").read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), model_scope.ASSURANCE_PIN)

    def test_exact_credit_sample_distinguishes_the_corrected_and_superseded_formula(self):
        data = json.loads((ROOT / model_scope.ASSURANCE_SOURCE).read_bytes())
        correct, old, *_ = data["cases"]
        actual = spec_assurance.detailed_case(correct)
        incorrect = spec_assurance.detailed_case(old)
        self.assertEqual((actual["sample_result"], actual["sample"]), ("7", True))
        self.assertEqual((incorrect["sample_result"], incorrect["sample"]), ("21", False))
        self.assertIn("(assert (not", actual["identity_query"])

    def test_assurance_rejects_mixed_currency_and_dynamic_scale(self):
        units = {"debt": "asset_units", "draw": "quote_cents"}
        with self.assertRaises(spec_assurance.DimensionError):
            spec_assurance.expression(["sub", "debt", "draw"], units)
        with self.assertRaises(ValueError):
            spec_assurance.expression(["floor_div", "debt", "draw"], units)
        with self.assertRaises(ValueError):
            spec_assurance.expression(["floor_div", "debt", 0], units)

    def test_rounding_sample_and_its_incompatible_control(self):
        cases = json.loads((ROOT / model_scope.ASSURANCE_SOURCE).read_bytes())["cases"]
        corrected, upward = [row for row in cases if row["property"] == "E15-FLOOR-QUANTIZATION"]
        good = spec_assurance.detailed_case(corrected)
        bad = spec_assurance.detailed_case(upward)
        self.assertEqual((good["sample_result"], good["sample"]), ("2", True))
        self.assertEqual((bad["sample_result"], bad["sample"]), ("3", False))

    def test_solver_disagreement_incomplete_and_empty_domain_stay_distinct(self):
        self.assertEqual(spec_assurance.combined(["unsat", "unsat"], [], None), "empty_domain")
        self.assertEqual(spec_assurance.combined(["sat", "incomplete"], [], None), "incomplete")
        self.assertEqual(spec_assurance.combined(["sat", "sat"], ["sat", "unsat"], True), "solver_disagreement")
        self.assertEqual(spec_assurance.combined(["sat", "sat"], ["unsat", "unsat"], False),
                         "reference_disagreement")

    def test_scribble_and_tlc_are_not_staged_into_the_same_tmpfs(self):
        with self.assertRaises(Blocked):
            model_scope.selection(["O", "E"], ["scribble", "tlc"])
        self.assertNotIn("scribble", model_scope.selection(["E"])["engines"])

    def test_proof_framing_distinguishes_parse_and_verifier_failures(self):
        self.assertNotEqual(proof_framing_worker.EXPECTED["truncated"],
                            proof_framing_worker.EXPECTED["wrong_key"])
        self.assertNotEqual(proof_framing_worker.EXPECTED["trailing"],
                            proof_framing_worker.EXPECTED["correct"])

    def test_local_restart_replays_neither_the_old_receipt_nor_wrong_backing(self):
        first, second = receipt_lab.source()["packets"]
        deliveries = [dict(packet=packet, ready=True, final=True) for packet in (first, second)]
        saved = receipt_lab.checkpoint(deliveries[:1])
        request = {"checkpoint": saved, "deliveries": deliveries}
        result = receipt_lab.resume(request)
        self.assertEqual([row["outcome"] for row in result], ["out_of_order", "accepted"])
        self.assertEqual(result[-1]["supply"], 12)
        changed = dict(saved["payload"], supply=8)
        with self.assertRaises(ValueError):
            receipt_lab.resume(dict(request, checkpoint={"payload": changed, "sha256": saved["sha256"]}))
        with self.assertRaises(ValueError):
            receipt_lab.resume(dict(request, checkpoint={"payload": changed,
                                                       "sha256": receipt_lab.snapshot_digest(changed)}))
