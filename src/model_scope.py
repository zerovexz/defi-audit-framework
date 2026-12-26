"""Admission and scheduling for the pinned offline reference suite."""
import hashlib
import json
import re
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from foundation import Blocked, bounded_read, local_path
from ingestion import repository_path
import go_source
import native_cases
import vyper_package


SOURCE = "specifications/local-models-v1.json"
CATALOG_PIN = "7cebbf25fa3cfac8bcbcf14900d296c923408dcbad249d7a0de0f017ae0400c8"
ASSURANCE_SOURCE = "specifications/assurance-v1.json"
ASSURANCE_PIN = "f109df769bc69b6441cbc3b67d36452e0a65a967e11cb788a1530a8ebaa9696d"
MODULES = tuple("ABCDEFGHIJKLMNOPQR")
REFERENCE_PREFIX = "fixtures/reference-proof/"
VERIFICATION_INPUTS = {
    "circom-proof": {
        "fixtures/proofs/circom/import.go": "01f0f00c1c2a40cd72e7c5a89d28d68dab5c3b3429a474183f33440e84302a28",
        "fixtures/proofs/circom/main.go": "12c272dc5afe2d8dbc11934ad0c77923d67eaa7323680a24c91b1726fb0d245f",
        "fixtures/proofs/replay/main.go": "2ff85213b6076e9794d7f4b2c3eb72b5a95b4b4a86171659e52b4be8bb14316c",
        "fixtures/proofs/go.mod": "e29b523d8acb7fe3688d5e961c88d1afc83b3ae3eb9419e856057f72adde4ae6",
        "fixtures/proofs/go.sum": "abd4b3bb4d5780493e30502ee6279481cb653ece814fd65188fddcea2a7191f4",
    },
    "litesvm": {
        "fixtures/litesvm-system-transfer/src/main.rs": "146debfe52a623ea9c7bb882f743e00d67285f68567c44304e19df986d55524d",
        "fixtures/litesvm-system-transfer/Cargo.toml": "f9a0246dc6e133e65d2990a2f137106cbf4f898a6bb3259206396bb31cb5141a",
        "fixtures/litesvm-system-transfer/Cargo.lock": "2e41d73af7bdb0872ca3f5c2741928b375345ab73095a7a2141932365ba6c67a",
        "tools/locks/litesvm-linux.json": "0288848cf1c56fc67abda2261b74e137ee882d11032fd455afbd306230fcc196",
    },
    "circuit": {
        "fixtures/constraints/Conservation.circom": "81ad748fc74823c173e15e3d957140d3071eca91ec2f312f0958306f3f794ab2",
    },
    "mutmut": {
        "fixtures/test-assurance/arithmetic.py": "ef31b48cae3749f91622f3b5e9c85e6f30d5ec03abf06349bc1f0c34de73dd6d",
        "fixtures/test-assurance/arithmetic_suite.py": "bbd7d43df07f49d71a98d939176312bd7901a76cf97f298694b37e27cf077de2",
    },
    "payout-mutation": {
        "fixtures/test-assurance/payout_reference.py": "7f447668f11b2b0a8cfcc0d279479b64e0aac48c704f906063c9c6ed9f9626fd",
    },
    "geth-evm": {
        "fixtures/engine-expansion/state-genesis.json": "4c1e13f519e46542369b8dfa93d9ac6d6dde42897034a4023221f9f91a11665b",
        "fixtures/engine-expansion/state-accepted.hex": "95e4c1ff81a69caa72a7043d266f3399fad7877cd40369fea02308403a9b9ad1",
        "fixtures/engine-expansion/state-rejected.hex": "715e11031b559b5b6d077790665c4c47f4eb8f79cba1c9052898e325cd9422e0",
        "fixtures/engine-expansion/StateObserver.t.sol": "1fd07fd78878c8f216195318134c0b23a948cf87b5826ad9652a25f75adaeedf",
    },
    "clippy": {"assessments/p26-clippy/cargo-assessment.json": "963deedf0f40c9933a485da259937543018069dd5ae4909dbbd0de54c0ffb1c5"},
    "why3": {
        "fixtures/engine-expansion/ReserveLoop.mlw": "e7f9d4ea5d318bf7789a959bee5d5404fd9374d3ff232a6f37727e15fc73764f",
        "fixtures/engine-expansion/ReserveOpposed.mlw": "6633cf43d3ab7a5c22c21f50d3f5c1bbc08923ee335332d28eafb1b898ce7799",
    },
    "ortools": {"fixtures/engine-expansion/reserve-flow.json": "fa3e7224c5672527ec394891ce173bfdb8eaf80f113581775787c366e7f42508"},
    "quint": {"fixtures/engine-expansion/settlement_gate.qnt": "5550d2b36f94a4b12bd0d7b0ed4f060949e7a912e979e6e30c473d12a294f3fd"},
    "curvesim": {"fixtures/curve-fees/pool-fees.json": "d24cb5c4ce5f678f771db6b70d6bee10e3fdcfbcac69b2c9af11fa64fa561309"},
    "evmone": {
        "fixtures/evm-comparison/words.json": "b5c49fe2d36a1bb87c7d1a6341a26c9a6e2b34a88d6139ba25573742f7cad8c0",
        "fixtures/evm-comparison/ObserveWords.sol": "4728171407adcee7eb509e9f983a2faebd0bc2e62122e9bb76af620c66f8177e",
    },
    "hevm": {"fixtures/evm-half/half.json": "a71f52d418c14fd434c3e81b0753632a86e5f9a6e6e237467bbaab26976a1349"},
    "reference-proof": {
        "fixtures/reference-proof/multiply/proof.json": "8a4abdb49e6f8c9758ab6e7918098e9cea6d10a892df313232b9677853a2a1d3",
        "fixtures/reference-proof/multiply/public.json": "2d007f0ca4e3df2f8488d39c5ba31646562ba63aed625a25d1ce04d6d1da87bf",
        "fixtures/reference-proof/multiply/verification_key.json": "b46d10fe8624f0d8d42185bfd6b18250f03466bea2191181d50957568a186bf1",
        "fixtures/reference-proof/square/proof.json": "6575e703291778fa999087d07197a9b1032dbcb29ecce2302c741f400f04ffc5",
        "fixtures/reference-proof/square/public.json": "9303e928016b067399e0cbd54c91cc8e5187ab7be22bead8efd97785dbf479f3",
        "fixtures/reference-proof/square/verification_key.json": "e9043ba43d5d916272f73d5eca428fc5162a964aec5410393d383c3106cc9202",
    },
    "scipy": {"fixtures/reserve-feasibility/portfolio.json": "8689b2d9c3c595f9bb88d0ad7693dee6dbec84cb2907bf66a6bbfb74e0200171"},
    "salib": {"fixtures/salib-liquidity/liq-sensitivity.json": "ae874f1f394e117288a45d1b86dd7f8cac5ba0ff5aaa62b4b1acf111e2846830"},
    "alloy": {"fixtures/relational-settlement/Journal.als": "ae48a59a4602083b7bb87bf75baa4ecffaebeed6d69fc49caa1af862f3c6a514"},
    "vyper": {
        "fixtures/vyper-preview/Preview.vy": "042a6db30111256ab64bcbfb44abccc39a54275b27d8927984c751d84160f518",
        "fixtures/vyper-preview/Invalid.vy": "ee006dc069dcafd88b50375e9a2f9e2f7c51b81a8482a1460e10ad07f4617dc6",
        "fixtures/vyper-preview/Observe.t.sol": "de6efbd4f48633350477d8ac2047149a1fd32520f6d87bd6567a0acaaaa58ee2",
    },
}
SETTLEMENT_RECORDER = "fixtures/vyper-settlement/Observe.t.sol"
SETTLEMENT_RECORDER_PIN = "6ea76ddf47f4cfa569f75faea4d565acf22ebd875aaabfdf3a2eb88177655390"
VERIFICATION_INPUTS["vyper-admitted"] = {
    name: pin for name, pin in VERIFICATION_INPUTS["vyper"].items() if not name.endswith("/Preview.vy")
}
ENGINE_MODULES = {
    "layout": "C", "z3": "NO", "cvc5": "NO", "simpy": "R", "go": "P",
    "smtchecker": "E", "stress": "I", "state-space": "O", "rust": "P", "circuit": "Q", "tlc": "O", "parity": "P",
    "gnark": "Q", "nested-layout": "C", "native-batch": "P", "receipt-replay": "O",
    "spec-assurance": "E", "gnark-framing": "Q", "scribble": "E", "receipt-restart": "O",
    "alloy": "O", "vyper": "E", "native-admitted": "P",
    "reference-proof": "Q", "scipy": "I", "salib": "I", "vyper-admitted": "E", "hevm": "E", "evmone": "E", "curvesim": "G", "staticcheck": "P",
    "why3": "E", "ortools": "I", "quint": "R", "clippy": "P", "geth-evm": "E",
    "payout-mutation": "R",
    "mutmut": "E",
    "litesvm": "P",
    "circom-proof": "Q",
}
OPT_IN = {"circom-proof", "tlc", "parity", "gnark", "nested-layout", "native-batch", "receipt-replay",
          "spec-assurance", "gnark-framing", "scribble", "receipt-restart", "alloy", "vyper", "native-admitted",
          "reference-proof", "scipy", "salib", "vyper-admitted", "hevm", "evmone", "curvesim", "staticcheck",
          "why3", "ortools", "quint", "clippy", "geth-evm", "payout-mutation", "mutmut", "litesvm"}
