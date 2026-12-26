"""Verify and stage a bounded, explicitly approved Solidity package."""
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from foundation import Blocked, bounded_read, local_path
import ingestion
import relations
import spec_library


MANIFEST = "assessment.json"
COMPILER = "0.8.30"
COMPILER_SHA256 = "f3e987dc6ecebd4bd350c48edcbc320b46cf9e3109bd3fc3d88f1acaf4c428f7"
ACCEPTED_REVIEW = {"funded_epoch", "integer_math", "recorded_relations"}
DEP_LIMIT = 256 * 1024
CAPABILITIES = ("compile", "architecture", "observations")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def unique_fields(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise Blocked
        data[key] = value
    return data


def relative_path(name):
    if not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*(?:/[a-zA-Z0-9][a-zA-Z0-9_.-]*)*", name):
        raise Blocked
    if len(name) > 160 or any(part.endswith(".") for part in name.split("/")):
        raise Blocked
    return name


def review_layout(plan):
    layout = plan["layout"]
    fields = ("baseline", "candidate", "negative_control")
    if (type(layout) is not dict or set(layout) != {*fields, "upgrades_core"}
            or type(layout["upgrades_core"]) is not bool):
        raise Blocked
    keys = set()
    for field in fields:
        target = layout[field]
        if (type(target) is not dict or set(target) != {"source", "contract"}
                or target["source"] not in plan["sources"]
                or not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]{0,80}", target["contract"])):
            raise Blocked
        keys.add((target["source"], target["contract"]))
    if len(keys) != len(fields):
        raise Blocked


def read_plan(root, source, pin):
    if not isinstance(pin, str) or not re.fullmatch(r"[0-9a-f]{64}", pin):
        raise Blocked
    directory = ingestion.repository_path(root, source)
    raw = bounded_read(local_path(directory, MANIFEST), 16384)
    if sha256(raw) != pin:
        raise Blocked
    plan = json.loads(raw, object_pairs_hook=unique_fields)
    v1 = {"schema", "compiler", "build", "source_root", "sources", "tests", "review", "documentation"}
    v2 = v1 | {"category", "specification", "scan"}
    schemas = {1: v1, 2: v2, 3: v2 | {"layout"}, 4: v2 | {"source_policy"}}
    if (type(plan) is not dict or type(plan.get("schema")) is not int or plan["schema"] not in schemas
            or set(plan) != schemas[plan["schema"]]
            or plan["compiler"] != COMPILER or plan["build"] not in {"Foundry", "solc", "Hardhat"}
            or (plan["build"] == "Hardhat" and plan["schema"] != 4)):
        raise Blocked
    source_root = relative_path(plan["source_root"])
    inputs = {}
    total = 0
    folded = set()
    for role, limit in (("sources", 32), ("tests", 2), ("documentation", 8)):
        names = plan[role]
        if type(names) is not dict or len(names) > limit or (role == "sources" and not names):
            raise Blocked
        for name, digest in names.items():
            relative_path(name)
            if (name.casefold() in folded or type(digest) is not str or not re.fullmatch(r"[0-9a-f]{64}", digest)
                    or (role in {"sources", "tests"} and not name.endswith(".sol"))
                    or (role == "sources" and not name.startswith(source_root + "/"))):
                raise Blocked
            folded.add(name.casefold())
            data = bounded_read(local_path(directory, name), DEP_LIMIT)
            total += len(data)
            if total > 512 * 1024 or sha256(data) != digest:
                raise Blocked
            inputs[name] = data
    if plan["review"] is None:
        if plan["tests"]:
            raise Blocked
    elif plan["review"] not in ACCEPTED_REVIEW or len(plan["tests"]) != 1:
        raise Blocked
    if plan["schema"] >= 2:
        specification = plan["specification"]
        if (not isinstance(plan["category"], str) or not re.fullmatch(r"[a-z][a-z-]{2,30}", plan["category"])
                or plan["review"] != "recorded_relations" or specification not in plan["documentation"]
                or (plan["scan"] is not None and plan["scan"] not in plan["sources"])):
            raise Blocked
        properties = relations.validate(json.loads(inputs[specification], object_pairs_hook=unique_fields))
        if properties["schema"] >= 2:
            spec_library.binding(root, plan["category"], properties)
    elif plan["review"] == "recorded_relations":
        raise Blocked
    if plan["schema"] == 3:
        review_layout(plan)
    if plan["build"] == "Hardhat":
        configs = [name for name in plan["documentation"]
                   if "/" not in name and name.startswith("hardhat.config.") and name in ingestion.MANIFESTS]
        if len(configs) != 1:
            raise Blocked
    if plan.get("source_policy") is not None:
        policy = plan["source_policy"]
        if (type(policy) is not dict or set(policy) != {"rule", "sources"} or policy["rule"] != "explicit-clock-v1"
                or type(policy["sources"]) is not list or not 1 <= len(policy["sources"]) <= 16
                or any(type(name) is not str or name not in plan["sources"] for name in policy["sources"])
                or len(policy["sources"]) != len(set(policy["sources"]))):
            raise Blocked
    return plan, inputs


def selected_capabilities(plan):
    capabilities = list(CAPABILITIES if plan["tests"] else CAPABILITIES[:2])
    if plan.get("scan"):
        capabilities.append("static_analysis")
    if plan.get("source_policy"):
        capabilities.append("clock_source_policy")
    if plan.get("layout"):
        capabilities.append("storage_layout")
        if plan["layout"]["upgrades_core"]:
            capabilities.append("upgrade_validation")
    return capabilities


def make_scope(root, name, source, pin):
    plan, inputs = read_plan(root, source, pin)
    inventory = ingestion.inventory(root, source)
    if "foundry.toml" in plan["documentation"] and (
            plan["build"] != "Foundry" or inventory["compiler"]["declared_foundry_solc"] != COMPILER
            or "Foundry" not in inventory["build_systems"]):
        raise Blocked
    approved = {name: digest for role in ("sources", "tests", "documentation") for name, digest in plan[role].items()}
    if any(name in inventory["file_sha256"] and inventory["file_sha256"][name] != digest
           for name, digest in approved.items()):
        raise Blocked
    # Avoid injecting catalogue or path names into tool commands. All executable inputs are hash-pinned.
    scope = {"schema": 2, "type": "admitted_package", "project": name, "source": source,
            "manifest_sha256": pin, "language": "Solidity", "build": plan["build"], "compiler": COMPILER,
            "capabilities": selected_capabilities(plan), "review": plan["review"],
            "source_root": plan["source_root"], "approved_inputs": approved,
            "inventory": inventory, "environment": "isolated-local-wsl", "network": False,
            "authorization": "operator_approved_manifest_digest"}
    if plan["schema"] >= 2:
        scope.update(category=plan["category"], specification_sha256=plan["documentation"][plan["specification"]],
                     specification=json.loads(inputs[plan["specification"]]), scan=plan["scan"])
        if scope["specification"]["schema"] >= 2:
            scope["requirement_binding"] = spec_library.binding(root, plan["category"], scope["specification"])
    if plan.get("layout"):
        scope["layout"] = plan["layout"]
    if plan.get("source_policy"):
        scope["source_policy"] = plan["source_policy"]
    if plan["build"] == "Hardhat":
        scope["execution_route"] = "solc_approved_sources_and_offline_forge_recorder"
    return scope


def bound_scope(queue, job):
    try:
        row = queue.db.execute("SELECT scope,sha256 FROM assessment_run WHERE id=?", (job,)).fetchone()
        if not row or sha256(row["scope"].encode("ascii")) != row["sha256"]:
            raise Blocked
        scope = json.loads(row["scope"])
        if not isinstance(scope, dict):
            raise Blocked
        return scope
    except (sqlite3.Error, ValueError, UnicodeError, RecursionError):
        raise Blocked from None


def stage(root, source, pin, target):
    plan, inputs = read_plan(root, source, pin)
    target.mkdir(mode=0o755)
    for name in (*plan["sources"], *plan["tests"]):
        path = target / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(inputs[name])
    scope = {key: plan[key] for key in ("compiler", "sources", "tests", "review", "source_root")}
    scope["manifest_sha256"] = pin
    if plan.get("scan"):
        scope["scan"] = plan["scan"]
        (target / ".static-analysis").touch()
    if plan.get("layout"):
        scope["layout"] = plan["layout"]
        if plan["layout"]["upgrades_core"]:
            (target / ".upgrades-core").touch()
    if plan.get("source_policy"):
        scope["source_policy"] = plan["source_policy"]
        (target / ".clock-source-policy").touch()
    (target / MANIFEST).write_text(json.dumps(scope), encoding="utf-8")
    if plan["tests"]:
        (target / ".runtime-observations").touch()
        test, = plan["tests"]
        test_dir = Path(test).parent.as_posix()
        (target / "foundry.toml").write_text(
            '[profile.default]\n'
            f'src = "{plan["source_root"]}"\ntest = "{test_dir}"\n'
            'evm_version = "cancun"\noffline = true\nffi = false\nfs_permissions = []\nlibs = []\n',
            encoding="utf-8")
    for current, _, files in os.walk(target, topdown=False):
        for name in files:
            (Path(current) / name).chmod(0o444)
        Path(current).chmod(0o555)


if __name__ == "__main__":
    try:
        root, source, digest, target = sys.argv[1:]
        stage(Path(root), source, digest, Path(target))
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        sys.exit(72)
