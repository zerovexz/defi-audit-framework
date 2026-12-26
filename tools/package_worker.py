"""Compile and observe exactly the sources admitted by the package gate."""
import hashlib
import json
from pathlib import Path
import re
import resource
import time

from amm_worker import measured
from pashov_entry_points import entry_points


PACKAGE = Path("/package")
COMPILER_INPUT_LIMIT = 256 * 1024
RELATION_TOPIC = "0x7952d9bb503af0007ca8b93cd1543ff22dc11f4a3c71933168cdef8debdbf102"


def compile_package(invoke, plan):
    source_files = (*plan["sources"], *plan["tests"])
    try:
        inputs = {name: {"content": (PACKAGE / name).read_text(encoding="utf-8")} for name in source_files}
    except UnicodeError:
        return {"tool": "solc-package", "status": "blocked", "code": "invalid_source_encoding"}
    request = {"language": "Solidity", "sources": inputs, "settings": {
        "evmVersion": "cancun", "outputSelection": {"*": {"*": ["abi", "evm.bytecode.object"]}},
    }}
    encoded = json.dumps(request, ensure_ascii=False).encode("utf-8")
    if len(encoded) > COMPILER_INPUT_LIMIT:
        return {"tool": "solc-package", "status": "blocked", "code": "compiler_input_limit"}
    path = Path("/scratch/solc-input.json")
    path.write_bytes(encoded)
    row = measured(lambda name, args, timeout: invoke(name, args, timeout, input_path=path),
                   "solc-package", ("/bin/solc", "--standard-json", "--no-import-callback"), 5)
    if row["status"] != "completed":
        return row
    try:
        result = json.loads(row.pop("stdout"))
        row["diagnostics"] = [{key: value for key, value in item.items()
                               if key in {"errorCode", "severity", "type", "sourceLocation"}}
                              for item in result.get("errors", [])[:32]]
        if row["exit_code"] != 0 or any(item["severity"] == "error" for item in result.get("errors", [])):
            row.update(status="failed", code="compiler_rejected_package")
            return row
        if set(result["sources"]) != set(source_files):
            raise ValueError
        contracts = []
        for path, declarations in sorted(result["contracts"].items()):
            for name, contract in sorted(declarations.items()):
                code = contract["evm"]["bytecode"]["object"]
                abi = contract["abi"]
                contracts.append({"source": path, "contract": name, "abi_items": len(contract["abi"]),
                                  "abi_functions": sorted({item["name"] for item in abi
                                                           if item["type"] == "function"})[:12],
                                  "bytecode_sha256": hashlib.sha256(code.encode("ascii")).hexdigest()
                                  if code else None})
        if not contracts:
            raise ValueError
        row.update(contracts=contracts, approved_solidity_inputs=len(source_files))
    except (ValueError, KeyError, TypeError):
        row.update(status="failed", code="invalid_compiler_output")
    return row


def inventory(plan):
    entries = []
    declarations = []
    for name in plan["sources"]:
        entries.extend({"source": name, "line": line, "header": header}
                       for line, header in entry_points(str(PACKAGE / name)))
        for line, text in enumerate((PACKAGE / name).read_text(encoding="utf-8").splitlines(), 1):
            found = re.match(r"\s*function\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(", text)
            if found:
                declarations.append({"source": name, "line": line, "symbol": found[1]})
    return {"tool": "pashov-package", "status": "completed", "entries": entries[:128],
            "declarations": declarations[:128], "truncated": max(len(entries), len(declarations)) > 128}


