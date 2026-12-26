"""Passive inventory of explicitly approved local source packages."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import tomllib

from foundation import Blocked, bounded_read, local_path


MANIFESTS = {"foundry.toml", "package.json", "remappings.txt", "hardhat.config.js", "hardhat.config.ts",
             "hardhat.config.cjs", "hardhat.config.mjs", "hardhat.config.cts", "hardhat.config.mts",
             "go.mod", "go.sum", "cargo.toml", "cargo.lock"}
IGNORED = {"node_modules", "out", "cache", "artifacts", "coverage", "runs", "venv", "__pycache__"}
LANGUAGES = {".sol": "Solidity", ".vy": "Vyper", ".move": "Move", ".rs": "Rust", ".cairo": "Cairo",
             ".go": "Go", ".circom": "Circom"}
UNSUPPORTED = ["compile", "run_tests", "static_analysis", "property_testing", "package_install"]


def repository_path(root, relative):
    parts = PurePosixPath(relative).parts
    if (len(parts) < 2 or parts[0] not in {"fixtures", "assessments"}
            or any(part in {"", ".", ".."} for part in relative.split("/"))
            or any(not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}", part)
                   or part.endswith(".") for part in parts)):
        raise Blocked
    path = local_path(root, PurePosixPath(*parts))
    if not stat.S_ISDIR(path.lstat().st_mode):
        raise Blocked
    return path


def files_in(root):
    files = []
    stack = [(root, 0)]
    scanned = 0
    while stack:
        directory, depth = stack.pop()
        if depth > 12:
            raise Blocked
        local_path(root, directory.relative_to(root))
        with os.scandir(directory) as entries:
            for entry in entries:
                scanned += 1
                if scanned > 4096:
                    raise Blocked
                lower = entry.name.casefold()
                if lower.startswith(".") or lower in IGNORED:
                    continue
                info = entry.stat(follow_symlinks=False)
                if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 1024:
                    raise Blocked
                if stat.S_ISDIR(info.st_mode):
                    stack.append((Path(entry.path), depth + 1))
                elif stat.S_ISREG(info.st_mode):
                    path = Path(entry.path)
                    if (path.suffix.lower() in LANGUAGES or lower in MANIFESTS
                            or lower.startswith(("readme", "license"))
                            or (path.suffix.lower() in {".md", ".rst"} and "docs" in path.relative_to(root).parts)
                            or (path.suffix.lower() in {".ts", ".js"} and "test" in path.relative_to(root).parts)):
                        files.append(path.relative_to(root).as_posix())
    return sorted(files)


def declared_dependencies(data):
    manifest = json.loads(data)
    if not isinstance(manifest, dict):
        raise Blocked
    result = {}
    for section in ("dependencies", "devDependencies", "peerDependencies"):
        deps = manifest.get(section, {})
        if not isinstance(deps, dict) or len(deps) > 256:
            raise Blocked
        # Keep package names and conventional version ranges. URL or path specs can contain credentials.
        result[section] = {
            name: value if (isinstance(value, str) and
                            re.fullmatch(r"[0-9vV<>=^~.*| +xX-]{1,80}", value)) else "non_registry_spec"
            for name, value in deps.items()
            if re.fullmatch(r"(?:@[a-zA-Z0-9_.-]+/)?[a-zA-Z0-9_.-]{1,120}", name)
        }
    return result


def native_metadata(configs):
    dependencies = {}
    if "go.mod" in configs:
        raw = configs["go.mod"].decode("utf-8")
        # Paths and conventional versions only. Replacement directives never influence planning.
        entries = re.findall(
            r"(?m)^(?:require[ \t]+|[ \t]+)([a-zA-Z0-9._/-]+)[ \t]+(v[0-9][a-zA-Z0-9.+-]*)[ \t]*(?://[^\r\n]*)?\r?$",
            raw)
        dependencies["go_modules"] = [list(entry) for entry in sorted(set(entries))[:64]]
    if "cargo.toml" in configs:
        raw = tomllib.loads(configs["cargo.toml"].decode("utf-8"))
        declared = raw.get("dependencies", {})
        if not isinstance(declared, dict) or len(declared) > 256:
            raise Blocked
        dependencies["cargo_packages"] = sorted(name for name in declared if
                                                re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", name))[:64]
    return dependencies


def inventory(root, relative):
    path = repository_path(root, relative)
    files = files_in(path)
    if len(files) > 1024:
        raise Blocked
    manifests = [name for name in files if Path(name).name.casefold() in MANIFESTS]
    root_manifests = set(manifests)
    hashes = {}
    configs = {}
    total = 0
    for name in files:
        data = bounded_read(local_path(path, name), 256 * 1024)
        total += len(data)
        if total > 16 * 1024 * 1024:
            raise Blocked
        hashes[name] = hashlib.sha256(data).hexdigest()
        if "/" not in name and name.casefold() in {"foundry.toml", "package.json", "go.mod", "cargo.toml"}:
            configs[name.casefold()] = data
    foundry = "foundry.toml" in root_manifests
    hardhat = any(name.startswith("hardhat.config.") and "/" not in name for name in manifests)
    compiler = None
    libraries = []
    test_dirs = {"test", "tests"}
    if foundry:
        config = tomllib.loads(configs["foundry.toml"].decode("utf-8"))
        profiles = config.get("profile", {})
        if not isinstance(profiles, dict):
            raise Blocked
        profile = profiles.get("default", {})
        if not isinstance(profile, dict):
            raise Blocked
        version = profile.get("solc") or profile.get("solc_version")
        if isinstance(version, str) and re.fullmatch(r"v?\d+\.\d+\.\d+", version):
            compiler = version
        candidate = profile.get("test")
        if isinstance(candidate, str) and re.fullmatch(r"[a-zA-Z0-9_/-]{1,128}", candidate):
            test_dirs.add(candidate.strip("/"))
        libraries = profile.get("libs", [])
        if not isinstance(libraries, list) or not all(isinstance(item, str) for item in libraries):
            raise Blocked
        libraries = [item for item in libraries if re.fullmatch(r"[a-zA-Z0-9_/-]{1,128}", item)]
    languages = sorted({LANGUAGES[Path(name).suffix.lower()] for name in files
                        if Path(name).suffix.lower() in LANGUAGES})
    tests = [name for name in files if Path(name).suffix.lower() in (*LANGUAGES, ".js", ".ts")
             and (name.endswith((".t.sol", "_test.go")) or any(name.startswith(folder + "/") for folder in test_dirs))]
    sources = [name for name in files if Path(name).suffix.lower() in LANGUAGES and name not in tests]
    documentation = [name for name in files if Path(name).suffix.lower() in {".md", ".rst"}
                     or Path(name).name.casefold().startswith(("readme", "license"))]
    native_builds = [label for file, label in (("go.mod", "Go modules"), ("cargo.toml", "Cargo")) if file in configs]
    return {"schema": 1, "type": "project_inventory", "source": path.relative_to(root).as_posix(),
            "authorization": "operator_approved_local_metadata", "network": False,
            "languages": languages, "build_systems": (["Foundry"] if foundry else []) +
            (["Hardhat"] if hardhat else []) + native_builds,
            "compiler": {"declared_foundry_solc": compiler, "hardhat": "uninspected" if hardhat else None},
            "dependencies": {"foundry_library_paths": libraries, "package": declared_dependencies(configs["package.json"])
                             if "package.json" in root_manifests else {}, **native_metadata(configs)},
            "sources": sources, "tests": tests, "documentation": documentation, "manifests": manifests,
            "file_sha256": hashes, "capabilities": {"supported": ["metadata_inventory"],
                                                   "unsupported": UNSUPPORTED}}
