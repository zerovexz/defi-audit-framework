"""Regression checks for requirement versioning, evidence and approved local adapters."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tools")]

import assessment_plan
from foundation import Blocked
import model_scope
import native_batch_worker
import package_gate
import package_layout
import receipt_lab
import receipt_worker
import relations
import requirement_coverage
import research_review
import spec_library


class Phase14Tests(unittest.TestCase):
    def test_requirements_expand_without_replacing_the_legacy_pin(self):
        baseline = spec_library.catalog(ROOT)
        extended = spec_library.extended(ROOT)
        self.assertEqual(len(baseline["requirements"]), 11)
        self.assertEqual(len({item["id"] for item in extended["requirements"]}), 49)
        self.assertEqual({row["module"] for row in extended["requirements"]}, set(model_scope.MODULES))
        self.assertEqual(extended["parent"], baseline["version"])

    def test_current_requirement_binding_needs_the_explicit_category(self):
        path = ROOT / "assessments/p14-token-delivery/specification.json"
        spec = relations.validate(json.loads(path.read_bytes()))
        binding = spec_library.binding(ROOT, "token-integration", spec)
        self.assertEqual(binding["sha256"], spec_library.EXTENDED_PIN)
        self.assertEqual(binding["applications"]["B14-CREDIT-NET"], "token-fee-delivery")
        with self.assertRaises(Blocked):
            spec_library.binding(ROOT, "concentrated-amm", spec)

    def test_credit_waterfall_reference_consumes_both_funding_terms(self):
        check = {"property": "F14-UNCOVERED", "operator": "difference_of_sum"}
        sample = [[1, 7, 100, 79, 14]]
        result, = relations.compare(sample, {"checks": [check]})
        self.assertEqual((result["expected"], result["verdict"]), (7, "match"))
        wrong, = relations.compare(sample, {"checks": [dict(check, operator="difference")]})
        self.assertEqual(wrong["verdict"], "mismatch")

    def test_layout_controls_are_distinct_and_in_the_approved_closure(self):
        source = "contracts/A.sol"
        rows = {key: {"source": source, "contract": name} for key, name in
                (("baseline", "A"), ("candidate", "B"), ("negative_control", "C"))}
        plan = {"layout": dict(rows, upgrades_core=True), "sources": {source: "digest"}}
        package_gate.review_layout(plan)
        plan["layout"]["candidate"] = dict(rows["baseline"])
        with self.assertRaises(Blocked):
            package_gate.review_layout(plan)

    def test_compiler_namespace_inventory_is_only_the_declared_tag(self):
        ast = {"nodes": [{"nodeType": "ContractDefinition", "name": "Ledger", "nodes": [
            {"nodeType": "StructDefinition", "name": "Cfg",
             "documentation": {"text": "@custom:storage-location erc7201:local.fixture"}},
            {"nodeType": "StructDefinition", "name": "Ordinary"},
        ]}]}
        self.assertEqual(package_layout.declared_namespaces(ast), [
            {"contract": "Ledger", "struct": "Cfg", "namespace": "local.fixture"}])

    def test_coverage_rejects_unverified_artifact_or_disagreement(self):
        anchor = {"sha256": "expected", "tool": "upgrades-core", "property": "upgrade-layout", "checks": 1}
        claim = {"property": "upgrade-layout", "compatible": False, "expected": False}
        entry = {"tool": "upgrades-core", "status": "completed", "measurements": {"checks": [claim]}}
        report = {"artifact_verified": True, "status": "completed", "evidence_hash": "expected",
                  "engine_results": [entry]}
        self.assertTrue(requirement_coverage.anchored(report, anchor))
        self.assertFalse(requirement_coverage.anchored(dict(report, evidence_hash="changed"), anchor))
        claim["disagreement"] = True
        self.assertFalse(requirement_coverage.anchored(report, anchor))

    def test_historical_reconciliation_normalizes_source_identity(self):
        self.assertEqual(research_review.canonical("https://example.test/guide/?utm_media=unused#fragment"),
                         "https://example.test/guide")
        with self.assertRaises(Blocked):
            research_review.canonical("https://user@example.test/id")
        with self.assertRaises(Blocked):
            research_review.rows(ROOT, {}, "03_EXPLOIT_CODE.md")

    def test_native_reference_preserves_sums_and_rollback(self):
        for before, _, _, status, after in native_batch_worker.CASES:
            self.assertEqual(sum(before), sum(after))
            if status != "committed":
                self.assertEqual(before, after)
        lines = native_batch_worker.input_frame().splitlines()
        self.assertEqual(lines[0], "1 8")
        with self.assertRaises(ValueError):
            native_batch_worker.decoded("committed 0 1 2")

    def test_receipt_recovery_checks_readiness_and_conservation(self):
        first, second = receipt_lab.source()["packets"]
        delivered = receipt_lab.destination([
            dict(packet=first, ready=False, final=True),
            dict(packet=first, ready=True, final=True),
            dict(packet=second, ready=True, final=True),
        ])
        self.assertEqual([row["supply"] for row in delivered], [0, 7, 12])
        self.assertEqual(delivered[-1]["supply"], receipt_worker.EXPECTED[-1][1])

    def test_new_engines_opt_in_and_plan_calls_out_toolchain_mismatch(self):
        self.assertNotIn("receipt-replay", model_scope.selection(["O"])["engines"])
        self.assertEqual(model_scope.selection(["P"], ["native-batch"])["engines"], ["native-batch"])
        scope = {"type": "project_inventory", "source": "assessments/demo", "project": "demo",
                 "languages": ["Solidity", "Rust"], "build_systems": ["Foundry"],
                 "compiler": {"declared_foundry_solc": "v0.7.6"}, "dependencies": {},
                 "sources": [], "tests": [], "manifests": []}
        plan = assessment_plan.report(ROOT, scope)
        self.assertEqual(plan["status"], "metadata_only")
        self.assertEqual(plan["incompatible_toolchains"][0]["declared"], "v0.7.6")
        self.assertEqual(plan["unsupported_execution_languages"], ["Rust"])