ASSESSMENT_PROFILES = {
    "circom-conservation-proof": (["Q"], ["circuit", "circom-proof"]),
    "solana-system-transfer": (["P"], ["litesvm"]),
    "arithmetic-test-assurance": (["E"], ["mutmut"]),
    "payout-test-assurance": (["R"], ["payout-mutation"]),
    "stableswap-fees": (["G"], ["curvesim"]),
    "evm-rounding": (["E"], ["evmone", "hevm", "spec-assurance"]),
    "reserve-feasibility": (["I"], ["stress", "scipy"]),
    "settlement-recovery": (["O"], ["tlc", "receipt-restart", "alloy"]),
    "reserve-deduction": (["E"], ["why3"]),
    "integer-reserve-routing": (["I"], ["ortools"]),
    "settlement-sampling": (["R"], ["quint"]),
    "native-checked-arithmetic": (["P"], ["clippy"]),
    "evm-state-conformance": (["E"], ["geth-evm"]),
}
NAMES = dict(zip(MODULES, (
    "Authorization", "Token integration", "Storage and upgrades", "Message authorization",
    "Exact financial math", "Lending and credit", "AMM mathematics", "Oracle dependencies",
    "Liquidity stress", "Stable backing", "Derivatives margin", "Staking and rewards",
    "Governance", "Cross-contract accounting", "Cross-chain accounting", "Native financial execution",
    "Public-input binding", "Settlement and recovery",
)))
PILOTS = {
    "E": ("E12-COMPILER-ASSERT", "smtchecker", "Source-generated BMC queries for two arithmetic contracts"),
    "I": ("I12-GRID", "stress", "Fixed 27-point solvency and withdrawal scenario grid"),
    "O": ("O12-FINITE-CONSERVATION", "state-space", "Reachable states for two ideal finalized receipts"),
    "P": ("P-TRANSFER / P-ROLLBACK", "rust", "Checked integer accounting on existing native controls"),
    "Q": ("Q12-R1CS-CONSERVE", "circuit", "Compiled BN254 constraint with one externally supplied public input"),
}


