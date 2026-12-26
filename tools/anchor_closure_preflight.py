"""Compare retained Anchor release pins with the reviewed native graph without building."""
from hashlib import sha256
import json
from pathlib import Path
import tomllib

ROOT = Path(__file__).resolve().parents[1]
ANCHOR = "research/integrated-assessment-v1/solana/anchor-lang"
GRAPH = "tools/locks/solana-native-linux.json"
NATIVE_LOCK = "fixtures/solana-native/Cargo.lock"
PINS = {
    f"{ANCHOR}/provenance.json": "23615fd5b6c85e9019033b5792946ccfc9242ed4244934a3ed751355ddc4e293",
    GRAPH: "2053b07b0329c989916c1ba9a97353c50936516feadbc806b4cc3f7f1d7d081d",
    NATIVE_LOCK: "99dbb057fb911fd3f99190f28ec419619e2d707380c1ac8acd8c368407f49a41",
}


def pinned(path, digest):
    raw = (ROOT / path).read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError(f"offline Anchor input changed: {path}")
    return raw


def anchor_gap(manifest, upstream_lock, host_graph):
    """Compare exact identities without resolving targets, features or version ranges."""
    release = {(row["name"], row["version"], row["checksum"]) for row in upstream_lock["package"]
               if row.get("source", "").startswith("registry+") and row.get("checksum")}
    host = {(row["name"], row["version"], row["checksum"]) for row in host_graph["packages"]
            if row.get("checksum")}
    sums = {}
    for name, version, checksum in host:
        sums.setdefault((name, version), set()).add(checksum)
    conflicts = sorted((name, version, digest, sorted(sums[(name, version)] - {digest}))
                       for name, version, digest in release
                       if (name, version) in sums and sums[(name, version)] - {digest})
    direct = []
    for section in ("dependencies", "build-dependencies"):
        for alias, spec in sorted(manifest.get(section, {}).items()):
            name = spec.get("package", alias) if isinstance(spec, dict) else alias
            direct.append({
                "section": section, "declared_as": alias, "package": name,
                "locked": [{"version": v, "checksum": c, "in_host": (n, v, c) in host}
                           for n, v, c in sorted(release) if n == name],
            })
    return {
        "release_identity_count": len(release),
        "host_identity_count": len(host),
        "shared_identity_count": len(release & host),
        "release_identities_absent_from_host": len(release - host),
        "checksum_conflicts": conflicts,
        "anchor_packages_absent_from_host": [list(row) for row in sorted(release - host)
                                            if row[0].startswith("anchor-")],
        "direct_dependencies": direct,
    }


def main():
    provenance = json.loads(pinned(f"{ANCHOR}/provenance.json", PINS[f"{ANCHOR}/provenance.json"]))
    graph = json.loads(pinned(GRAPH, PINS[GRAPH]))
    pinned(NATIVE_LOCK, graph["lock_sha256"])
    if graph["lock_sha256"] != PINS[NATIVE_LOCK] or provenance["version"] != "0.32.1":
        raise ValueError("offline Anchor release identity mismatch")
    pins = {row["path"]: row["sha256"] for row in provenance["files"]}
    archive = provenance["archive"]
    pinned(archive["path"], archive["sha256"])
    manifest_path = f"{ANCHOR}/upstream/Cargo.toml"
    lock_path = f"{ANCHOR}/upstream/Cargo.lock"
    manifest = tomllib.loads(pinned(manifest_path, pins[manifest_path]).decode())
    lock = tomllib.loads(pinned(lock_path, pins[lock_path]).decode())
    report = anchor_gap(manifest, lock, graph)
    report.update(status="static_preflight", compilation_performed=False, runtime_performed=False,
                  limitations=["The release lock contains development and target entries.",
                               "An identity match does not establish feature or target selection.",
                               "Compile an approved offline closure to qualify build behavior."],
                  inputs=PINS | {manifest_path: pins[manifest_path], lock_path: pins[lock_path],
                                archive["path"]: archive["sha256"]})
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
