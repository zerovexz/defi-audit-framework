"""Apply a reviewed local Solidity clock policy to a manifest-bound source list."""
from hashlib import sha256
import json
from pathlib import Path

from amm_worker import measured


LOADER = "/lib64/ld-linux-x86-64.so.2"
CORE = Path("/bin/semgrep-core")
LIBRARIES = (Path("/semgrep/libtree-sitter.so.0.26"), Path("/semgrep/libev.so.4"))
RULE = "explicit-clock-v1"
PROPERTY = "H18-EXPLICIT-CLOCK-SOURCE"
VERSION = "1.189.0"


def scanned(raw, paths):
    data = json.loads(raw)
    if (data["version"] != VERSION or data["errors"] or data["engine_requested"] != "OSS"
            or sorted(data["paths"]["scanned"]) != sorted(paths)):
        raise ValueError("unexpected Semgrep coverage")
    matches = {path: [] for path in paths}
    for item in data["results"]:
        path = item["path"]
        if item["check_id"] != RULE or path not in matches:
            raise ValueError("unexpected Semgrep finding")
        start, end = item["start"], item["end"]
        if not (type(start["line"]) is int and type(start["col"]) is int and
                0 < start["line"] <= end["line"] and start["col"] > 0):
            raise ValueError("unexpected Semgrep location")
        matches[path].append({"line": start["line"], "column": start["col"], "rule": RULE})
    return matches


def execute(invoke, package, sources):
    if not all(path.is_file() for path in (CORE, *LIBRARIES)):
        return {"tool": "semgrep", "status": "unavailable", "code": "optional_runtime_missing"}
    rules = Path("/scratch/semgrep-rules.json")
    rule_data = json.dumps({"rules": [{"id": RULE, "pattern": "block.timestamp", "languages": ["solidity"],
                                      "severity": "WARNING", "message": "Use the declared clock input."}]}).encode()
    rules.write_bytes(rule_data)
    paths = {str(package / source): source for source in sources}
    targets = Path("/scratch/semgrep-targets.json")
    targets.write_text(json.dumps(["Targets", [["CodeTarget", {"path": {"fpath": path, "ppath": "/" + source},
                         "analyzer": "solidity", "products": ["sast"]}] for path, source in paths.items()]]),
                       encoding="utf-8")
    row = measured(invoke, "semgrep", (LOADER, "--library-path", "/semgrep", str(CORE),
                   "-rules", str(rules), "-targets", str(targets), "-j", "1",
                   "-json_nodots", "-strict", "-timeout", "2", "-max_memory", "256"), 6)
    if row["status"] == "timed_out":
        return row
    if row["status"] != "completed" or row["exit_code"] != 0:
        return dict(row, status="failed", code="source_policy_execution_failed")
    try:
        matches = scanned(row["stdout"], paths)
    except (ValueError, KeyError, TypeError):
        return dict(row, status="failed", code="source_policy_incomplete")
    checks = [{"property": PROPERTY, "source": source, "hits": matches[path], "matched": not matches[path]}
              for path, source in paths.items()]
    return dict(row, status="completed", code="source_policy_observed", version=VERSION,
                specification_sha256=sha256(rule_data).hexdigest(), checks=checks)
