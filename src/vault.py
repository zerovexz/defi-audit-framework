"""Host adapter for the fixed, authorized local Solidity vault benchmark."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time

from foundation import Blocked, bounded_read, local_path
import package_gate
import model_scope

VAULT_CASES = ("vault-verify", "vault-invalid", "vault-probe", "vault-delay", "vault-model", "vault-sequence",
               "vault-erc4626", "vault-lending", "vault-amm", "vault-engine-check", "vault-package", "vault-models")
WALL_SECONDS = 26
LEASE_SECONDS = 38
RESULT_LIMIT = 1024 * 1024
PINNED = {
    "fixtures/vault/Vault.sol": "0d8fb26acecb09f788bc9a68ea8ac54fa602a15b52b24e1893b7abc68ed95cd3",
    "fixtures/vault/Vault.t.sol": "f27510ca1148fb3fe25b780589c42922ec42c6fcff983609d3a319e54acdf4bd",
    "fixtures/vault/foundry.toml": "7963be69ba382c88695867f2197b3916063081326147a8029697f73dced38fe8",
    "fixtures/vault/invalid.sol": "87067cd22e5aaf10161930885900c1d07d00bdeadff66987b3c4d4ac40fb6427",
    "projects/vault.json": "92fef0febecd0b97014a7b560c89245b4c500c9f0d8154032cb37ad77978e3dd",
}


SEQUENCE_PINS = {
    "projects/sequence.json": "512c9f1e32ae1b7f12a1eb4fb3d2f32c9779899999dc083eebba42345df3179f",
    "fixtures/sequence/StatefulVault.sol": "97243dc83ad4bb65078ff7e78276a4247cd6489340c9fd5ddf882f03383ec3b7",
    "fixtures/sequence/Sequence.t.sol": "19383c80e1443aee6984bb41d42d6aa59f9bdfe820263b9c22298492cd20616c",
    "fixtures/sequence/foundry.toml": "b876d162cf8e89790baea879dd62c57c388017673718d58d5350c1a50744373c",
    "fixtures/sequence/vendor/Asserts.sol": "0abce68a5ba6d55aff2fad830af18012870d5f43c980d988c2fd5837b59ee5f5",
    "fixtures/sequence/vendor/CryticAsserts.sol": "73945cc342f288297f33968287323f9efce30b3eb456a6f90b5c795795a28172",
}


ERC4626_PINS = {
    "projects/erc4626.json": "b6d1fd493ecf63ea384d7a614551538e8086467f184e9f361c4d1f77a13ad866",
    "fixtures/erc4626/Vault.sol": "15746428f0ce0b7c603a56426cfa4c66e5d596dde08befe307a13247f071f818",
    "fixtures/erc4626/ConvertProperties.sol": "665d5c4ae80853bf3de521bd88755337cb63c7ae2051381686a83ab2b60984c5",
    "fixtures/erc4626/VaultCompliance.t.sol": "dafb9e56a7e681fa39fd539659d7963ff40a09be2149cff45753313cc2309dcc",
    "fixtures/erc4626/foundry.toml": "e1cbff7ba08187982cffd5162b5ebe45058df485eeb2a0499ac3c6dc217204b9",
}


LENDING_PINS = {
    "projects/lending.json": "79c57769648e0fdc995da0f1b489c5b2b07a030586f6b77808c5568c5f21b0b8",
    "fixtures/lending/LendingLedger.sol": "cc5956320814e4f9435c001fb4077ca6ab662e457891d0c97bac35ccfa62b8d4",
    "fixtures/lending/Lending.t.sol": "21543720d9dcdaa5ba971d9a4408a34eaeefbe1574d89e5bb56f147d6836195d",
    "fixtures/lending/foundry.toml": "2a162b3f55a8dbc7d0b56ac29ca42740528fc0ce1f665e75940d6ef344206546",
}


AMM_PINS = {
    "projects/amm.json": "7aaeaa84fa4cf739c678a65ff12da1adb2a309b95812a5eae7fd3736f4bec2ec",
    "fixtures/amm/contracts/PoolLedger.sol": "b3eb7cdb6e37d6720e16ed196dc89bebccad89fe534af190d5d926934c589d7d",
    "fixtures/amm/checks/Pool.t.sol": "6aa828608a6b0ba2dcc62990d0e00d997e6b6941379b33d50c599e1aa63a5c86",
    "fixtures/amm/checks/PoolProperties.sol": "6ada28860e3076fd6c3464f868eca764a9413c8d0ae5943561620ea9e004ada0",
    "fixtures/amm/foundry.toml": "9de25805df0fb35d1c73e1a1dbcdb045171da16d006fbdcd36b111892cc9fa1d",
    "fixtures/amm/echidna.yaml": "7908ba1e15bb27811d818ee4db46bb3cc32959a16c27ff48969ae0f5585c69fe",
    "fixtures/amm/README.md": "b74c588907fed4b15958ce56d9db1608efb74a079d5e707042ce7ae53840e0be",
}


ENGINE_PINS = {
    "fixtures/engine-check/src/Accounting.sol": "1b99cfbfa17d60cdf3657d6a448b629ba64a08ea51c8819a77a73ff10bb1189a",
    "fixtures/engine-check/test/Accounting.t.sol": "4e55407326f91f34745cd25d21d38a6c669d6e4f9d7f9c346b23c45409dd035b",
    "fixtures/engine-check/foundry.toml": "cfe2cd668b00f92c7bdb08eedb16f5171f9d637456a69085842ec83388cced53",
}


def input_digest(root, kind=None, scope=None):
    hashes = {}
    pins = dict(PINNED)
    if kind == "vault-sequence":
        pins.update(SEQUENCE_PINS)
    if kind == "vault-erc4626":
        pins.update(ERC4626_PINS)
    if kind == "vault-lending":
        pins.update(LENDING_PINS)
    if kind == "vault-amm":
        pins.update(AMM_PINS)
    if kind == "vault-engine-check":
        pins.update(ENGINE_PINS)
    paths = (*pins, "tools/vault_runner.sh", "tools/vault_worker.py", "tools/slither-wheel.lock")
    if kind == "vault-sequence":
        paths += ("tools/sequence_worker.py",)
    if kind == "vault-erc4626":
        paths += ("tools/erc4626_worker.py",)
    if kind == "vault-lending":
        paths += ("tools/lending_worker.py", "tools/vendor/pashov/entry_points.py")
    if kind == "vault-amm":
        paths += ("tools/amm_worker.py", "tools/echidna_compile.py")
    if kind == "vault-engine-check":
        paths += ("tools/amm_worker.py", "tools/engine_worker.py", "tools/counterflow_entry.py",
                  "tools/locks/phase8-symbolic.lock")
    if kind == "vault-package":
        if not scope or scope.get("type") != "admitted_package":
            raise Blocked
        current = package_gate.make_scope(root, scope["project"], scope["source"], scope["manifest_sha256"])
        if current != scope:
            raise Blocked
        hashes["package"] = package_gate.sha256(json.dumps(scope, sort_keys=True).encode("ascii"))
        paths += ("src/package_gate.py", "src/ingestion.py", "src/foundation.py", "src/relations.py", "src/spec_library.py",
                  "tools/package_worker.py",
                  "tools/amm_worker.py", "tools/vendor/pashov/entry_points.py")
        if "requirement_binding" in scope:
            version = int(scope["requirement_binding"]["version"].split(".")[0])
            paths += tuple(f"specifications/defensive-requirements-v{index}.json" for index in range(1, version + 1))
        if "source_policy" in scope:
            paths += ("tools/semgrep_worker.py",)
        if "layout" in scope:
            paths += ("tools/nested_layout.py", "tools/package_layout.py")
            if scope["layout"]["upgrades_core"]:
                paths += ("tools/upgrades_core.cjs", "tools/locks/upgrades-core-package-lock.json")
    if kind == "vault-models":
        if not scope or scope != model_scope.from_record(root, scope):
            raise Blocked
        hashes["model_scope"] = package_gate.sha256(json.dumps(scope, sort_keys=True).encode("ascii"))
        paths += (model_scope.SOURCE, "src/model_scope.py", "tools/defensive_models.py", "tools/model_worker.py",
                  "tools/amm_worker.py", "fixtures/layout/Layout.sol", "fixtures/native-accounting/main.go",
                  "tools/deep_models.py", "tools/r1cs_reference.py", "fixtures/constraints/Conservation.circom",
                  "fixtures/constraints/Assertions.sol", "fixtures/native-accounting/ledger.rs",
                  "tools/tlc_worker.py", "tools/native_parity.py", "tools/proof_worker.py", "tools/nested_layout.py",
                  "tools/native_batch_worker.py", "tools/receipt_worker.py",
                  "tools/spec_assurance.py", "tools/proof_framing_worker.py", "tools/scribble_worker.py",
                  "tools/receipt_restart_worker.py")
        if "payout-mutation" in scope["engines"]:
            paths += ("tools/payout_mutation_worker.py",)
        if "mutmut" in scope["engines"]:
            paths += ("tools/mutmut_worker.py", "tools/mutmut_entry.py", "tools/locks/mutmut-3.10.0.json")
        if "litesvm" in scope["engines"]:
            paths += ("tools/litesvm_worker.py", "tools/build_litesvm.sh", "tools/litesvm_stage.py",
                      "tools/litesvm_preflight.py", "tools/locks/litesvm-native.json", "tools/locks/litesvm-host.sha256")
        if "tlc" in scope["engines"]:
            paths += ("fixtures/settlement/AsyncSettlement.tla", "fixtures/settlement/Verified.cfg",
                      "fixtures/settlement/Incorrect.cfg")
        if "gnark" in scope["engines"]:
            paths += ("fixtures/proofs/main.go", "fixtures/proofs/go.mod", "fixtures/proofs/go.sum")
        if "circom-proof" in scope["engines"]:
            paths += ("tools/circom_proof_worker.py", "tools/build_circom_proof.py", "tools/vendor/gnark-notices/modules.json")
        if "nested-layout" in scope["engines"]:
            paths += ("fixtures/layout/Nested.sol",)
        if {"native-batch", "native-admitted"}.intersection(scope["engines"]):
            paths += ("fixtures/native-batch/ledger.go", "fixtures/native-batch/ledger.rs", "src/native_cases.py")
        if {"receipt-replay", "receipt-restart"}.intersection(scope["engines"]):
            paths += ("tools/receipt_lab.py",)
        if "spec-assurance" in scope["engines"]:
            paths += (model_scope.ASSURANCE_SOURCE,)
        if "gnark-framing" in scope["engines"]:
            paths += ("fixtures/proof-framing/main.go", "fixtures/proof-framing/go.mod", "fixtures/proof-framing/go.sum")
        if "alloy" in scope["engines"]:
            paths += ("tools/alloy_worker.py",)
        if {"vyper", "vyper-admitted"}.intersection(scope["engines"]):
            paths += ("tools/vyper_worker.py", "tools/vyper_entry.py", "tools/locks/vyper-0.4.3-wheels.json")
        if "vyper-admitted" in scope["engines"]:
            paths += ("src/vyper_package.py", "src/package_gate.py", "src/ingestion.py")
            if scope.get("vyper_package", {}).get("profile") == "settlement-v1":
                paths += ("tools/vyper_settlement_worker.py", "fixtures/vyper-settlement/Observe.t.sol")
        if "reference-proof" in scope["engines"]:
            paths += ("tools/reference_proof_worker.py", "fixtures/reference-proof/main.go",
                      "fixtures/reference-proof/go.mod", "fixtures/reference-proof/go.sum")
        if "scipy" in scope["engines"]:
            paths += ("tools/reserve_worker.py", "tools/scipy_reserve.py", "tools/locks/scipy-1.16.3-wheels.json")
        if {"why3", "ortools", "quint"} & set(scope["engines"]):
            paths += ("tools/phase26_engines.py", "tools/phase26_entry.py", "tools/locks/phase26-engines.json")
        if "geth-evm" in scope["engines"]:
            paths += ("tools/geth_state_worker.py", "tools/phase26_engines.py", "tools/locks/phase26-engines.json")
        if "quint" in scope["engines"]:
            paths += ("tools/locks/quint-node-0.35.0.json",)
        if "clippy" in scope["engines"]:
            paths += ("tools/phase26_engines.py", "tools/clippy_policy.py", "tools/cargo_assurance.py",
                      "tools/locks/rust-1.92.0-native-tools.json")
        if "salib" in scope["engines"]:
            paths += ("tools/salib_worker.py", "tools/salib_entry.py", "tools/vendor/salib-1.5.2/sobol_estimators.py",
                      "tools/locks/scipy-1.16.3-wheels.json")
        if "hevm" in scope["engines"]:
            paths += ("tools/hevm_worker.py", "tools/hevm_launch.py")
        if "curvesim" in scope["engines"]:
            paths += ("tools/curve_fee_worker.py", "tools/curve_fee_entry.py", "tools/locks/curvesim-0.5.0-wheels.json")
        if "staticcheck" in scope["engines"]:
            paths += ("src/go_source.py", "tools/go_static_worker.py", "tools/go_static_entry.py")
        if "evmone" in scope["engines"]:
            paths += ("tools/evmone_worker.py",)
        if "scribble" in scope["engines"]:
            paths += ("fixtures/scribble/Reserve.sol", "fixtures/scribble/Observe.t.sol",
                      "tools/locks/scribble-package-lock.json", "tools/locks/scribble-solc-list.json")
    for path in paths:
        data = bounded_read(local_path(root, path), 65536)
        digest = hashlib.sha256(data).hexdigest()
        if path in pins and digest != pins[path]:
            raise Blocked
        hashes[path] = digest
    hashes["adapter"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    return hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()


def command(root, kind, scope=None):
    path = root.resolve()
    if kind not in VAULT_CASES or not path.drive.endswith(":"):
        raise Blocked
    script = "/mnt/" + path.drive[0].lower() + "/" + "/".join(path.parts[1:]) + "/tools/vault_runner.sh"
    wsl = Path(os.environ["SystemRoot"], "System32", "wsl.exe")
    args = [str(wsl), "-d", "Ubuntu-24.04", "-u", "root", "--exec",
            "/bin/sh", script, kind.removeprefix("vault-")]
    if kind == "vault-package":
        args.extend((scope["source"], scope["manifest_sha256"]))
    if kind == "vault-models":
        args.extend((",".join(scope["modules"]), ",".join(scope["engines"]) or "none"))
        for profile in ("native_package", "vyper_package", "go_package"):
            if profile in scope:
                args.extend((scope[profile]["source"], scope[profile]["sha256"]))
    return args


def stop(process):
    if process.stdin and not process.stdin.closed:
        process.stdin.close()
    try:
        process.wait(timeout=4)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def normalized(data):
    try:
        result = json.loads(data)
        statuses = {"completed", "failed", "blocked", "timed_out"}
        codes = {"containment_verified", "containment_denied", "timeout_control_failed",
                 "tool_version_mismatch", "compilation_or_output_error", "evm_unavailable",
                 "evm_prerequisite", "invalid_control_unexpectedly_built",
                 "unexpected_property_result", "static_analysis_incomplete",
                 "benchmark_controls_verified", "model_runtime_unavailable",
                 "model_comparison_failed", "model_comparison_verified",
                 "sequence_comparison_observed", "sequence_control_failed", "sequence_runtime_unavailable",
                 "erc4626_properties_observed", "erc4626_control_failed", "erc4626_runtime_unavailable",
                 "lending_controls_verified", "lending_control_failed", "lending_runtime_unavailable",
                 "amm_controls_verified", "amm_control_failed", "amm_runtime_unavailable",
                 "engine_pilots_verified", "engine_pilots_incomplete",
                 "package_checks_completed", "package_checks_incomplete", "package_runtime_unavailable",
                 "model_suite_verified", "model_suite_incomplete"}
        if result["schema"] != 1 or result["status"] not in statuses or result["code"] not in codes:
            raise ValueError
        if not isinstance(result["containment"], dict) or not isinstance(result["tools"], list):
            raise ValueError
        return result["status"], result["code"], result
    except (ValueError, KeyError, TypeError, RecursionError):
        return "failed", "invalid_worker_artifact", None


def markdown(task):
    head = [f"# Synthetic vault run {task['id']}", "",
            f"Task outcome: **{task['status']}** ({task['code']})",
            f"Evidence SHA-256: `{task['evidence_hash'] or 'pending'}`", ""]
    evidence = task.get("artifact", {}).get("observation")
    if not isinstance(evidence, dict) or "tools" not in evidence:
        return "\n".join(head)
    head.extend(("| Tool | Execution status |", "|---|---|"))
    for tool in evidence["tools"]:
        head.append(f"| {tool['tool']} | {tool['status']} |")
    for tool in evidence["tools"]:
        if tool["tool"] == "python-fraction":
            head.extend(("", "| Property | Control | Outcome |", "|---|---|---|"))
            for check in tool["checks"]:
                head.append(f"| {check['property']} | {check['control']} | {check['outcome']} |")
        elif tool["tool"] == "z3-model-pilot" and tool["status"] == "completed":
            head.extend(("", "Abstract rounding model, integer quantities 0–100.",
                         "", "| Control | Z3 violation query | Exhaustive mismatches |", "|---|---|---|"))
            for check in tool["checks"]:
                control = check["control"]
                head.append(f"| {control} | {check['solver_result']} | "
                            f"{tool['fraction_exhaustive_mismatches'][control]} |")
    if evidence.get("property") == "SEQ-001":
        head.extend(("", "| Sequence engine | Control | Verdict |",
                     "|---|---|---|"))
        for tool in evidence["tools"]:
            for control, verdict in tool.get("controls", {}).items():
                head.append(f"| Foundry | {control} | {verdict} |")
            if "control" in tool:
                head.append(f"| Medusa | {tool['control']} | {tool.get('outcome', 'incomplete')} |")
    head.extend(("", "Results apply only to the recorded fixture or abstract model. "
                 "Use JSON status for raw tool output and individual test evidence."))
    return "\n".join(head)


def run(queue, root, job, token, row):
    try:
        scoped = row["kind"] in {"vault-package", "vault-models"}
        scope = package_gate.bound_scope(queue, job) if scoped else None
        if row["input_hash"] != input_digest(root, row["kind"], scope):
            raise Blocked
        if row["kind"] in ("vault-verify", "vault-invalid", "vault-sequence", "vault-erc4626",
                           "vault-lending", "vault-amm", "vault-engine-check", "vault-package"):
            for name in ("forge", "solc"):
                if not local_path(root, "tools/vault-runtime/" + name).is_file():
                    return "blocked", "runtime_unavailable", None
        environment = {name: os.environ[name] for name in ("SystemRoot",) if name in os.environ}
        with tempfile.TemporaryFile(dir=root / "runs") as output, tempfile.TemporaryFile(dir=root / "runs") as error:
            with subprocess.Popen(command(root, row["kind"], scope), env=environment,
                                  stdin=subprocess.PIPE, stdout=output, stderr=error, bufsize=0) as process:
                deadline = time.monotonic() + WALL_SECONDS
                next_heartbeat = 0.0
                try:
                    while process.poll() is None:
                        if queue.get(job)["owner"] != token:
                            return None
                        now = time.monotonic()
                        if now >= deadline:
                            return "timed_out", "host_wall_limit", None
                        if now >= next_heartbeat:
                            try:
                                process.stdin.write(b"alive\n")
                            except BrokenPipeError:
                                pass
                            next_heartbeat = now + 0.5
                        time.sleep(0.05)
                    if process.returncode == 124:
                        return "timed_out", "runner_wall_limit", None
                    if scoped and process.returncode == 72:
                        return "blocked", "input_scope_changed", None
                    if process.returncode != 0:
                        return "failed", "linux_runner_exit", {"exit_code": process.returncode}
                    output.seek(0)
                    data = output.read(RESULT_LIMIT + 1)
                    if len(data) > RESULT_LIMIT:
                        return "failed", "artifact_limit", None
                    return normalized(data)
                finally:
                    stop(process)
    except Blocked:
        return "blocked", "input_scope_changed", None
    except (OSError, KeyError):
        return "blocked", "runner_unavailable", None
