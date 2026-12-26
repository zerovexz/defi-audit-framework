import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tools")]
import defensive_models
from foundation import Blocked
import knowledge
import model_scope
import tool_inventory
import vault


class Phase11Tests(unittest.TestCase):
    def test_exact_controls_and_catalog_integrity(self):
        catalog = json.loads(model_scope.catalog(ROOT))
        checks = defensive_models.verify(catalog, model_scope.MODULES)
        self.assertEqual(len(checks), 24)
        self.assertEqual(set(item["module"] for item in checks), set(model_scope.MODULES) - {"C"})
        self.assertTrue(all(item["corrected"] and not item["incorrect"] for item in checks))
        self.assertEqual(len(model_scope.describe(ROOT)), 18)

    def test_selected_modules_limit_optional_engines(self):
        self.assertEqual(model_scope.selection(["R", "H"]), {"modules": ["H", "R"], "engines": ["simpy"]})
        self.assertEqual(model_scope.selection(["H"], []), {"modules": ["H"], "engines": []})
        for modules, engines in ((["H"], ["z3"]), (["R", "R"], None), (["invalid"], [])):
            with self.subTest(modules=modules, engines=engines), self.assertRaises(Blocked):
                model_scope.selection(modules, engines)

    def test_edited_catalog_and_saved_scope_fail_closed(self):
        with tempfile.TemporaryDirectory() as location:
            root = Path(location)
            path = root / model_scope.SOURCE
            path.parent.mkdir(parents=True)
            path.write_bytes(model_scope.catalog(ROOT) + b"\n")
            with self.assertRaises(Blocked):
                model_scope.catalog(root)
        scope = model_scope.scope(ROOT, "models-test", ["P", "R"])
        changed = copy.deepcopy(scope)
        changed["network"] = True
        with self.assertRaises(Blocked):
            vault.input_digest(ROOT, "vault-models", changed)

    def test_historical_metadata_and_inventory_are_distinct_from_findings(self):
        record, = knowledge.search(ROOT, "chainlink sequencer outage freshness", limit=1)["records"]
        self.assertEqual(record["id"], "chainlink-sequencer")
        self.assertEqual(record["defensive"]["confidence"], "primary_documentation")
        self.assertEqual(record["evidence_kind"], "historical_context")
        catalog = tool_inventory.read(ROOT)
        self.assertEqual(len(catalog["entries"]), 169)
        by_id = {entry["id"]: entry for entry in catalog["entries"]}
        self.assertEqual(by_id["12"]["application_binding"], "reuses_adapter")
        self.assertEqual(by_id["55"]["application_binding"], "adapter")
        self.assertEqual(by_id["55"]["engine"], "mpmath")
        self.assertEqual(by_id["52"]["engine"], "cvc5")

    def test_model_subset_has_no_other_properties(self):
        catalog = json.loads(model_scope.catalog(ROOT))
        checks = defensive_models.verify(catalog, ["O"])
        self.assertEqual([check["property"] for check in checks], ["O-SETTLE"])
        self.assertFalse(checks[0]["incorrect"])


if __name__ == "__main__":
    unittest.main()
