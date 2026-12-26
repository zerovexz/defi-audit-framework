"""Compare pinned compiler storage layouts, descending into supported Solidity types."""
import json
from pathlib import Path

from amm_worker import measured


def compare(prior, next_layout):
    seen = set()

    def fields(old_fields, new_fields, path, *, append):
        if len(new_fields) < len(old_fields) or (not append and len(new_fields) != len(old_fields)):
            return path + ":field_count"
        for old, new in zip(old_fields, new_fields):
            name = path + "." + old["label"]
            if any(old[key] != new[key] for key in ("label", "slot", "offset")):
                return name + ":field_location"
            difference = compare_type(old["type"], new["type"], name)
            if difference:
                return difference
        return None

    def compare_type(old_id, new_id, path):
        pair = (old_id, new_id)
        if pair in seen:
            return None
        seen.add(pair)
        old, new = prior["types"][old_id], next_layout["types"][new_id]
        if any(old[key] != new[key] for key in ("encoding", "numberOfBytes")):
            return path + ":type_width_or_encoding"
        keys = {"key", "value", "base", "members"}
        old_children, new_children = keys.intersection(old), keys.intersection(new)
        if old_children != new_children:
            return path + ":type_structure"
        if not old_children:
            return None if old["label"] == new["label"] else path + ":type_identity"
        for key in sorted(old_children - {"members"}):
            difference = compare_type(old[key], new[key], path + "." + key)
            if difference:
                return difference
        if "members" in old_children:
            return fields(old["members"], new["members"], path, append=False)
        return None

    return fields(prior["storage"], next_layout["storage"], "storage", append=True)


def execute(invoke, version):
    binary = "/bin/solc"
    identity = version("nested-layout-version", binary)
    if not identity or "0.8.30" not in identity:
        return {"tool": "solc-nested-layout", "status": "unavailable", "code": "compiler_unavailable"}
    source = "Nested.sol"
    data = {"language": "Solidity", "sources": {source: {"content": Path("/models", source).read_text()}},
            "settings": {"outputSelection": {"*": {"*": ["storageLayout"]}}}}
    path = Path("/scratch", "nested-layout.json")
    path.write_text(json.dumps(data), encoding="utf-8")
    row = measured(lambda name, args, timeout: invoke(name, args, timeout, input_path=path),
                   "solc-nested-layout", (binary, "--standard-json", "--no-import-callback"), 3)
    row["version"] = identity
    if row["status"] != "completed":
        return row
    try:
        raw = json.loads(row["stdout"])
        if row["exit_code"] or any(item["severity"] == "error" for item in raw.get("errors", [])):
            raise ValueError
        layouts = raw["contracts"][source]
        prior = layouts["NestedV1"]["storageLayout"]
        differences = [compare(prior, layouts[name]["storageLayout"]) for name in
                       ("NestedAppend", "NestedChanged")]
        row["checks"] = [{"property": "C13-NESTED-LAYOUT", "control": control,
                          "compatible": issue is None, "issue": issue}
                         for control, issue in zip(("append_only", "nested_width_change"), differences)]
        if differences != [None, "storage.positions.value.principal:type_width_or_encoding"]:
            raise ValueError
    except (ValueError, KeyError, TypeError, RecursionError):
        row.update(status="failed", code="unexpected_nested_layout_result")
    return row
