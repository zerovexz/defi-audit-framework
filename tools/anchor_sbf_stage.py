"""Stage and compare the educational SBF build against the reviewed Anchor host closure."""
from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path
import sys
import tomllib

sys.path.insert(0,str(Path(__file__).resolve().parent))
import anchor_isolated_stage as anchor
from litesvm_preflight import ROOT, verified
from foundation import Blocked, bounded_read, local_path
from sbf_source_stage import digest

PROJECT = "fixtures/anchor-sbf-qualification/"
SDK = Path("/opt/defi-advanced-sbf-1.58")
TARGET = "sbpfv1-solana-solana"


def stage(jail):
    anchor.stage(jail)
    app = jail / "app"
    release = jail / "anchor-lang-0.32.1"
    (app / "src").rename(release / "src")
    (app / "src").mkdir()
    (app / "src/lib.rs").write_bytes(verified(ROOT,PROJECT+"program.rs","ccfde90db63e2c5c255518a2f347d56649204bab6a352e029a5727a23142bc16",8192))
    (app / "Cargo.toml").write_bytes(verified(ROOT,PROJECT+"Cargo.toml","197c761ded1732ef0541f0417846b7d71c8f6ca118dc77fa9e08092c6eafb552",4096))
    with (app / "Cargo.lock").open("a", encoding="utf-8") as lock:
        lock.write('\n[[package]]\nname = "educational-anchor-sbf"\nversion = "0.1.0"\ndependencies = ["anchor-lang"]\n')
    reviewed_lock = ROOT / "research/systematic-assurance/anchor-sbf-Cargo.lock"
    if reviewed_lock.is_file():
        (app / "Cargo.lock").write_bytes(check_lock(reviewed_lock))
    with (app / ".cargo/config.toml").open("a",encoding="utf-8") as config:
        config.write('\n[target.sbpfv1-solana-solana]\nlinker = "/sdk/llvm/bin/ld.lld"\n')
    record = json.loads(verified(ROOT,"research/advanced-program/solana/sbf-extracted.json",
                               "6845e41ff4be9391607621a799986eb12f409cf7dc9dc6687db2770ba370f4e1",8192))
    closure = json.loads(verified(SDK,"local-closure.json",record["closure_sha256"],1 << 20))
    if (str(SDK) != record["linux_cache"] or any(digest(SDK / path) != pin for path,pin in closure["files"].items())
            or any(str((SDK / path).readlink()) != value for path,value in closure["links"].items())):
        raise Blocked("anchor_sbf_sdk_changed")


def check_lock(path):
    raw = path.read_bytes()
    if len(raw) > 256 << 10:
        raise Blocked("anchor_sbf_lock_limit")
    original = tomllib.loads(anchor.sources.pinned(anchor.sources.LOCK,anchor.sources.LOCK_SHA256).decode())
    known = {(row["name"],row["version"],row.get("source"),row.get("checksum")) for row in original["package"]}
    known.add(("educational-anchor-sbf","0.1.0",None,None))
    new = tomllib.loads(raw.decode())
    keys = [(row["name"],row["version"],row.get("source"),row.get("checksum")) for row in new["package"]]
    if len(set(keys)) != len(keys) or not set(keys) <= known or ("educational-anchor-sbf","0.1.0",None,None) not in keys:
        raise Blocked("anchor_sbf_lock_registries_or_checksums_changed")
    return raw


def review(expected):
    raw = sys.stdin.buffer.read((8 << 20) + 1)
    if len(raw) > 8 << 20:
        raise Blocked("anchor_sbf_metadata_limit")
    metadata = json.loads(raw)
    host = json.loads(verified(ROOT,"research/offline-batch/anchor-host-graph.json","0b60b3c1b02a7b8897d5a3f0800bf0127a57faeecc8f89c077047d6b325bd383",2 << 20))
    reviewed = {(row["name"],row["version"]): set(row["targets"]) for row in host["graph"]}
    packages, unreviewed = [], []
    for row in sorted(metadata["packages"], key=lambda item:(item["name"],item["version"])):
        key = (row["name"],row["version"])
        targets = {kind for item in row["targets"] for kind in item["kind"]}
        if (targets & {"custom-build","proc-macro"}) - reviewed.get(key,set()):
            unreviewed.append(list(key))
        packages.append({"name":key[0],"version":key[1],"license":row["license"],"targets":sorted(targets)})
    graph = {"target":TARGET,"status":"review_required" if unreviewed else "reviewed_build_targets",
             "packages":packages,"unreviewed_build_targets":unreviewed,"metadata_sha256":sha256(raw).hexdigest(),
              "source_sha256":sha256((ROOT / PROJECT / "program.rs").read_bytes()).hexdigest(),
             "lock_sha256":sha256(check_lock(ROOT / "research/systematic-assurance/anchor-sbf-Cargo.lock")).hexdigest(),
             "stage_sha256":sha256(Path(__file__).read_bytes()).hexdigest(),
             "runner_sha256":sha256((ROOT / "tools/run_anchor_sbf_qualification.sh").read_bytes()).hexdigest()}
    pin = sha256(json.dumps(graph,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    if expected and (expected != pin or unreviewed):
        raise Blocked("anchor_sbf_target_approval_required")
    print(json.dumps({**graph,"review_sha256":pin},sort_keys=True))


def artifact(jail):
    raw = sys.stdin.buffer.read((8 << 20) + 1)
    if len(raw) > 8 << 20:
        raise Blocked("anchor_sbf_build_receipt_limit")
    outputs = []
    successful = False
    for line in raw.splitlines():
        row = json.loads(line)
        if row["reason"] == "build-finished":
            successful = row["success"] is True
        if row["reason"] == "compiler-message" and row["message"].get("rendered"):
            print(row["message"]["rendered"],end="",file=sys.stderr)
        if row["reason"] == "compiler-artifact" and row["manifest_path"] == "/app/Cargo.toml":
            outputs.extend(name for name in row["filenames"] if name.endswith(".so"))
    if not successful or len(outputs) != 1 or not outputs[0].startswith(f"/scratch/target/{TARGET}/release/"):
        raise Blocked("anchor_sbf_missing_unique_cdylib")
    payload = bounded_read(local_path(jail,outputs[0].lstrip("/")),1 << 20)
    if payload[:6] != bytes([127,69,76,70,2,1]) or int.from_bytes(payload[18:20],"little") != 263:
        raise Blocked("anchor_sbf_invalid_elf")
    graph = json.loads((ROOT / "research/systematic-assurance/anchor-sbf-graph.json").read_bytes())
    print(json.dumps({"bytes":len(payload),"sha256":sha256(payload).hexdigest(),
                      "target":TARGET,"filename":Path(outputs[0]).name,"graph_sha256":graph["review_sha256"],
                      "source_sha256":graph["source_sha256"],"base64":b64encode(payload).decode()}))


if __name__ == "__main__":
    action, value = sys.argv[1:]
    if action == "stage":
        stage(Path(value))
    elif action == "lock":
        sys.stdout.buffer.write(check_lock(Path(value)))
    elif action == "artifact":
        artifact(Path(value))
    elif action == "review":
        review(value)
    else:
        sys.exit(2)
