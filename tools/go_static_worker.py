"""Normalize structured Staticcheck verdicts for an approved Go module."""
from hashlib import sha256
import json
from pathlib import Path

from amm_worker import measured


INPUT = Path("/models/go-input")
ENTRY = Path("/go_static_entry.py")
PROPERTY = "P19-GO-ASSIGNMENT-USED"
RULE = "SA4006"


def findings(raw, paths, exit_code):
    if type(exit_code) is not int or exit_code not in (0, 1):
        raise ValueError("unexpected Staticcheck exit")
    hits = {path: [] for path in paths}
    rows = raw.splitlines()
    if len(rows) > 64 or bool(rows) != (exit_code == 1):
        raise ValueError("incomplete Staticcheck result")
    for line in rows:
        item = json.loads(line)
        location = item["location"]
        path = location["file"].removeprefix(str(INPUT) + "/").removeprefix("./")
        if (item["code"] != RULE or path not in hits or type(location["line"]) is not int
                or type(location["column"]) is not int or location["line"] <= 0 or location["column"] <= 0):
            raise ValueError("unexpected Staticcheck finding")
        hits[path].append({"rule": RULE, "line": location["line"], "column": location["column"]})
    return hits


def execute(invoke):
    if not all(path.is_file() for path in (ENTRY, Path("/go/bin/go"), Path("/bin/staticcheck"))):
        return {"tool": "staticcheck", "status": "unavailable", "code": "optional_runtime_missing"}
    inventory = Path("/models/go-sources.json").read_bytes()
    paths = json.loads(inventory)
    entry = ("/bin/python3.12", "-I", "-S", "-B", str(ENTRY))
    closure = None
    if (INPUT / "vendor/modules.txt").is_file():
        resolved = measured(invoke, "go-dependency-resolution", (*entry, "dependencies"), 8)
        if resolved["status"] != "completed" or resolved["exit_code"] or resolved["stderr"]:
            return dict(resolved, tool="staticcheck", code="go_vendor_resolution_failed",
                        status="timed_out" if resolved["status"] == "timed_out" else "failed")
        module = (INPUT / "go.mod").read_text(encoding="utf-8").splitlines()[0].split()[1]
        dependency = "golang.org/x/exp/constraints"
        expected = {module: str(INPUT)} if any("/" not in name for name in paths) else {}
        for name in paths:
            directory = Path(name).parent.as_posix()
            if directory != ".":
                expected[f"{module}/{directory}"] = str(INPUT / directory)
        lines = [line.split("\t") for line in resolved["stdout"].splitlines() if line.strip()]
        actual = {parts[0]: parts[1] for parts in lines if len(parts) == 2}
        if (len(actual) != len(lines) or dependency in expected
                or actual != expected | {dependency: str(INPUT / "vendor" / dependency)}):
            return dict(resolved, tool="staticcheck", status="failed", code="unexpected_go_dependency_closure")
        closure = sorted(actual)
    row = measured(invoke, "staticcheck", entry, 8)
    if closure is not None:
        row["resolved_nonstandard_packages"] = closure
    if row["status"] == "timed_out":
        return row
    if row["status"] != "completed" or row["stderr"]:
        return dict(row, status="failed", code="go_source_policy_execution_failed")
    try:
        by_source = findings(row["stdout"], paths, row["exit_code"])
    except (ValueError, KeyError, TypeError, AttributeError):
        return dict(row, status="failed", code="go_source_policy_incomplete")
    checks = [{"property": PROPERTY, "source": name, "hits": hits, "matched": not hits}
              for name, hits in by_source.items()]
    return dict(row, code="go_source_policy_observed", version="Staticcheck 2026.2.2 / Go 1.27.5",
                specification_sha256=sha256(inventory).hexdigest(), checks=checks)