def catalog(root):
    raw = bounded_read(local_path(root, SOURCE), 65536)
    if hashlib.sha256(raw).hexdigest() != CATALOG_PIN:
        raise Blocked
    return raw


def selection(modules, engines=None):
    if not modules or any(module not in MODULES for module in modules) or len(modules) != len(set(modules)):
        raise Blocked
    modules = sorted(modules)
    available = [tool for tool, covers in ENGINE_MODULES.items() if not set(covers).isdisjoint(modules)]
    if engines is None:
        engines = [engine for engine in available if engine not in OPT_IN]
    if len(engines) != len(set(engines)) or any(tool not in available for tool in engines):
        raise Blocked
    selected = set(engines)
    if 'circom-proof' in selected and (modules != ['Q'] or selected != {'circuit', 'circom-proof'}):
        raise Blocked
    expansion = {"why3", "ortools", "quint", "clippy", "geth-evm", "mutmut", "litesvm"}
    # Expanded runtimes are qualified as standalone profiles within the existing jail budget.
    if selected & expansion and len(selected) != 1:
        raise Blocked
    vyper_engines = {"vyper", "vyper-admitted"}
    if ("staticcheck" in selected and not selected <= {"staticcheck", "go", "rust"}):
        raise Blocked
    if (vyper_engines <= selected or {"native-admitted", "vyper-admitted"} <= selected
            or ("scribble" in selected and vyper_engines & selected)
            or ({"alloy", "tlc"} & selected and (vyper_engines | {"scribble"}) & selected)
            or ("evmone" in selected and (vyper_engines | {"alloy", "tlc", "scribble", "scipy", "salib"}) & selected)
            or ({"scipy", "salib"} & selected and (vyper_engines | {"alloy", "tlc", "scribble"}) & selected)):
        raise Blocked
    return {"modules": modules, "engines": [tool for tool in available if tool in engines]}


