"""Stage reviewed release inputs and fingerprint Cargo's isolated target metadata."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
import tarfile
import tomllib

sys.path.insert(0, str(Path(__file__).resolve().parent))
import anchor_locked_sources as sources
from litesvm_preflight import DOWNLOADS, HOST_SHA, NATIVE_SHA, materialize, verified
from foundation import Blocked

ROOT = sources.ROOT
PROBE = "fixtures/anchor-qualification/educational-account.rs"


def stage(jail):
    lock = sources.pinned(sources.LOCK, sources.LOCK_SHA256)
    rows = tomllib.loads(lock.decode())["package"]
    anchor = sources.pinned(sources.ARCHIVE, sources.ANCHOR_SHA256)
    materialize(anchor, "anchor-lang-0.32.1", sources.ANCHOR_SHA256, jail)
    app = jail / "app"
    release = jail / "anchor-lang-0.32.1"
    (app / "src").rmdir()
    (release / "src").rename(app / "src")
    manifest = (release / "Cargo.toml").read_bytes()
    (app / "Cargo.toml").write_bytes(manifest + b'\n[[example]]\nname = "educational-account"\npath = "example.rs"\n')
    (app / "Cargo.lock").write_bytes(lock)
    (app / "example.rs").write_bytes(verified(ROOT, PROBE, "ddbd95b105138acea6fcbb02f1be29af715fd6f3eb627951a25ef3224ac576cf", 8192))
    (app / ".cargo/config.toml").write_text(
        '[source.crates-io]\nreplace-with = "local"\n[source.local]\ndirectory = "/vendor"\n')
    identities = []
    with tarfile.open(fileobj=BytesIO(sources.pinned(sources.BUNDLE, sources.BUNDLE_SHA256)), mode="r:") as bundle:
        names = set(bundle.getnames())
        for row in rows:
            if "source" not in row:
                if row["name"] != "anchor-lang" or row["version"] != "0.32.1":
                    raise Blocked("anchor_unapproved_local_package")
                continue
            stem = f"{row['name']}-{row['version']}"
            filename = stem + ".crate"
            if row["source"] != sources.REGISTRY:
                raise Blocked("anchor_unapproved_registry")
            choices = (sources.CACHE / filename, ROOT / DOWNLOADS / "resolver" / filename)
            local = next((path for path in choices if path.is_file()), None)
            if local is not None:
                payload = sources.pinned(local.relative_to(ROOT).as_posix(), row["checksum"])
            elif filename in names:
                with bundle.extractfile(filename) as selected:
                    payload = selected.read(sources.MAX_ARCHIVE + 1)
            else:
                raise Blocked(f"anchor_archive_missing:{stem}")
            identities.append(sources.inspect(payload, row))
            materialize(payload, stem, row["checksum"], jail / "vendor")
    if len(identities) != 154:
        raise Blocked("anchor_archive_count_changed")
    native = json.loads(verified(ROOT, "tools/locks/litesvm-native.json", NATIVE_SHA, 16384))
    for row in native:
        payload = verified(ROOT, DOWNLOADS + "native/" + row["file"], row["sha256"], row["size"])
        (jail / "archives" / row["file"]).write_bytes(payload)
    (jail / "host.sha256").write_bytes(verified(ROOT, "tools/locks/litesvm-host.sha256", HOST_SHA, 4096))


def review(approved_hash):
    raw = sys.stdin.buffer.read((8 << 20) + 1)
    if len(raw) > 8 << 20:
        raise Blocked("anchor_metadata_too_large")
    meta = json.loads(raw)
    nodes = {row["id"]: row for row in meta["resolve"]["nodes"]}
    packages = {row["id"]: row for row in meta["packages"]}
    root = packages[meta["resolve"]["root"]]
    if root["name"] != "anchor-lang" or root["version"] != "0.32.1" or root["manifest_path"] != "/app/Cargo.toml":
        raise Blocked("anchor_resolved_root_changed")
    graph = []
    for identity, row in sorted(packages.items()):
        if row["id"] != root["id"]:
            if row["source"] != sources.REGISTRY or not row["manifest_path"].startswith("/vendor/"):
                raise Blocked("anchor_resolution_outside_vendor")
        graph.append({"name": row["name"], "version": row["version"], "license": row.get("license"),
                      "features": sorted(nodes[identity]["features"]),
                      "dependencies": [{"id": dep["pkg"], "name": dep["name"],
                                        "kind": dep["dep_kinds"]}
                                       for dep in sorted(nodes[identity]["deps"], key=lambda dep: (dep["name"], dep["pkg"]))],
                      "targets": sorted({kind for target in row["targets"] for kind in target["kind"]})})
    files = [PROBE, "tools/anchor_isolated_stage.py", "tools/run_anchor_qualification.sh",
             "tools/anchor_locked_sources.py", "tools/litesvm_preflight.py"]
    report = {"graph": graph, "release_archive_sha256": sources.ANCHOR_SHA256,
              "release_lock_sha256": sources.LOCK_SHA256, "target": "x86_64-unknown-linux-gnu",
              "review_inputs": {name: sha256((ROOT / name).read_bytes()).hexdigest() for name in files}}
    digest = sha256(json.dumps(report, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    if approved_hash and digest != approved_hash:
        raise Blocked("anchor_target_review_digest_mismatch")
    print(json.dumps({**report, "review_sha256": digest}, sort_keys=True))


if __name__ == "__main__":
    action, value = sys.argv[1:]
    if action == "stage":
        stage(Path(value))
    elif action == "review":
        review(value)
    else:
        sys.exit(2)
