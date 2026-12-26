"""Reconcile the supplied catalog IDs with evidenced application adapters."""
import re

from engine_results import describe
from foundation import Blocked, bounded_read, local_path


BINDINGS = {
    "35": "mutmut", "112": "litesvm",
    "07": "slither", "11": "semgrep", "12": "slither", "13": "solc", "18": "forge", "22": "echidna", "23": "medusa",
    "26": "scribble", "29": "hypothesis", "32": "upgrades-core", "33": "gambit", "36": "halmos", "37": "hevm", "42": "smtchecker", "51": "z3", "52": "cvc5", "53": "sympy",
    "54": "fraction", "55": "mpmath", "57": "scipy", "63": "curvesim", "64": "simpy", "65": "salib", "66": "tlc", "68": "alloy", "83": "pashov",
    "48": "why3", "60": "ortools", "70": "quint", "75": "evmone", "106": "vyper", "108": "clippy", "116": "circom", "R3": "pashov", "R4": "counterflow",
}
COMPONENTS = {
    "24": "Chimera assertion helpers in the sequence fixture",
    "56": "NumPy 2.2.6 dependency used by the locked SciPy reserve feasibility bundle",
    "80": "web3.py dependency in the pinned Slither bundle", "95": "OpenZeppelin Solidity fixtures",
    "96": "Solmate benchmark package", "R27": "a16z conversion property used by the ERC-4626 fixture",
    "R29": "Chimera assertion helpers in the sequence fixture",
}
REFERENCES = {89, 90, 91, 92, 93, 94, 98, 99, 100, 101, 102, 103, 104, 105}
WRAPPERS = {12, 14, 15, 19, 20, 25, 27, 31, 32, 40, 67, 78, 82}
LIBRARIES = {21, 28, 54, 55, 56, 57, 59, 60, 63, 64, 65, 73, 74, 75, 80, 81, 110, 112, 113}


def kind(key):
    if key.startswith("R"):
        index = int(key[1:])
        if index in {3, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 30, 32, 38, 40, *range(41, 53)}:
            return "research_or_methodology"
        if index in {10, 11, 12, 13}:
            return "wrapper_or_harness"
        if 26 <= index <= 29:
            return "property_library"
        if index in {31, 37, 39}:
            return "reference_implementation"
        return "solver_component" if index == 4 else "ai_framework_or_research"
    index = int(key)
    if index <= 6 or 83 <= index <= 88 or index == 39:
        return "ai_framework_or_service"
    if index in REFERENCES:
        return "research_reference"
    if index in WRAPPERS:
        return "wrapper_or_harness"
    if index in LIBRARIES or index == 24:
        return "library_or_runtime_dependency"
    if index in {95, 96, 97}:
        return "reference_implementation"
    return "tool_candidate"


def read(root):
    engines = describe(root)
    catalog = bounded_read(local_path(root, "docs/INTEGRATION_STATUS.md"), 65536).decode("utf-8")
    items = []
    seen = set()
    for line in catalog.splitlines():
        parts = line.split("|")
        if len(parts) < 5 or not re.fullmatch(r"(?:R[1-9][0-9]?|[0-9]{2,3})", parts[1]):
            continue
        key = parts[1]
        if key in seen:
            raise Blocked
        seen.add(key)
        name, prior = parts[2], parts[-2]
        record = {"id": key, "entry": name, "role": kind(key), "catalog_disposition": prior,
                  "application_binding": "none_evidenced"}
        if key in BINDINGS:
            engine = BINDINGS[key]
            record.update(application_binding="reuses_adapter" if key in {"12", "R3"} else "adapter",
                          engine=engine, **engines[engine])
        elif key in COMPONENTS:
            record.update(application_binding="component_only", evidence=COMPONENTS[key])
        items.append(record)
    expected = {f"{index:02}" for index in range(1, 118)} | {f"R{index}" for index in range(1, 53)}
    if seen != expected:
        raise Blocked
    available = [key for key, row in engines.items() if row["status"] == "available"]
    return {"toolkit_entries": 117, "repository_entries": 52, "entries": items,
            "runtime_registry": engines, "catalog_is_not_an_engine_count": True,
            "registry_summary": {
                "implemented_adapters": len(engines), "available_runtimes": len(available),
                "available_evaluation_methods": [key for key in available if engines[key]["role"] == "evaluation_method"],
                "framework_and_library_components": [row["entry"] for row in items
                                                     if row["application_binding"] == "component_only"],
                "availability_basis": "required_files_present; run evidence determines execution status",
            }}
