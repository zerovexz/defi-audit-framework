"""Compare manifest-pinned layouts using local and upstream implementations."""
import json
from pathlib import Path
import re

from amm_worker import measured
from nested_layout import compare


CONTROLS = ("candidate", "negative_control")
EXPECTED = {"candidate": True, "negative_control": False}
NODE = "/bin/node"
NAMESPACE = re.compile(r"@custom:storage-location\s+erc7201:([a-zA-Z0-9._-]{1,120})")


def declared_namespaces(ast):
    results = []
    for contract in ast["nodes"]:
        if contract["nodeType"] != "ContractDefinition":
            continue
        for node in contract["nodes"]:
            docs = node.get("documentation") or {}
            text = docs.get("text", "") if isinstance(docs, dict) else docs
            match = NAMESPACE.search(text) if node["nodeType"] == "StructDefinition" else None
            if match:
                results.append({"contract": contract["name"], "struct": node["name"], "namespace": match[1]})
    return results


def compiler_layout(invoke, plan, inputs):
    selection = {}
    for key in ("baseline", *CONTROLS):
        target = plan["layout"][key]
        selection.setdefault(target["source"], {})[target["contract"]] = ["storageLayout"]
    for contracts in selection.values():
        contracts[""] = ["ast"]
    path = Path("/scratch", "storage-layout-input.json")
    path.write_text(json.dumps({"language": "Solidity", "sources": inputs,
                                "settings": {"evmVersion": "cancun", "outputSelection": selection}}),
                    encoding="utf-8")
    row = measured(lambda name, args, timeout: invoke(name, args, timeout, input_path=path),
                   "solc-package-layout", ("/bin/solc", "--standard-json", "--no-import-callback"), 3)
    if row["status"] != "completed":
        return row, None
    try:
        raw = json.loads(row["stdout"])
        if row["exit_code"] or any(item["severity"] == "error" for item in raw.get("errors", [])):
            raise ValueError
        layouts = {key: raw["contracts"][plan["layout"][key]["source"]][plan["layout"][key]["contract"]]["storageLayout"]
                   for key in ("baseline", *CONTROLS)}
        row["declared_namespaces"] = [dict(item, source=source) for source in sorted(selection)
                                      for item in declared_namespaces(raw["sources"][source]["ast"])][:32]
        checks = []
        for control in CONTROLS:
            issue = compare(layouts["baseline"], layouts[control])
            checks.append({"property": "upgrade-layout", "control": control, "compatible": issue is None,
                           "expected": EXPECTED[control], "issue": issue})
        row["checks"] = checks
        if any(check["compatible"] != check["expected"] for check in checks):
            row.update(status="failed", code="compiler_layout_expectation_mismatch")
        return row, layouts
    except (ValueError, KeyError, TypeError, RecursionError):
        row.update(status="failed", code="compiler_layout_incomplete")
        return row, None


def upstream_layout(invoke, layouts, baseline):
    if not Path(NODE).is_file() or not Path("/packages/upgrades").is_dir():
        return {"tool": "upgrades-core", "status": "unavailable", "code": "optional_runtime_missing"}
    path = Path("/scratch", "storage-layout-data.json")
    path.write_text(json.dumps(layouts, separators=(",", ":")), encoding="utf-8")
    row = measured(lambda name, args, timeout: invoke(name, args, timeout, input_path=path),
                   "upgrades-core", (NODE, "--jitless", "--no-warnings", "--max-old-space-size=96",
                                     "/upgrades_core.cjs"), 4)
    if row["status"] != "completed":
        return row
    try:
        if row["exit_code"] != 0:
            raise ValueError
        raw = json.loads(row["stdout"])
        if raw["version"] != "1.48.0" or [item["control"] for item in raw["checks"]] != list(CONTROLS):
            raise ValueError
        verdicts = {item["control"]: item["compatible"] for item in baseline}
        checks = []
        for item in raw["checks"]:
            control, actual, kinds = item["control"], item["compatible"], item["operation_kinds"]
            if (type(actual) is not bool or not isinstance(kinds, list) or len(kinds) > 24
                    or not all(isinstance(kind, str) and re.fullmatch(r"[a-zA-Z0-9_-]{1,60}", kind) for kind in kinds)):
                raise ValueError
            checks.append({"property": "upgrade-layout", "control": control, "compatible": actual,
                           "expected": EXPECTED[control], "issues": kinds,
                           "disagreement": actual != verdicts[control]})
        row.update(version=raw["version"], checks=checks)
        if any(check["disagreement"] for check in checks):
            row.update(status="failed", code="layout_validators_disagree")
        elif any(check["compatible"] != check["expected"] for check in checks):
            row.update(status="failed", code="upstream_layout_expectation_mismatch")
    except (ValueError, KeyError, TypeError, RecursionError):
        row.update(status="failed", code="upstream_layout_incomplete")
    return row


def execute(invoke, plan, inputs):
    compiler, layouts = compiler_layout(invoke, plan, inputs)
    tools = [compiler]
    if plan["layout"]["upgrades_core"]:
        tools.append(upstream_layout(invoke, layouts, compiler["checks"]) if layouts is not None else
                     {"tool": "upgrades-core", "status": "skipped", "code": "compiler_layout_incomplete"})
    return tools
