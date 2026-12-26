"""Validate and inspect Anchor 0.32.1 release-locked crate archives as data."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path, PurePosixPath
import re
import sys
import tarfile
import tomllib
from urllib.request import build_opener, HTTPRedirectHandler

sys.path.insert(0, str(Path(__file__).resolve().parent))
from anchor_closure_preflight import ANCHOR, ROOT, pinned

LOCK = f"{ANCHOR}/upstream/Cargo.lock"
LOCK_SHA256 = "05eba926d04ca97f634a0b4864b620dfffabec980d5844362bc80aedc14f54a3"
ARCHIVE = f"{ANCHOR}/anchor-lang-0.32.1.crate"
ANCHOR_SHA256 = "e67d85d5376578f12d840c29ff323190f6eecd65b00a0b5f2b2f232751d049cc"
BUNDLE = "tools/downloads/local-svm/linux-crates.tar"
BUNDLE_SHA256 = "31344914270ff047ea032eaa00659bbda50733b1c03a60287956330273830a26"
REGISTRY = "registry+https://github.com/rust-lang/crates.io-index"
CACHE = ROOT / ANCHOR / "registry"
MAX_ARCHIVE = 16 << 20


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def inspect(payload, row):
    name, version, checksum = (row[key] for key in ("name", "version", "checksum"))
    stem = f"{name}-{version}"
    if len(payload) > MAX_ARCHIVE or sha256(payload).hexdigest() != checksum:
        raise ValueError(f"crate checksum or size changed: {stem}")
    with tarfile.open(fileobj=BytesIO(payload), mode="r:gz") as crate:
        members = {}
        unpacked = 0
        for member in crate:
            path = PurePosixPath(member.name)
            unpacked += member.size
            if (not member.isfile() or path.parts[:1] != (stem,) or len(path.parts) < 2
                    or any(part in ("..", ".") or ":" in part for part in path.parts)
                    or path.as_posix() != member.name or chr(92) in member.name
                    or member.name in members or unpacked > 96 << 20 or len(members) >= 16000):
                raise ValueError(f"unexpected crate member: {stem}")
            members[member.name] = member
        with crate.extractfile(members[f"{stem}/Cargo.toml"]) as source:
            manifest = tomllib.loads(source.read(256 << 10).decode("utf-8"))
        package = manifest["package"]
        if (package["name"], package["version"]) != (name, version):
            raise ValueError(f"crate manifest identity changed: {stem}")
        build = package.get("build", f"{stem}/build.rs" in members)
        if build is True:
            build = "build.rs"
        if build:
            relative = PurePosixPath(build)
            member = members.get(f"{stem}/{relative.as_posix()}")
            if relative.is_absolute() or ".." in relative.parts or member is None:
                raise ValueError(f"unresolved build script: {stem}")
            with crate.extractfile(member) as source:
                build = {"path": relative.as_posix(), "sha256": sha256(source.read()).hexdigest()}
        return {
            "name": name, "version": version, "sha256": checksum,
            "license": package.get("license"), "license_file": package.get("license-file"),
            "build_script": build, "proc_macro": manifest.get("lib", {}).get("proc-macro", False),
        }


def acquire(row):
    name, version = row["name"], row["version"]
    filename = f"{name}-{version}.crate"
    url = f"https://static.crates.io/crates/{name}/{filename}"
    try:
        with build_opener(NoRedirect).open(url, timeout=22) as response:
            payload = response.read(MAX_ARCHIVE + 1)
        inspect(payload, row)
        with (CACHE / filename).open("xb") as output:
            output.write(payload)
        return filename, None
    except (OSError, ValueError, tarfile.TarError) as exc:
        return filename, type(exc).__name__


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--acquire", action="store_true", help="Fetch missing exact archives from crates.io.")
    args = parser.parse_args()
    packages = tomllib.loads(pinned(LOCK, LOCK_SHA256).decode())["package"]
    root = [row for row in packages if "source" not in row]
    if [(row["name"], row["version"]) for row in root] != [("anchor-lang", "0.32.1")]:
        raise ValueError("unexpected Anchor root")
    rows = [row for row in packages if "source" in row]
    if (len(rows) != 154 or any(
            row["source"] != REGISTRY or not re.fullmatch(r"[a-zA-Z0-9_-]+", row["name"])
            or not re.fullmatch(r"[0-9][0-9A-Za-z.+-]+", row["version"])
            or not re.fullmatch(r"[a-f0-9]{64}", row["checksum"]) for row in rows)):
        raise ValueError("unexpected Anchor lock scope")
    bundle = pinned(BUNDLE, BUNDLE_SHA256)
    present, missing, failures = [], [], {}
    with tarfile.open(fileobj=BytesIO(bundle), mode="r:") as available:
        bundled = set(available.getnames())
        for row in rows:
            filename = f"{row['name']}-{row['version']}.crate"
            local = CACHE / filename
            resolver = ROOT / "tools/downloads/local-svm/resolver" / filename
            if local.is_file():
                present.append(inspect(local.read_bytes(), row))
            elif resolver.is_file():
                present.append(inspect(resolver.read_bytes(), row))
            elif filename in bundled:
                with available.extractfile(filename) as source:
                    present.append(inspect(source.read(MAX_ARCHIVE + 1), row))
            else:
                missing.append(row)
    if args.acquire and missing:
        CACHE.mkdir(exist_ok=True)
        with ThreadPoolExecutor(max_workers=8) as pool:
            failures = {name: error for name, error in pool.map(acquire, missing) if error}
        absent = []
        for row in missing:
            local = CACHE / f"{row['name']}-{row['version']}.crate"
            if local.is_file():
                present.append(inspect(local.read_bytes(), row))
            else:
                absent.append(row)
        missing = absent
    anchor = inspect(pinned(ARCHIVE, ANCHOR_SHA256),
                     {"name": "anchor-lang", "version": "0.32.1", "checksum": ANCHOR_SHA256})
    print(json.dumps({"schema": 1, "lock_sha256": LOCK_SHA256, "root": anchor, "registry_rows": len(rows),
                      "status": "archive_closure_incomplete" if missing else "release_archives_verified",
                      "verified": sorted(present, key=lambda row: (row["name"], row["version"])),
                      "missing": missing, "acquisition_failures": failures,
                      "selected_target_graph": None, "build_scripts_executed": False,
                      "compilation_performed": False, "runtime_performed": False}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