def observe(invoke, plan):
    path, = plan["tests"]
    row = measured(invoke, "forge-package", ("/bin/forge", "test", "--root", str(PACKAGE),
                   "--offline", "--use", "/bin/solc", "--out", "/scratch/package-out",
                   "--cache-path", "/scratch/package-cache", "--threads", "1",
                   "--match-test", r"^test_RecordObservations(?:\(\))?$", "--json", "-vv"), 6)
    if row["status"] != "completed":
        return row
    try:
        project = json.loads(row["stdout"])
        key, = project
        expected = project[key]["test_results"]
        if (row["exit_code"] != 0 or key.split(":")[0].removeprefix("/package/") != path
                or set(expected) != {"test_RecordObservations()"}
                or expected["test_RecordObservations()"]["status"] != "Success"):
            raise ValueError
        logs = expected["test_RecordObservations()"]["logs"]
        width, minimum, maximum = {"funded_epoch": (7, 13, 13), "integer_math": (6, 6, 6),
                                  "recorded_relations": (5, 1, 64)}[plan["review"]]
        if plan["review"] == "recorded_relations":
            # Token, vault, and role logs are retained in the artifact, outside the scorer's stream.
            logs = [log for log in logs if log["topics"][:1] == [RELATION_TOPIC]]
            if len({log["address"] for log in logs}) != 1:
                raise ValueError
        if not minimum <= len(logs) <= maximum:
            raise ValueError
        samples = []
        topics = set()
        for index, log in enumerate(logs, 1):
            topic, = log["topics"]
            data = log["data"]
            if not re.fullmatch(r"0x[0-9a-f]{64}", topic) or not re.fullmatch(r"0x[0-9a-f]{%d}" % (width * 64), data):
                raise ValueError
            topics.add(topic)
            cells = [int(data[i:i + 64], 16) for i in range(2, 2 + width * 64, 64)]
            if cells[0] != index:
                raise ValueError
            samples.append(cells)
        if len(topics) != 1:
            raise ValueError
        row.update(observations=samples, source=path, test="test_RecordObservations()", event_topic=topics.pop())
        if plan["review"] == "recorded_relations":
            anchors = {}
            for number, line in enumerate((PACKAGE / path).read_text(encoding="utf-8").splitlines(), 1):
                match = re.match(r"\s*emit\s+Observation\(\s*(\d+)\s*,", line)
                if match and int(match[1]) <= len(samples):
                    anchors[match[1]] = {"source": path, "line": number}
            row["observation_locations"] = anchors
    except (ValueError, KeyError, TypeError, AttributeError):
        row.update(status="failed", code="observation_harness_incomplete")
    return row


def execute(invoke, version, static_analysis):
    plan = json.loads((PACKAGE / "assessment.json").read_bytes())
    solc = version("package-solc-version", "/bin/solc")
    forge = version("package-forge-version", "/bin/forge") if plan["tests"] else None
    versions = {"solc": solc, "forge": forge, "pashov": "eacfc09b365d2697b83355909d0300607e596ffc"}
    if not solc or "0.8.30" not in solc or (plan["tests"] and (not forge or "1.7.1" not in forge)):
        return {"status": "blocked", "code": "package_runtime_unavailable", "tools": [], "versions": versions}
    tools = [compile_package(invoke, plan)]
    if tools[0].get("code") == "invalid_source_encoding":
        tools.append({"tool": "pashov-package", "status": "skipped", "code": "invalid_source_encoding"})
    else:
        tools.append(inventory(plan))
    if not plan["tests"]:
        tools.append({"tool": "forge-package", "status": "skipped", "code": "no_observation_harness"})
    elif tools[0]["status"] != "completed":
        tools.append({"tool": "forge-package", "status": "skipped", "code": "compiler_gate_failed"})
    else:
        tools.append(observe(invoke, plan))
    good = tools[0]["status"] == "completed" and (not plan["tests"] or tools[-1]["status"] == "completed")
    if "layout" in plan:
        if tools[0]["status"] == "completed":
            import package_layout

            inputs = {name: {"content": (PACKAGE / name).read_text(encoding="utf-8")} for name in plan["sources"]}
            tools.extend(package_layout.execute(invoke, plan, inputs))
        else:
            tools.append({"tool": "solc-package-layout", "status": "skipped", "code": "compiler_gate_failed"})
            if plan["layout"]["upgrades_core"]:
                tools.append({"tool": "upgrades-core", "status": "skipped", "code": "compiler_gate_failed"})
    if "source_policy" in plan:
        import semgrep_worker

        policy = semgrep_worker.execute(invoke, PACKAGE, plan["source_policy"]["sources"])
        tools.append(policy)
        good = good and policy["status"] == "completed"
    if "scan" in plan:
        if tools[0]["status"] == "completed":
            start = time.monotonic()
            before = resource.getrusage(resource.RUSAGE_CHILDREN)
            row = static_analysis(str(PACKAGE / plan["scan"]), bounded_hints=True)
            after = resource.getrusage(resource.RUSAGE_CHILDREN)
            row.update(wall_ms=round((time.monotonic() - start) * 1000),
                       child_cpu_ms=round((after.ru_utime + after.ru_stime -
                                           before.ru_utime - before.ru_stime) * 1000),
                       cumulative_child_peak_kib=after.ru_maxrss)
            tools.append(row)
        else:
            tools.append({"tool": "slither", "status": "skipped", "code": "compiler_gate_failed"})
    return {"status": "completed" if good else "failed",
            "code": "package_checks_completed" if good else "package_checks_incomplete",
            "tools": tools, "versions": versions, "manifest_sha256": plan["manifest_sha256"],
            "review_profile": plan["review"]}
