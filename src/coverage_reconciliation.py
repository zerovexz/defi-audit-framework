"""Check explicit crosswalks from current requirements to historical measurements."""
import re

from foundation import Blocked


RULES = {
    "recorded_relations": "implementation",
    "matched_controls": "implementation",
    "exact_controls": "model",
    "smt_controls": "model",
    "stress_grid": "model",
    "temporal_controls": "model",
}


def validate(row):
    fields = {"requirement", "project", "job", "sha256", "tool", "properties", "checks",
              "support", "evidence_rule", "scope", "gap"}
    if (type(row) is not dict or set(row) != fields
            or not re.fullmatch(r"[a-z][a-z0-9-]{0,39}", row["project"])
            or row["evidence_rule"] not in RULES or row["support"] != RULES[row["evidence_rule"]]
            or type(row["properties"]) is not list or not 1 <= len(row["properties"]) <= 32
            or not all(isinstance(prop, str) and re.fullmatch(r"[A-Z0-9][A-Z0-9-]{1,39}", prop)
                       for prop in row["properties"])
            or len(row["properties"]) != len(set(row["properties"]))
            or type(row["scope"]) is not str or not 1 <= len(row["scope"]) <= 300
            or (row["gap"] is not None and (type(row["gap"]) is not str or not 1 <= len(row["gap"]) <= 300))):
        raise Blocked
    if row["evidence_rule"] == "recorded_relations":
        if row["tool"] != "forge-package" or row["checks"] != len(row["properties"]):
            raise Blocked
    elif len(row["properties"]) != 1 or row["gap"] is not None:
        raise Blocked


def recorded_relations(report, row):
    scope = report["scope"]
    if scope.get("type") != "admitted_package":
        return False
    rules = {item["property"]: item for item in scope.get("specification", {}).get("checks", [])}
    props = set(row["properties"])
    measured = [item for item in report.get("evidence_review", {}).get("observations", [])
                if item["property"] in props]
    return (len(measured) == len(props) and {item["property"] for item in measured} == props
            and all(item["verdict"] == "match" and item["property"] in rules
                    and rules[item["property"]]["origin"] == item["origin"] != "calibration_control"
                    for item in measured))


def check(report, row):
    if report.get("scope", {}).get("project") != row["project"]:
        return False
    tools = [item for item in report.get("engine_results", [])
             if item["tool"] == row["tool"] and item["status"] == "completed"]
    if len(tools) != 1:
        return False
    rule = row["evidence_rule"]
    if rule == "recorded_relations":
        return recorded_relations(report, row)
    found = [item for item in tools[0]["measurements"].get("checks", [])
             if item["property"] == row["properties"][0]]
    if row["checks"] != len(found):
        return False
    if rule == "matched_controls":
        return all(item.get("matched") is True for item in found)
    if rule == "exact_controls":
        return (len(found) == 1 and found[0]["expected"] is True
                and found[0]["corrected"] is True and found[0]["incorrect"] is False)
    if rule == "smt_controls":
        return ({(item["control"], item["expected"]) for item in found}
                == {("corrected", "unsat"), ("incorrect", "sat")} and len(found) == 2
                and all(item["queries"] and all(query["execution"] == "completed"
                                                and query["verdict"] == item["expected"] for query in item["queries"])
                        for item in found))
    if rule == "stress_grid":
        return (len(found) == 1 and found[0]["scenarios"] == len(found[0]["outcomes"]) == 27
                and found[0]["agreement"] is True
                and all(item["independent_sign_match"] is True for item in found[0]["outcomes"]))
    if rule == "temporal_controls":
        return (len(found) == 2 and {(item["control"], item["verdict"]) for item in found}
                == {("verified", "verified"), ("incorrect", "incorrect_invariant_rejected")}
                and all(item["status"] == "completed" for item in found))
    return False
