"""Isolated contract tests for the proposed existing-engine reliability changes.

Load proposal files directly; never invoke compilers, CurveSim or providers.
"""
from contextlib import ExitStack
from copy import deepcopy
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[1]
PROPOSALS = ROOT / "research/advanced-program/engine-proposals"


def load_proposal(filename):
    amm = ModuleType("amm_worker")
    amm.measured = Mock(side_effect=AssertionError("unexpected measured invocation"))
    inventory = ModuleType("pashov_entry_points")
    inventory.entry_points = Mock(return_value=[])
    resource = ModuleType("resource")
    resource.RUSAGE_CHILDREN = -1
    resource.getrusage = Mock(return_value=SimpleNamespace(ru_utime=0, ru_stime=0, ru_maxrss=0))
    spec = importlib.util.spec_from_file_location(
        "advanced_contract_" + filename.removesuffix(".py"), PROPOSALS / filename)
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {"amm_worker": amm,
                                 "pashov_entry_points": inventory,
                                 "resource": resource}):
        spec.loader.exec_module(module)
    return module


def completed(tool):
    return {"tool": tool, "status": "completed"}


class PackageAggregationTests(unittest.TestCase):
    def setUp(self):
        self.worker = load_proposal("package_worker.py")
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        directory = self.stack.enter_context(tempfile.TemporaryDirectory())
        self.package = Path(directory)
        (self.package / "A.sol").write_text("contract A {}", encoding="utf-8")
        self.plan = {"sources": ["A.sol"], "tests": ["Record.t.sol"],
                     "review": "recorded_relations", "manifest_sha256": "a" * 64}
        self.stack.enter_context(patch.object(self.worker, "PACKAGE", self.package))
        self.compile = self.stack.enter_context(patch.object(self.worker, "compile_package"))
        self.inventory = self.stack.enter_context(patch.object(self.worker, "inventory"))
        self.observe = self.stack.enter_context(patch.object(self.worker, "observe"))
        self.layout = ModuleType("package_layout")
        self.layout.execute = Mock()
        self.policy = ModuleType("semgrep_worker")
        self.policy.execute = Mock()
        self.stack.enter_context(patch.dict(sys.modules, {
            "package_layout": self.layout, "semgrep_worker": self.policy}))
        self.scan = Mock()
        self.invoke = Mock(side_effect=AssertionError("unexpected process invocation"))
        self.version = Mock(side_effect=lambda name, binary:
                            "solc 0.8.30" if binary == "/bin/solc" else "forge 1.7.1")
        self.configure_results()

    def configure_results(self, overrides=None):
        rows = {name: completed(name) for name in (
            "solc-package", "pashov-package", "forge-package", "solc-package-layout",
            "upgrades-core", "semgrep", "slither")}
        rows.update(deepcopy(overrides or {}))
        self.compile.return_value = rows["solc-package"]
        self.inventory.return_value = rows["pashov-package"]
        self.observe.return_value = rows["forge-package"]
        self.layout.execute.return_value = [rows["solc-package-layout"], rows["upgrades-core"]]
        self.policy.execute.return_value = rows["semgrep"]
        self.scan.return_value = rows["slither"]

    def request_optional_stages(self):
        self.plan.update(layout={"upgrades_core": True}, scan="A.sol",
                         source_policy={"sources": ["A.sol"]})

    def execute(self):
        (self.package / "assessment.json").write_text(json.dumps(self.plan), encoding="utf-8")
        return self.worker.execute(self.invoke, self.version, self.scan)

    def assert_incomplete(self, result):
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["code"], "package_checks_incomplete")

    def test_all_requested_stages_complete(self):
        self.request_optional_stages()
        result = self.execute()
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["code"], "package_checks_completed")
        self.assertEqual(result["manifest_sha256"], self.plan["manifest_sha256"])
        self.assertEqual([row["tool"] for row in result["tools"]], [
            "solc-package", "pashov-package", "forge-package", "solc-package-layout",
            "upgrades-core", "semgrep", "slither"])
        self.scan.assert_called_once_with(str(self.package / "A.sol"), bounded_hints=True)
        self.assertIn("child_cpu_ms", result["tools"][-1])
        self.assertIn("cumulative_child_peak_kib", result["tools"][-1])
        self.invoke.assert_not_called()

    def test_absent_optional_stages_are_unrequested(self):
        self.plan["tests"] = []
        result = self.execute()
        self.assertEqual(result["code"], "package_checks_completed")
        self.assertEqual([row["tool"] for row in result["tools"]],
                         ["solc-package", "pashov-package", "forge-package"])
        self.assertEqual(result["tools"][-1], {
            "tool": "forge-package", "status": "skipped", "code": "no_observation_harness"})
        self.observe.assert_not_called()
        self.layout.execute.assert_not_called()
        self.policy.execute.assert_not_called()
        self.scan.assert_not_called()
        self.assertEqual(self.version.call_count, 1)

    def test_layout_without_upgrades_does_not_require_upgrades(self):
        self.plan["layout"] = {"upgrades_core": False}
        self.layout.execute.return_value = [completed("solc-package-layout")]
        result = self.execute()
        self.assertEqual(result["code"], "package_checks_completed")
        self.assertNotIn("upgrades-core", [row["tool"] for row in result["tools"]])

    def test_every_requested_stage_requires_completed_status(self):
        self.request_optional_stages()
        for name in ("solc-package", "pashov-package", "forge-package",
                     "solc-package-layout", "upgrades-core", "semgrep", "slither"):
            for status in ("failed", "blocked", "timed_out", "skipped", "unavailable", "unknown"):
                with self.subTest(tool=name, status=status):
                    self.configure_results({name: {"tool": name, "status": status, "code": "fixture"}})
                    result = self.execute()
                    self.assert_incomplete(result)
                    self.assertTrue(any(row.get("tool") == name and row.get("status") == status
                                        for row in result["tools"]))

    def test_malformed_or_disappearing_single_stage_results_fail_closed(self):
        self.request_optional_stages()
        for name in ("solc-package", "pashov-package", "forge-package", "semgrep", "slither"):
            for value in (None, [], {}, {"tool": name},
                          {"tool": "unexpected", "status": "completed"},
                          {"tool": [], "status": "completed"}):
                with self.subTest(tool=name, value=value):
                    self.configure_results({name: value})
                    self.assert_incomplete(self.execute())

    def test_layout_result_collection_must_cover_requested_stages_exactly_once(self):
        self.request_optional_stages()
        local = completed("solc-package-layout")
        upstream = completed("upgrades-core")
        for rows in (None, {}, (), [], [local], [upstream], [local, upstream, upstream],
                     [local, None], [local, {}],
                     [local, upstream, completed("unexpected")]):
            with self.subTest(rows=rows):
                self.configure_results()
                self.layout.execute.return_value = deepcopy(rows)
                self.assert_incomplete(self.execute())

    def test_missing_layout_stage_is_visible(self):
        self.request_optional_stages()
        self.layout.execute.return_value = [completed("solc-package-layout")]
        result = self.execute()
        self.assert_incomplete(result)
        self.assertIn({"tool": "upgrades-core", "status": "failed",
                       "code": "missing_stage_result"}, result["tools"])

    def test_compiler_failure_gates_dependent_execution(self):
        self.request_optional_stages()
        self.configure_results({"solc-package": {
            "tool": "solc-package", "status": "timed_out", "code": "fixture_timeout"}})
        result = self.execute()
        self.assert_incomplete(result)
        self.observe.assert_not_called()
        self.layout.execute.assert_not_called()
        self.scan.assert_not_called()
        for name in ("forge-package", "solc-package-layout", "upgrades-core", "slither"):
            self.assertIn({"tool": name, "status": "skipped", "code": "compiler_gate_failed"},
                          result["tools"])

    def test_invalid_encoding_keeps_inventory_skipped_and_package_incomplete(self):
        self.configure_results({"solc-package": {
            "tool": "solc-package", "status": "blocked", "code": "invalid_source_encoding"}})
        result = self.execute()
        self.assert_incomplete(result)
        self.inventory.assert_not_called()
        self.assertIn({"tool": "pashov-package", "status": "skipped",
                       "code": "invalid_source_encoding"}, result["tools"])


