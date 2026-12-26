import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tools")]
import amm_worker
import assessment
from foundation import Blocked
import ingestion
import knowledge


class Phase8Tests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_inventory_supports_nonstandard_foundry_layout(self):
        value = ingestion.inventory(ROOT, "fixtures/amm")
        self.assertEqual(value["build_systems"], ["Foundry"])
        self.assertEqual(value["compiler"]["declared_foundry_solc"], "0.8.30")
        self.assertEqual(value["sources"], ["contracts/PoolLedger.sol"])
        self.assertEqual(value["tests"], ["checks/Pool.t.sol", "checks/PoolProperties.sol"])
        self.assertIn("README.md", value["documentation"])
        self.assertIn("compile", value["capabilities"]["unsupported"])

    def test_hardhat_inventory_does_not_execute_config_or_read_hidden_files(self):
        repo = self.root / "assessments" / "sample"
        (repo / "test").mkdir(parents=True)
        (repo / "hardhat.config.ts").write_text("throw Error('must never execute')", encoding="utf-8")
        (repo / "test" / "booking.ts").write_text("export {};", encoding="utf-8")
        (repo / "package.json").write_text(json.dumps({"dependencies": {
            "hardhat": "^3.0.0", "local": "https://example.org/redaction-canary"}}), encoding="utf-8")
        (repo / ".env").write_text("hidden-canary", encoding="utf-8")
        value = ingestion.inventory(self.root, "assessments/sample")
        self.assertEqual(value["build_systems"], ["Hardhat"])
        self.assertEqual(value["compiler"]["hardhat"], "uninspected")
        self.assertEqual(value["tests"], ["test/booking.ts"])
        self.assertEqual(value["dependencies"]["package"]["dependencies"]["local"], "non_registry_spec")
        self.assertNotIn(".env", value["file_sha256"])
        self.assertNotIn("redaction-canary", json.dumps(value))

    def test_intake_cannot_grant_runner_scope(self):
        (self.root / "fixtures" / "sample").mkdir(parents=True)
        (self.root / "projects").mkdir()
        inventory = ingestion.inventory(self.root, "fixtures/sample")
        assessment.save_project(self.root, "sample", inventory)
        with self.assertRaises(Blocked):
            assessment.load_scope(self.root, "sample")
        for path in ("../fixtures/sample", "fixtures/../sample", "fixtures/./sample", "tools/vendor", "D:/repo"):
            with self.subTest(path=path), self.assertRaises(Blocked):
                ingestion.inventory(self.root, path)

    def test_inventory_fails_on_source_budget_excess(self):
        repo = self.root / "fixtures" / "sample"
        repo.mkdir(parents=True)
        (repo / "Large.sol").write_bytes(b"x" * (256 * 1024 + 1))
        with self.assertRaises(Blocked):
            ingestion.inventory(self.root, "fixtures/sample")

    def test_knowledge_provenance_new_controls_and_overlap_abstention(self):
        for question, ident in (("uniswap amm constant product reserve", "uniswap-v2-paper"),
                                ("openzeppelin governance ownership timelock", "oz-access-control")):
            row = knowledge.search(ROOT, question)["records"][0]
            self.assertEqual(row["id"], ident)
            self.assertEqual(row["evidence_kind"], "historical_context")
            self.assertTrue(row["canonical_url"].startswith("https://"))
        self.assertEqual(knowledge.search(ROOT, "lending reserve")["status"], "no_supported_source")

    def test_duplicate_search_urls_collapse_without_inflating_rank(self):
        (self.root / "knowledge").mkdir()
        path = self.root / "knowledge" / "index.json"
        source = json.loads((ROOT / "knowledge" / "index.json").read_bytes())
        duplicate = copy.copy(source["records"][0])
        duplicate.update(id="duplicate", url=duplicate["url"] + "/?utm_source=fixture#fragment")
        source["records"].append(duplicate)
        path.write_text(json.dumps(source), encoding="utf-8")
        result = knowledge.search(self.root, "compound lending reserve")
        self.assertEqual(result["duplicates_collapsed"], 1)
        self.assertEqual(result["records"][0]["id"], "compound-iii-audit")
        self.assertNotIn("duplicate", [row["id"] for row in result["records"]])

    def test_echidna_requires_named_failure_and_completed_transaction_count(self):
        names = {"echidna_reserve", "echidna_fees"}
        trailer = json.dumps({"seed": 129, "error": None, "success": True, "tests": [
            {"type": "property", "name": "name", "error": None, "status": "shrinking",
             "reason": "ReturnFalse", "transactions": [{"function": "record"}]},
            {"type": "property", "name": "name", "error": None, "status": "fuzzing", "reason": None},
        ]})
        log = "[time] [Worker 0] Test echidna_reserve falsified!\n"
        summary = "[time] [status] tests: 1/2, fuzzing: 160/160, values: []\n"
        self.assertEqual(amm_worker.campaign_verdict(log + summary + trailer, 1, names),
                         {"echidna_reserve": False, "echidna_fees": True})
        for wrong in (summary + trailer, log + summary.replace("160/160", "1/160") + trailer,
                      log + summary + trailer.replace("ReturnFalse", "Exception")):
            with self.assertRaises(ValueError):
                amm_worker.campaign_verdict(wrong, 1, names)

    def test_amm_fraction_models_corrected_reserve_and_fee(self):
        one = [1234, 1001231, 1997542, 3, 2458]
        two = [321, 1001552, 1996902, 3, 640]
        wrong_x = list(one)
        wrong_x[1] += 1
        wrong_fee = list(one)
        wrong_fee[3] += 1
        values = {1: one, 2: two, 3: wrong_x, 4: two, 5: wrong_fee, 6: two}
        cases = amm_worker.exact_model(values)
        self.assertEqual([row["properties"] for row in cases], [[], [], ["AMM-001"], [], ["AMM-002"], []])

    def test_mock_review_grades_only_verified_rows(self):
        samples = {i: [1234, 1001231, 1997542, 3, 2458] for i in range(1, 7)}
        model = amm_worker.exact_model(samples)
        data = {"artifact_verified": True, "evidence_hash": "a" * 64,
                "artifact": {"observation": {"code": "amm_controls_verified", "tools": [
                    {"tool": "fraction-amm", "status": "completed", "model": model}]}}}
        review = assessment.mocked_review(data)
        self.assertEqual(review["provider_calls"], 0)
        self.assertEqual(review["workers"][1]["items"][-1]["validation"], "unsupported")
        self.assertEqual(review["primary"]["status"], "mock_reviewed")
        data["artifact_verified"] = False
        with self.assertRaises(Blocked):
            assessment.mocked_review(data)


if __name__ == "__main__":
    unittest.main()
