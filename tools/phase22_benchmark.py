"""Check Phase 22 saved local controls against separately committed labels."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sys
import sqlite3

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import assessment
from foundation import Blocked, ROOT, bounded_read, local_path
from phase2 import Queue


JOBS = {
    "payable": ("460ea8eeaf4b4466b8d6a16a4da55ebb", "e82755cda47841fcdd4f807b52abfce92665bf8824f00a47d146138809ca05aa"),
    "namespace": ("68c3262074bf4c0f861ddec1c500fc65", "a9e3940e77cae32341d8a31001216220dd68d88e53f9f0d1182509ac85283aa7"),
    "go-vendor": ("099740f025c0412692d6025e78084024", "a0108e2ce0e84d68b827326f57dfe2de62d5ec503831a581b3fe9b6ab004a294"),
}


LABELS = {
    "payable": "5139dfb04a62be0b48569a85618f190de28d611b95e13da0ed45b8455b0498c7",
    "namespace": "46da81b36c49d83760a4189e2c0a2bd35d3c0f9c385ce48c5ab3c24dd0e1bc80",
    "go-vendor": "f459af13a64cc5e9a3a3a7f177821379732156a0bd834720b745759cc892c9b7",
}


def labels(root, name):
    raw = bounded_read(local_path(root, f"tests/labels/p22-{name}-controls.json"), 8192)
    if hashlib.sha256(raw).hexdigest() != LABELS[name]:
        raise Blocked
    return json.loads(raw)


def verified(root, queue, job, pin=None):
    report = assessment.report(queue, job)
    digest = report["evidence_hash"]
    export = json.loads(bounded_read(local_path(root, f"runs/exports/{job}.json"), 4 * 1024 * 1024))
    payload = json.dumps(export["artifact"], sort_keys=True).encode()
    if (report["status"] != "completed" or report.get("artifact_verified") is not True
            or (pin is not None and digest != pin) or digest != hashlib.sha256(payload).hexdigest()
            or export["id"] != job or export["status"] != report["status"] or export["evidence_hash"] != digest
            or export["scope"] != report["scope"]):
        raise Blocked
    return report


def match_facts(report, control):
    expected = {"B22-" + key: int(value) for key, value in control["facts"].items()}
    rows = report["property_results"]
    measured = {row["property"]: row for row in rows if row["evidence_kind"] == "implementation_observation"}
    mismatched = sorted(key for key in expected.keys() & measured.keys()
                        if type(measured[key]["observed"]) is not int
                        or measured[key]["observed"] != expected[key] or measured[key]["status"] != "match")
    missing = sorted(expected.keys() - measured.keys())
    extra = sorted(measured.keys() - expected.keys())
    duplicates = len(rows) - len(measured)
    return {"expected": len(expected), "matched": len(expected) - len(missing) - len(mismatched),
            "mismatches": mismatched, "missing": missing, "unexpected": extra, "duplicate_or_non_measurement": duplicates}


def layout_controls(report, control):
    results = {}
    for tool in ("solc-package-layout", "upgrades-core"):
        (row,) = (item for item in report["engine_results"] if item["tool"] == tool and item["status"] == "completed")
        checks = row["measurements"]["checks"]
        found = {item["control"]: item["compatible"] for item in checks if type(item["compatible"]) is bool}
        if len(found) != len(checks) or found.keys() != control["layout"].keys():
            raise Blocked
        results[tool] = {case: found[case] is expected for case, expected in control["layout"].items()}
    return results


def go_controls(report, control):
    (row,) = (item for item in report["engine_results"] if item["tool"] == "staticcheck" and item["status"] == "completed")
    measurements = row["measurements"]
    sources = measurements["checks"]
    if {source["source"] for source in sources} != control["findings"].keys() or len(sources) != len(control["findings"]):
        raise Blocked
    hits = {(source["source"], hit["rule"], hit["line"]) for source in sources for hit in source["hits"]}
    expected = {(source, hit["rule"], hit["line"]) for source, rows in control["findings"].items() for hit in rows}
    return {"correct_locations": len(hits & expected), "false_positives": len(hits - expected),
            "missed_locations": len(expected - hits), "clean_sources": sum(not rows for rows in control["findings"].values()),
            "nonstandard_packages": measurements["resolved_nonstandard_packages"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in JOBS:
        parser.add_argument("--" + name, dest=name)
    args = vars(parser.parse_args())
    try:
        cases = {}
        queue = Queue(local_path(ROOT, "runs/queue.sqlite3"))
        with closing(queue.db):
            for name, binding in JOBS.items():
                job, pin = (args[name], None) if args[name] else binding
                row = verified(ROOT, queue, job, pin)
                label = labels(ROOT, name)
                scope = row["scope"]
                manifest = scope["go_package"]["sha256"] if name == "go-vendor" else scope["manifest_sha256"]
                if label["fixture_manifest_sha256"] != manifest:
                    raise Blocked
                cases[name] = go_controls(row, label) if name == "go-vendor" else match_facts(row, label)
                if name == "namespace":
                    cases[name]["compiler_checks"] = layout_controls(row, label)
        matches = [cases[name] for name in ("payable", "namespace")]
        layout = cases["namespace"]["compiler_checks"]
        go = cases["go-vendor"]
        passed = (all(c["expected"] == c["matched"] and not c["unexpected"] and not c["duplicate_or_non_measurement"]
                      for c in matches) and all(all(c.values()) for c in layout.values())
                  and not go["false_positives"] and not go["missed_locations"])
        print(json.dumps({"status": "verified" if passed else "mismatch", "cases": cases}, sort_keys=True))
        return 0 if passed else 1
    except (Blocked, KeyError, ValueError, OSError, TypeError, sqlite3.Error):
        print('{"status":"blocked","code":"labels_or_evidence_unavailable"}')
        return 2


if __name__ == "__main__":
    sys.exit(main())