class PackageAdapterContractTests(unittest.TestCase):
    def setUp(self):
        self.worker = load_proposal("package_worker.py")
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        directory = self.stack.enter_context(tempfile.TemporaryDirectory())
        self.package = Path(directory)
        (self.package / "A.sol").write_text("contract A {}", encoding="utf-8")
        (self.package / "Record.t.sol").write_text("emit Observation(1, 10, 10, 0, 0);\n", encoding="utf-8")
        self.stack.enter_context(patch.object(self.worker, "PACKAGE", self.package))
        self.plan = {"sources": ["A.sol"], "tests": ["Record.t.sol"], "review": "recorded_relations"}
        self.invoke = Mock(side_effect=AssertionError("unexpected process invocation"))
        self.measure = self.stack.enter_context(patch.object(self.worker, "measured"))

    def compiler_output(self):
        return {"sources": {"A.sol": {}, "Record.t.sol": {}}, "contracts": {
            "A.sol": {"A": {"abi": [], "evm": {"bytecode": {"object": "6000"}}}}}}

    def compile_output(self, output, exit_code=0):
        self.measure.return_value = {"tool": "solc-package", "status": "completed",
                                     "exit_code": exit_code, "stdout": json.dumps(output)}
        scratch = Mock()
        with patch.object(self.worker, "Path", return_value=scratch):
            result = self.worker.compile_package(self.invoke, self.plan)
        scratch.write_bytes.assert_called_once()
        return result

    def test_valid_compiler_output_retains_contract_measurements(self):
        result = self.compile_output(self.compiler_output())
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["approved_solidity_inputs"], 2)
        self.assertEqual(result["contracts"][0]["bytecode_sha256"], sha256(b"6000").hexdigest())
        self.invoke.assert_not_called()

    def test_incomplete_compiler_output_cannot_complete(self):
        for output in ({}, {"sources": {}}, {"sources": {"other.sol": {}}, "contracts": {}},
                       {"sources": {"A.sol": {}, "Record.t.sol": {}}, "contracts": {}}):
            with self.subTest(output=output):
                result = self.compile_output(output)
                self.assertEqual(result["status"], "failed")
                self.assertEqual(result["code"], "invalid_compiler_output")

    def test_compiler_diagnostic_error_is_rejected(self):
        output = self.compiler_output()
        output["errors"] = [{"severity": "error", "type": "TypeError", "errorCode": "1"}]
        result = self.compile_output(output)
        self.assertEqual(result["code"], "compiler_rejected_package")
        self.assertEqual(result["diagnostics"][0]["severity"], "error")

    def recorder_output(self):
        cells = [1, 10, 10, 0, 0]
        log = {"address": "0xfixture", "topics": [self.worker.RELATION_TOPIC],
               "data": "0x" + "".join(f"{value:064x}" for value in cells)}
        return {"Record.t.sol:Recorder": {"test_results": {
            "test_RecordObservations()": {"status": "Success", "logs": [log]}}}}

    def observe_output(self, output):
        self.measure.return_value = {"tool": "forge-package", "status": "completed",
                                     "exit_code": 0, "stdout": json.dumps(output)}
        return self.worker.observe(self.invoke, self.plan)

    def test_valid_recorder_retains_observations_and_source_anchors(self):
        result = self.observe_output(self.recorder_output())
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["observations"], [[1, 10, 10, 0, 0]])
        self.assertEqual(result["observation_locations"], {"1": {"source": "Record.t.sol", "line": 1}})
        self.invoke.assert_not_called()

    def test_empty_or_failed_recorder_is_not_success(self):
        for status, logs in (("Success", []), ("Failure", [])):
            with self.subTest(status=status):
                output = self.recorder_output()
                test = output["Record.t.sol:Recorder"]["test_results"]["test_RecordObservations()"]
                test.update(status=status, logs=logs)
                result = self.observe_output(output)
                self.assertEqual(result["status"], "failed")
                self.assertEqual(result["code"], "observation_harness_incomplete")