def verification_inputs(root, engines):
    inputs = {}
    for engine in engines:
        for name, digest in VERIFICATION_INPUTS.get(engine, {}).items():
            data = bounded_read(local_path(root, name), 256 << 10 if engine == "litesvm" else 16384)
            if hashlib.sha256(data).hexdigest() != digest:
                raise Blocked
            inputs[name] = (data, digest)
    return inputs


def native_input(root, source, pin):
    if not isinstance(pin, str) or not re.fullmatch(r"[a-f0-9]{64}", pin):
        raise Blocked
    if not isinstance(source, str):
        raise Blocked
    directory = repository_path(root, source)
    raw = bounded_read(local_path(directory, native_cases.MANIFEST), native_cases.MAX_BYTES)
    if hashlib.sha256(raw).hexdigest() != pin:
        raise Blocked
    package = native_cases.read(raw)
    return raw, {"source": source, "sha256": pin, "schema": package["schema"],
                 "wire_format": package["wire_format"], "unit": package["unit"],
                 "case_count": len(package.get("cases", package.get("transactions", [])))}


def from_record(root, record):
    native = record.get("native_package")
    admission = (native["source"], native["sha256"]) if native else None
    vyper = record.get("vyper_package")
    vyper_approval = (vyper["source"], vyper["sha256"]) if vyper else None
    go = record.get("go_package")
    go_approval = (go["source"], go["sha256"]) if go else None
    return scope(root, record["project"], record["modules"], record["engines"],
                 native=admission, vyper=vyper_approval, go=go_approval)


