"""Grade the fixed constant-product settlement run against its external frozen labels."""
from hashlib import sha256
import json
import re
from types import ModuleType

from foundation import Blocked, bounded_read, local_path


PROJECT = "constant-product-multiuser"
SOURCE = "assessments/" + PROJECT
REQUIREMENT = "constant-product-multiuser"
LABEL_PATH = "tests/labels/director_constant_product.py"
LABEL_SHA256 = "2c82ec6c1923e80b4d53b4a3aec8c8e77eec199809ca64fdf253963873a4ac23"
CONTAINMENT = {"egress_denied", "host_paths_hidden", "immutable_input", "limits",
               "no_inherited_environment", "scratch_writable", "unprivileged_pid_namespace"}
LIMITATIONS = ("Fixed local 10 percent fee policy, vanilla ERC20 assets, two LPs and one trader. "
               "Six ordered transitions with segregated custody and whole-unit payouts.")


def grade(root, report, evidence_sha256, manifest_sha256):
    if (re.fullmatch(r"[a-f0-9]{64}", evidence_sha256) is None
            or re.fullmatch(r"[a-f0-9]{64}", manifest_sha256) is None
            or report["evidence_hash"] != evidence_sha256
            or report["artifact_verified"] is not True or report["status"] != "completed"):
        raise Blocked("pool_artifact_unverified")
    scope = report["scope"]
    required = {"project": PROJECT, "source": SOURCE, "type": "admitted_package",
                "environment": "isolated-local-wsl", "network": False,
                "manifest_sha256": manifest_sha256, "compiler": "0.8.30"}
    if any(scope.get(name) != value for name, value in required.items()) or scope.get("network") is not False:
        raise Blocked("pool_scope_mismatch")
    artifact = report["artifact"]
    if (artifact["id"] != report["id"]
            or sha256(json.dumps(artifact, sort_keys=True).encode()).hexdigest() != evidence_sha256):
        raise Blocked("pool_artifact_digest_mismatch")
    observation = artifact["observation"]
    containment = observation["containment"]
    if (observation["manifest_sha256"] != manifest_sha256 or type(containment) is not dict
            or containment.keys() != CONTAINMENT or not all(value is True for value in containment.values())):
        raise Blocked("pool_containment_unverified")
    forge = [item for item in observation["tools"] if item.get("tool") == "forge-package"
             and item.get("source") == "checks/Observe.t.sol" and item.get("status") == "completed"]
    if len(forge) != 1:
        raise Blocked("pool_recorder_unverified")
    source = bounded_read(local_path(root, LABEL_PATH), 16384)
    if sha256(source).hexdigest() != LABEL_SHA256:
        raise Blocked("pool_label_pin_mismatch")
    reference = ModuleType("constant_product_reference")
    exec(compile(source, LABEL_PATH, "exec"), reference.__dict__)
    reference.self_check()
    rows = forge[0]["observations"]
    properties = report.get("property_results", [])
    if (len(properties) != len(rows)
            or any(item.get("status") != "match" or item.get("row") != row
                   for row, item in enumerate(properties, 1))):
        raise Blocked("pool_relations_not_verified")
    discrepancies = reference.grade_rows(rows)
    checks = [f"{stage}-{field}" for stage in reference.STAGES for field in reference.FIELDS]
    checks.extend(f"claim_b-{field}" for field in reference.FINAL_ENTITLEMENTS)
    failed = {item["row"] for item in discrepancies}
    return {"job": report["id"], "sha256": evidence_sha256, "manifest_sha256": manifest_sha256,
            "requirement": REQUIREMENT, "status": "mismatch" if failed else "verified",
            "total": len(rows), "matched": len(rows) - len(failed), "mismatches": discrepancies,
            "checks": [name for row, name in enumerate(checks, 1) if row not in failed],
            "limitations": LIMITATIONS}


PUBLISHED_JOB = "84336fc6bd56426fb9489bf16ba3b763"
PUBLISHED_EVIDENCE_SHA256 = "8f2ed52d8b7bda2f1189ca6a19bd2903ee2e409128f3ab28b6e5a7259befe11a"
PUBLISHED_MANIFEST_SHA256 = "bed4d54e41cb8b72cdd8bc9bdde8916ee10f6235b8c31adb2eb815cf3a23d335"


def published(root, read_job):
    report = read_job(PUBLISHED_JOB)
    if report["id"] != PUBLISHED_JOB:
        raise Blocked("pool_job_pin_mismatch")
    result = grade(root, report, PUBLISHED_EVIDENCE_SHA256, PUBLISHED_MANIFEST_SHA256)
    if result["status"] != "verified":
        raise Blocked("pool_frozen_labels_disagree")
    return result