class CurveValidationTests(unittest.TestCase):
    def setUp(self):
        self.worker = load_proposal("curve_fee_worker.py")
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.case = {"id": "trade-a", "reserve": 1000, "amount": 100, "amp": 100,
                     "coin": 0, "fee": 10**9, "admin": 5 * 10**9}
        self.observed = {"case": "trade-a", "received": 90, "fee": 9,
                         "balances": [1100, 906], "admin": [0, 4]}
        self.model = Mock()
        self.entry = Mock()
        self.entry.is_file.return_value = True
        self.runtime = Mock()
        self.runtime.is_dir.return_value = True
        self.stack.enter_context(patch.object(self.worker, "MODEL", self.model))
        self.stack.enter_context(patch.object(self.worker, "ENTRY", self.entry))
        self.stack.enter_context(patch.object(self.worker, "Path", return_value=self.runtime))
        self.measure = self.stack.enter_context(patch.object(self.worker, "measured"))
        self.invoke = Mock(side_effect=AssertionError("unexpected process invocation"))
        self.reset_payloads()

    def reset_payloads(self):
        self.model.read_bytes.side_effect = None
        self.model.read_bytes.return_value = json.dumps({"cases": [self.case]}).encode()
        self.measure.reset_mock()
        self.measure.return_value = {"tool": "curvesim", "status": "completed", "exit_code": 0,
                                     "stdout": json.dumps({"observations": [self.observed]}),
                                     "wall_ms": 3, "child_cpu_ms": 2}

    def execute(self):
        return self.worker.execute(self.invoke)

    def assert_invalid_input(self):
        result = self.execute()
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["code"], "curvesim_input_invalid")
        self.measure.assert_not_called()

    def assert_invalid_output(self):
        result = self.execute()
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["code"], "curvesim_output_invalid")
        self.assertIn("specification_sha256", result)

    def test_valid_acceptance_has_exact_accounting_and_retains_resources(self):
        result = self.execute()
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["code"], "curve_fee_reconciliation_verified")
        self.assertEqual(result["wall_ms"], 3)
        self.assertEqual(result["child_cpu_ms"], 2)
        self.assertEqual(result["specification_sha256"], sha256(self.model.read_bytes.return_value).hexdigest())
        check, = result["checks"]
        self.assertTrue(check["matched"])
        self.assertEqual(check["expected_gross_floor"], 99)
        self.assertEqual(check["expected_admin_fee"], 4)
        self.assertEqual(check["expected_balance"], [1100, 906])
        self.invoke.assert_not_called()

    def test_observations_are_matched_by_identity_not_position(self):
        second_case = dict(self.case, id="trade-b")
        second_observation = dict(self.observed, case="trade-b")
        self.model.read_bytes.return_value = json.dumps({"cases": [self.case, second_case]}).encode()
        self.measure.return_value["stdout"] = json.dumps({"observations": [second_observation, self.observed]})
        result = self.execute()
        self.assertEqual(result["status"], "completed")
        self.assertEqual([check["case"] for check in result["checks"]], ["trade-a", "trade-b"])

    def test_empty_missing_or_malformed_case_collections_fail_before_execution(self):
        for document in ([], None, {}, {"cases": []}, {"cases": {}}, {"cases": [None]},
                         {"cases": [self.case, self.case]}):
            with self.subTest(document=document):
                self.reset_payloads()
                self.model.read_bytes.return_value = json.dumps(document).encode()
                self.assert_invalid_input()

    def test_case_identities_are_required_nonempty_unique_strings(self):
        for identity in (None, False, 1, "", " ", " leading", "trailing ", "bad\nidentity", "bad\x7fidentity"):
            with self.subTest(identity=identity):
                self.reset_payloads()
                case = dict(self.case, id=identity)
                self.model.read_bytes.return_value = json.dumps({"cases": [case]}).encode()
                self.assert_invalid_input()
        self.reset_payloads()
        case = dict(self.case)
        del case["id"]
        self.model.read_bytes.return_value = json.dumps({"cases": [case]}).encode()
        self.assert_invalid_input()

    def test_case_financial_values_reject_bools_nonintegers_and_negatives(self):
        for field in ("reserve", "amount", "amp", "coin", "fee", "admin"):
            for value in (True, False, -1, 1.5, "1", None):
                with self.subTest(field=field, value=value):
                    self.reset_payloads()
                    case = dict(self.case, **{field: value})
                    self.model.read_bytes.return_value = json.dumps({"cases": [case]}).encode()
                    self.assert_invalid_input()

    def test_case_domain_bounds_and_missing_fields(self):
        for field, value in (("reserve", 0), ("amount", 0), ("amp", 0), ("coin", 2),
                             ("fee", self.worker.PRECISION + 1), ("admin", self.worker.PRECISION + 1)):
            with self.subTest(field=field, value=value):
                self.reset_payloads()
                self.model.read_bytes.return_value = json.dumps({"cases": [dict(self.case, **{field: value})]}).encode()
                self.assert_invalid_input()
        for field in self.case:
            with self.subTest(missing=field):
                self.reset_payloads()
                case = dict(self.case)
                del case[field]
                self.model.read_bytes.return_value = json.dumps({"cases": [case]}).encode()
                self.assert_invalid_input()

    def test_input_read_and_json_failures_are_not_vacuous_success(self):
        for data in (b"{", b"\xff"):
            with self.subTest(data=data):
                self.reset_payloads()
                self.model.read_bytes.return_value = data
                self.assert_invalid_input()
        self.reset_payloads()
        self.model.read_bytes.side_effect = OSError("fixture unreadable")
        self.assert_invalid_input()

    def test_missing_empty_or_malformed_output_collections_are_rejected(self):
        for document in ([], None, {}, {"observations": []}, {"observations": {}},
                         {"observations": [None]}, {"observations": [self.observed, self.observed]}):
            with self.subTest(document=document):
                self.reset_payloads()
                self.measure.return_value["stdout"] = json.dumps(document)
                self.assert_invalid_output()
        self.reset_payloads()
        self.measure.return_value["stdout"] = "{"
        self.assert_invalid_output()

    def test_duplicate_and_missing_observation_identities_are_rejected(self):
        second_case = dict(self.case, id="trade-b")
        for observations in ([self.observed, self.observed],
                             [self.observed, dict(self.observed, case="unexpected")],
                             [self.observed]):
            with self.subTest(observations=observations):
                self.reset_payloads()
                self.model.read_bytes.return_value = json.dumps({"cases": [self.case, second_case]}).encode()
                self.measure.return_value["stdout"] = json.dumps({"observations": observations})
                self.assert_invalid_output()

    def test_malformed_or_missing_observation_identity_is_rejected(self):
        for identity in (None, False, 1, "", " ", " trailing ", "bad\nidentity", "unexpected"):
            with self.subTest(identity=identity):
                self.reset_payloads()
                self.measure.return_value["stdout"] = json.dumps({
                    "observations": [dict(self.observed, case=identity)]})
                self.assert_invalid_output()
        self.reset_payloads()
        observed = dict(self.observed)
        del observed["case"]
        self.measure.return_value["stdout"] = json.dumps({"observations": [observed]})
        self.assert_invalid_output()

    def test_output_financial_values_are_strict_nonnegative_integers(self):
        for field in ("received", "fee", "balances", "admin"):
            for value in (True, False, -1, 1.5, "1", None):
                with self.subTest(field=field, value=value):
                    self.reset_payloads()
                    observed = deepcopy(self.observed)
                    if field in ("balances", "admin"):
                        observed[field][0] = value
                    else:
                        observed[field] = value
                    self.measure.return_value["stdout"] = json.dumps({"observations": [observed]})
                    self.assert_invalid_output()

    def test_output_balance_shapes_and_missing_fields_are_rejected(self):
        for field in ("balances", "admin"):
            for value in (None, {}, "00", [], [0], [0, 0, 0]):
                with self.subTest(field=field, value=value):
                    self.reset_payloads()
                    observed = dict(self.observed, **{field: value})
                    self.measure.return_value["stdout"] = json.dumps({"observations": [observed]})
                    self.assert_invalid_output()
        for field in self.observed:
            with self.subTest(missing=field):
                self.reset_payloads()
                observed = dict(self.observed)
                del observed[field]
                self.measure.return_value["stdout"] = json.dumps({"observations": [observed]})
                self.assert_invalid_output()

    def test_validly_shaped_accounting_disagreement_is_distinct_from_invalid_output(self):
        for field in ("received", "fee", "balances", "admin"):
            with self.subTest(field=field):
                self.reset_payloads()
                observed = deepcopy(self.observed)
                if field in ("balances", "admin"):
                    observed[field][1] += 1
                else:
                    observed[field] += 3
                self.measure.return_value["stdout"] = json.dumps({"observations": [observed]})
                result = self.execute()
                self.assertEqual(result["status"], "failed")
                self.assertEqual(result["code"], "curve_fee_reconciliation_disagrees")
                self.assertFalse(result["checks"][0]["matched"])

    def test_timeout_and_execution_failures_do_not_become_output_success(self):
        for status, exit_code in (("timed_out", None), ("failed", 1), ("skipped", 0),
                                  ("blocked", 0), ("unavailable", 0), ("completed", 1)):
            with self.subTest(status=status, exit_code=exit_code):
                self.reset_payloads()
                self.measure.return_value.update(status=status, exit_code=exit_code, code="fixture")
                result = self.execute()
                self.assertNotEqual(result["status"], "completed")
                self.assertEqual(result["code"], "fixture" if status == "timed_out"
                                 else "curvesim_execution_failed")
                self.assertIn("specification_sha256", result)

    def test_missing_runtime_does_not_read_model_or_invoke_measurement(self):
        self.entry.is_file.return_value = False
        result = self.execute()
        self.assertEqual(result["status"], "unavailable")
        self.assertEqual(result["code"], "optional_runtime_missing")
        self.model.read_bytes.assert_not_called()
        self.measure.assert_not_called()

    def test_direct_assessment_also_rejects_invalid_identity_and_boolean_quantity(self):
        for observed in (dict(self.observed, case="different"), dict(self.observed, received=False)):
            with self.subTest(observed=observed), self.assertRaises(ValueError):
                self.worker.assess(self.case, observed)


if __name__ == "__main__":
    unittest.main()