def scope(root, name, modules, engines=None, *, native=None, vyper=None, go=None):
    catalog(root)
    plan = selection(modules, engines)
    scope_data = {"schema": 1, "type": "model_suite", "project": name, "source": SOURCE,
            "manifest_sha256": CATALOG_PIN, "category": "pinned synthetic defensive properties",
            "capabilities": ["exact_reference", *plan["engines"]], "modules": plan["modules"],
            "engines": plan["engines"], "environment": "isolated-local-wsl", "network": False,
            "authorization": "project_owned_pinned_model_suite"}
    inputs = verification_inputs(root, plan["engines"])
    if inputs:
        scope_data["verification_input_sha256"] = {name: digest for name, (_, digest) in inputs.items()}
    if ("native-admitted" in plan["engines"]) != (native is not None):
        raise Blocked
    if native is not None:
        _, scope_data["native_package"] = native_input(root, *native)
    if ("vyper-admitted" in plan["engines"]) != (vyper is not None):
        raise Blocked
    if vyper is not None:
        _, scope_data["vyper_package"] = vyper_package.approve(root, *vyper)
        if scope_data["vyper_package"]["profile"] == vyper_package.SETTLEMENT:
            recorder = bounded_read(local_path(root, SETTLEMENT_RECORDER), 16384)
            if hashlib.sha256(recorder).hexdigest() != SETTLEMENT_RECORDER_PIN:
                raise Blocked
            scope_data.setdefault("verification_input_sha256", {})[SETTLEMENT_RECORDER] = SETTLEMENT_RECORDER_PIN
    if ("staticcheck" in plan["engines"]) != (go is not None):
        raise Blocked
    if go is not None:
        _, scope_data["go_package"] = go_source.approve(root, *go)
    return scope_data


