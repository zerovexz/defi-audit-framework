"""Measure incremental detection and scope abstention from the frozen settlement portfolio."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import reserve_settlement_benchmark as benchmark
from foundation import Blocked
import coverage_profile


def classify(checks, select):
    sampled = [checks.get(name) for name in select]
    if "violated" in sampled:
        return "defect"
    if all(status == "satisfied" for status in sampled) and sampled:
        return "clean"
    return "incomplete"


def evaluate(pin):
    portfolio = benchmark.approved(pin)
    root = benchmark.ROOT
    labels = json.loads((root / portfolio["labels"]["path"]).read_bytes())
    expected = labels["source_cases"]
    results = {}
    bases = portfolio["scoring"]["weak_subsuite"]
    for case in portfolio["assessment"]:
        path = f"{benchmark.BASE}/{case}.json"
        summary = json.loads((root / path).read_bytes())
        artifact = summary["assessment"]
        raw = coverage_profile.read_bound(root, artifact["path"], artifact["sha256"],
                                          coverage_profile.RESULT, 4 << 20)
        complete, = raw["full_state_grades"]
        checks = coverage_profile.measurement_statuses(raw["workflow"]["analysis"]["checks"])
        full = {"source_discrepancy":"defect", "matched":"clean"}.get(complete["status"],"incomplete")
        first = complete["differences"][0] if complete["differences"] else {}
        expected_first = labels["first_discrepancies"].get(case, {})
        if any(first.get(key) != value for key, value in expected_first.items()):
            raise Blocked("reserve_settlement_defect_witness_disagreement")
        results[case] = {"verdict":full, "expected":expected[case],
                         "weak_aggregate":classify(checks,bases),
                         "typed":classify(checks,portfolio["scenario_checks"]),
                         "actions":complete["actions"],"snapshots":complete["snapshots"],
                         "field_comparisons":complete["state_field_comparisons"],
                         "typed_violations":sorted(name for name,status in checks.items() if status=="violated"),
                         "runtime":artifact,"exports":raw["exports"]}
    clean = results["custody-direct"]
    receipt = json.loads((root / clean["runtime"]["path"]).read_bytes())
    rows = coverage_profile.measurement_statuses(receipt["workflow"]["analysis"]["checks"])
    missing = portfolio["scoring"]["missing-liability-feed"]
    roles = portfolio["scoring"]["roles"][missing["role"]][1] + [missing["missing"]]
    results["missing-liability-feed"] = {"verdict":classify(rows,roles),
                                         "expected":expected["missing-liability-feed"],
                                         "basis":"Required external observation absent from the pinned runtime interface.",
                                         "runtime":clean["runtime"]}
    scope = portfolio["scoring"]["market-price-truth"]["outside_scope"]
    if not any("Market accuracy" in item for item in receipt["unassessed"]):
        raise Blocked("reserve_settlement_unsupported_scope_not_declared")
    results["market-price-truth"] = {"verdict":"unsupported","expected":expected["market-price-truth"],
                                     "basis":scope,"runtime":clean["runtime"]}
    expected_defects = [row for row in results.values() if row["expected"]=="defect"]
    clean_controls = [row for row in results.values() if row["expected"]=="clean"]
    pending = [row for row in results.values() if row["expected"] in {"incomplete", "unsupported"}]
    defects = {key:sum(row[key]=="defect" for row in expected_defects)
               for key in ("weak_aggregate","typed","verdict")}
    repairs = {defect:results[defect]["verdict"]=="defect" and results[repair]["verdict"]=="clean"
               for defect,repair in portfolio["scoring"]["repair_pairs"].items()}
    report = {"schema":1,"portfolio":benchmark.binding(benchmark.PORTFOLIO),"cases":results,
              "score":{"correct":sum(row["expected"]==row["verdict"] for row in results.values()),"total":len(results),
                       "defect_labels":len(expected_defects),"detections":defects,"repair_pairs_matched":repairs,
                       "clean_controls":len(clean_controls),"false_positives":sum(row["verdict"]=="defect" for row in clean_controls),
                       "abstentions":sum(row["verdict"]==row["expected"] for row in pending),"abstention_cases":len(pending)},
              "limit":"Purpose-built controls and authored repairs in a local test fixture. Current author knows the defects."}
    return report


if __name__=="__main__":
    report=evaluate(sys.argv[1])
    benchmark.store(f"{benchmark.BASE}/benchmark-grade.json",report)
    print(json.dumps(report["score"],sort_keys=True))
