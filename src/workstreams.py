"""Report program progress from reviewed requirements and execution evidence."""
import engine_results
import spec_library


STREAMS = {
    "contract-implementation": ("ABCDN", ("wake", "semgrep", "hevm")),
    "financial-accounting": ("EL", ("dafny", "scipy")),
    "lending-credit": ("F", ("curvesim", "certora")),
    "amm-mathematics": ("G", ("curvesim", "evmone")),
    "economic-robustness": ("IK", ("salib", "mesa")),
    "oracle-security": ("H", ("wake",)),
    "stablecoins-synthetics": ("J", ("curvesim", "apalache")),
    "derivatives-perpetuals": ("K", ("scipy", "why3")),
    "governance": ("M", ("quint", "spin")),
    "cross-protocol": ("N", ("hevm", "kontrol")),
    "bridge-cross-chain": ("O", ("apalache", "quint")),
    "native-financial": ("P", ("staticcheck", "clippy", "proptest", "kani")),
    "cryptographic-verification": ("Q", ("circomspect",)),
    "availability-recovery": ("R", ("spin", "apalache")),
    "additional-languages": ("", ("titanoboa", "mollusk", "move-prover", "starknet-foundry", "revm")),
}
EXTRA_LANGUAGES = {"Vyper", "Solana", "Move", "Cairo", "EVM bytecode"}
ALIASES = {"parity": "native-parity", "circuit": "circom", "state-space": "finite-state"}
STAGES = {
    "implementation": "local_implementation_checked",
    "model": "abstract_model_checked",
    "compiler": "compiler_control_checked",
    "constraint": "circuit_constraint_checked",
    "proof": "proof_control_checked",
    "documented": "documented",
}


def report(root, coverage):
    catalog = spec_library.latest(root)
    registry = engine_results.describe(root)
    output = {}
    for key, (modules, candidates) in STREAMS.items():
        applicable = [row for row in catalog["requirements"] if row["module"] in modules
                      or (not modules and EXTRA_LANGUAGES.intersection(row["languages"]))]
        cards = []
        for row in applicable:
            evidence = coverage["requirements"][row["id"]]
            methods = []
            for name in row["engines"]:
                engine = ALIASES.get(name, name)
                capability = registry.get(engine, {})
                methods.append({"engine": engine, "status": capability.get("status", "adapter_not_implemented"),
                                "adapter": capability.get("adapter"), "role": capability.get("role"),
                                "missing_dependencies": capability.get("missing_dependencies", [])})
            cards.append({
                "id": row["id"], "title": row["title"], "module": row["module"], "categories": row["categories"],
                "languages": row["languages"], "documentation": True, "stage": STAGES[evidence["support"]],
                "executable_evidence": evidence["support"] != "documented", "basis": evidence["basis"],
                "coverage_status": evidence.get("status", "unverified"),
                "evidence": evidence.get("evidence"), "methods": methods, "interfaces": row["interfaces"],
                "assumptions": row["assumptions"], "expected": row["expected"], "limitations": row["limitations"],
                "provenance": row["provenance"], "independently_labeled_benchmark": "not_established_by_this_report",
            })
        output[key] = {"modules": list(modules), "requirements": cards, "candidate_engines": list(candidates),
                       "completion_criteria": "DEVELOPMENT_MASTER_BACKLOG.md"}
    return {"schema": 1, "catalog_version": catalog["version"], "catalog_sha256": catalog["sha256"],
            "network": False, "streams": output}