def describe(root):
    data = json.loads(catalog(root))
    result = {}
    for module, name in NAMES.items():
        properties = [{key: item[key] for key in ("id", "title", "assumptions")}
                      for item in data["specifications"] if item["module"] == module]
        result[module] = {"name": name, "scope": "synthetic_calibration", "properties": properties,
                          "compatible_engines": ["exact_reference"] * (module != "C") +
                          [engine for engine, covers in ENGINE_MODULES.items() if module in covers]}
        if module in PILOTS:
            prop, engine, bound = PILOTS[module]
            result[module]["fixed_engine_pilots"] = [{"property": prop, "engine": engine, "bound": bound}]
        if module == "E":
            result[module]["fixed_engine_pilots"].extend([
                {"property": "E28-ARITHMETIC-SUITE", "engine": "mutmut",
                 "bound": "Two arithmetic operator replacements on a synthetic balance fixture with two pytest suites",
                 "opt_in": True},
                {"property": "E26-EVM-STATE-TRANSITION", "engine": "geth-evm",
                 "bound": "shared pinned bytecode with actual return, write and rollback observations in two engines",
                 "opt_in": True},
                {"property": "E26-RESERVE-PARTITION", "engine": "why3",
                 "bound": "generated WhyML cash-conservation, loop-termination and opposed postcondition obligations",
                 "opt_in": True},
                {"property": "E15-CREDIT-RECONCILES", "engine": "spec-assurance",
                 "bound": "independent integer identities, checked units, bounded domain and rounding", "opt_in": True},
                {"property": "E15-INSTRUMENTED-IDENTITY", "engine": "scribble",
                 "bound": "fixed recorded balance update with correct and incorrect annotation", "opt_in": True},
                {"property": "E16-VYPER-SHARE-PREVIEW", "engine": "vyper",
                 "bound": "pinned Vyper compiler, type control and deployed share conversion cases", "opt_in": True},
                {"property": "E16-VYPER-SHARE-PREVIEW", "engine": "vyper-admitted",
                 "bound": "approved single-file or closed Vyper source map and pinned share observers", "opt_in": True},
                {"property": "P25-VYPER-SETTLEMENT", "engine": "vyper-admitted",
                 "bound": "approved closed two-component settlement, pinned ABIs and runtime funding and retry",
                 "opt_in": True},
                {"property": "E17-UNSIGNED-HALVING-EQUIVALENCE", "engine": "hevm",
                 "bound": "fixed pure arithmetic bytecode and bounded symbolic calldata", "opt_in": True},
                {"property": "E18-CONCRETE-EVM-SEMANTICS", "engine": "evmone",
                 "bound": "fixed return and revert bytes in evmone and offline Forge", "opt_in": True},
            ])
        if module == "C":
            result[module]["fixed_engine_pilots"] = [
                {"property": "C13-NESTED-LAYOUT", "engine": "nested-layout",
                 "bound": "compiler layouts for a fixed nested mapping struct and append-only control", "opt_in": True}]
        if module == "O":
            result[module]["fixed_engine_pilots"].append(
                {"property": "O13-SETTLEMENT-RECOVERY", "engine": "tlc",
                 "bound": "two committed receipts and weak fairness of recovery and settlement", "opt_in": True})
            result[module]["fixed_engine_pilots"].append(
                {"property": "O14-RECEIPT-RECOVERY", "engine": "receipt-replay",
                 "bound": "local process handoff with fixture-only authenticated receipts and ideal finality", "opt_in": True})
            result[module]["fixed_engine_pilots"].append(
                {"property": "O15-RECEIPT-RESTART", "engine": "receipt-restart",
                 "bound": "fixed approved checkpoint, subsequent process and replay/backing controls", "opt_in": True})
            result[module]["fixed_engine_pilots"].append(
                {"property": "O16-JOURNAL-PARTITION", "engine": "alloy",
                 "bound": "two receipts, SAT/UNSAT controls and the independent SAT4J solver", "opt_in": True})
        if module == "P":
            result[module]["fixed_engine_pilots"].append(
                {"property": "P28-SYSTEM-TRANSFER", "engine": "litesvm",
                 "bound": "Built-in System Program transfer, simulation, fees and two-instruction rollback",
                 "opt_in": True})
            result[module]["fixed_engine_pilots"].append(
                {"property": "P26-RUST-CHECKED-ARITHMETIC", "engine": "clippy",
                 "bound": "one scoped integer arithmetic source policy in an offline two-crate workspace", "opt_in": True})
            result[module]["fixed_engine_pilots"].append(
                {"property": "P13-NATIVE-DIFFERENTIAL", "engine": "parity",
                 "bound": "14 fixed uint64 inputs covering posting, cancellation and width boundaries", "opt_in": True})
            result[module]["fixed_engine_pilots"].append(
                {"property": "P14-BATCH-ATOMICITY", "engine": "native-batch",
                 "bound": "fixed three-account posting batches shared by Go and Rust", "opt_in": True})
            result[module]["fixed_engine_pilots"].append(
                {"property": "P17-NATIVE-SCHEMA", "engine": "native-admitted",
                 "bound": "digest-approved data-only case manifest and two immutable processors", "opt_in": True})
            result[module]["fixed_engine_pilots"].append(
                {"property": "P19-GO-ASSIGNMENT-USED", "engine": "staticcheck",
                 "bound": "one rule on an explicitly approved dependency-free Go module", "opt_in": True})
        if module == "Q":
            result[module]["fixed_engine_pilots"].append(
                {"property": "Q28-CIRCOM-GROTH16", "engine": "circom-proof",
                 "bound": "One Circom R1CS, ephemeral setup, six pairing checks and one unsatisfied witness",
                 "opt_in": True})
            result[module]["fixed_engine_pilots"].append(
                {"property": "Q13-BOUNDED-SUM-PROOF", "engine": "gnark",
                 "bound": "BN254 Groth16 proof of a bounded public sum under ephemeral test setup", "opt_in": True})
            result[module]["fixed_engine_pilots"].append(
                {"property": "Q15-PROOF-FRAMING", "engine": "gnark-framing",
                 "bound": "bounded encoded proof input, public statement and setup key controls", "opt_in": True})
            result[module]["fixed_engine_pilots"].append(
                {"property": "Q17-EXTERNAL-PROOF", "engine": "reference-proof",
                 "bound": "pinned externally generated Circom/snarkjs Groth16 vectors", "opt_in": True})
        if module == "G":
            result[module]["fixed_engine_pilots"] = [
                {"property": "G18-STABLESWAP-FEE-RECONCILIATION", "engine": "curvesim",
                 "bound": "four fixed two-coin balanced trades and an exact integer bracket", "opt_in": True}]
        if module == "I":
            result[module]["fixed_engine_pilots"].append(
                {"property": "I17-RING-FENCED-LIQUIDITY", "engine": "scipy",
                 "bound": "ring-fenced reserve and shared pool against exact feasibility identity", "opt_in": True})
            result[module]["fixed_engine_pilots"].append(
                {"property": "I25-MULTIVARIATE-LIQUIDITY", "engine": "salib",
                 "bound": "three independent binary inputs with exact variance and monotonicity checks", "opt_in": True})
            result[module]["fixed_engine_pilots"].append(
                {"property": "I26-INTEGER-RESERVE-ROUTING", "engine": "ortools",
                 "bound": "four-arc integer min-cost flow and exact infeasibility and optimality controls", "opt_in": True})
        if module == "R":
            result[module]["fixed_engine_pilots"] = [
                {"property": "R26-SETTLEMENT-PARTITION", "engine": "quint",
                 "bound": "seeded bounded sampling of conservation and lifecycle conditions", "opt_in": True},
                {"property": "R27-PAYOUT-TEST-ASSURANCE", "engine": "payout-mutation",
                 "bound": "named mutations on three synthetic FIFO claims with 875 exact cases",
                 "opt_in": True},
            ]
    return result


