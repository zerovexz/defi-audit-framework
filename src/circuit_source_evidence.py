"""Bind the archived source/R1CS check without elevating it to proof evidence."""
from hashlib import sha256
import json

from foundation import Blocked


REQUIREMENT = "circuit-source-closure"
JOB = "fc55581d0a0241558645107f2e589fd7"
DIGEST = "29d3f31d1a71d16a6ad799291a80a850a1efb532a8b02ac687a3e9d4d91bf4bc"
SOURCE = "fixtures/constraints/Conservation.circom"
SOURCE_DIGEST = "81ad748fc74823c173e15e3d957140d3071eca91ec2f312f0958306f3f794ab2"
PROPERTY = "Q28-CIRCUIT-SOURCE-EQUATION"
LIMITATIONS = ("One pinned BN254 field equation, exact public wire binding, and five witness controls. "
                "Field wrap is allowed. The separate gnark proof uses a different, range-bounded relation; "
                "this archived source-only check supplies no same-artifact proof.")


def published(read_job):
    report = read_job(JOB)
    scope = report["scope"]
    artifact = report["artifact"]
    if (report["id"] != JOB or report["status"] != "completed"
            or report["artifact_verified"] is not True or report["evidence_hash"] != DIGEST
            or sha256(json.dumps(artifact, sort_keys=True).encode()).hexdigest() != DIGEST
            or scope.get("project") != "p13-proof-r2" or scope.get("modules") != ["Q"]
            or scope.get("engines") != ["circuit", "gnark"] or scope.get("network") is not False
            or scope.get("verification_input_sha256") != {SOURCE: SOURCE_DIGEST}):
        raise Blocked("circuit_source_artifact_mismatch")
    rows = [row for row in artifact["observation"]["tools"]
            if row.get("tool") == "circom-r1cs" and row.get("status") == "completed"]
    if (len(rows) != 1 or rows[0].get("source_sha256") != SOURCE_DIGEST
            or rows[0].get("constraints") != 1 or rows[0].get("public_inputs") != 1
            or not any(check.get("property") == PROPERTY and check.get("control") == "polynomial_identity"
                       and check.get("valid") is True and check.get("expected") is True
                       for check in rows[0]["checks"])):
        raise Blocked("circuit_source_observation_missing")
    return {"job": JOB, "sha256": DIGEST, "property": PROPERTY, "limitations": LIMITATIONS}