def stage(root, modules, engines, target, *package):
    plan = selection(modules.split(","), engines.split(",") if engines != "none" else [])
    target.mkdir(mode=0o755)
    (target / "catalog.json").write_bytes(catalog(root))
    (target / "selection.json").write_text(json.dumps(plan), encoding="utf-8")
    for engine in plan["engines"]:
        (target / (engine + ".selected")).touch()
    for name, (data, _) in verification_inputs(root, plan["engines"]).items():
        relative = (Path(name).relative_to("fixtures") if name.startswith((REFERENCE_PREFIX, 'fixtures/proofs/'))
                    else Path(name).name)
        output = target / relative
        output.parent.mkdir(exist_ok=True, parents=True)
        output.write_bytes(data)
    if "spec-assurance" in plan["engines"]:
        data = bounded_read(local_path(root, ASSURANCE_SOURCE), 16384)
        if hashlib.sha256(data).hexdigest() != ASSURANCE_PIN:
            raise Blocked
        (target / "assurance-v1.json").write_bytes(data)
    if len(package) != (2 if {"native-admitted", "vyper-admitted", "staticcheck"} & set(plan["engines"]) else 0):
        raise Blocked
    if "native-admitted" in plan["engines"]:
        raw, _ = native_input(root, *package)
        (target / native_cases.MANIFEST).write_bytes(raw)
    if "vyper-admitted" in plan["engines"]:
        raw, approval = vyper_package.approve(root, *package)
        if approval["profile"] == vyper_package.SETTLEMENT:
            recorder = bounded_read(local_path(root, SETTLEMENT_RECORDER), 16384)
            if hashlib.sha256(recorder).hexdigest() != SETTLEMENT_RECORDER_PIN:
                raise Blocked
            (target / "AdmittedSettlement.json").write_bytes(raw)
            (target / "SettlementObserve.t.sol").write_bytes(recorder)
            (target / "SettlementManifest.sha256").write_text(approval["sha256"], encoding="ascii")
        else:
            filename = "AdmittedPreview.json" if approval["schema"] == 2 else "AdmittedPreview.vy"
            (target / filename).write_bytes(raw)
    if "staticcheck" in plan["engines"]:
        entries, _ = go_source.approve(root, *package)
        for name, data in entries.items():
            path = target / "go-input" / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(data)
        files = sorted(name for name in entries if name.endswith(".go") and not name.startswith("vendor/"))
        (target / "go-sources.json").write_text(json.dumps(files), encoding="ascii")


if __name__ == "__main__":
    try:
        root, modules, engines, target, *native = sys.argv[1:]
        stage(Path(root), modules, engines, Path(target), *native)
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        sys.exit(72)
