"""Stage the fixed Cargo closure and normalize its local build and policy evidence."""
import hashlib
import json
from pathlib import Path
import stat
import subprocess
import sys
import tomllib

FIXTURE = "assessments/p23-cargo-assurance"
PIN = "e66fe7be1e22435b7d1955b14fedf8f43d39b68ca1cbac1beb9d74849e5bbb3c"
LABEL_PIN = "e72abd3aaa3fdda3de8248fab1fcabe3299e5cab9d2717b42495ce50df97380b"
ALLOWED = {"Cargo.toml", "Cargo.lock", "README.md", "amounts/Cargo.toml", "amounts/src/lib.rs",
           "credit-assurance/Cargo.toml", "credit-assurance/src/lib.rs"}
PACKAGES = {"amounts", "credit-assurance"}
RULE = "clippy::unwrap_used"
ENV = {"PATH": "/rust/bin", "HOME": "/scratch", "CARGO_HOME": "/scratch/cargo-home",
       "CARGO_NET_OFFLINE": "true", "CARGO_BUILD_JOBS": "1", "CARGO_INCREMENTAL": "0",
       "CARGO_TERM_COLOR": "never", "TMPDIR": "/scratch", "LANG": "C.UTF-8",
       "RUSTC": "/rust/bin/rustc", "RUSTFLAGS": "--remap-path-prefix=/app=/reviewed",
       "RUST_BACKTRACE": "0"}


def pinned_file(root, relative, pin):
    current = root
    for part in relative.split("/"):
        current = current / part
        details = current.lstat()
        if stat.S_ISLNK(details.st_mode) or getattr(details, "st_file_attributes", 0) & 1024:
            raise ValueError("linked_package_input")
    if not stat.S_ISREG(details.st_mode) or details.st_size > 8192:
        raise ValueError("unexpected_package_input")
    data = current.read_bytes()
    if hashlib.sha256(data).hexdigest() != pin:
        raise ValueError("package_input_digest_mismatch")
    return data


def stage(root, target, fixture=FIXTURE, manifest_pin=PIN):
    manifest = json.loads(pinned_file(root, fixture + "/cargo-assessment.json", manifest_pin))
    if (manifest.get("schema") != 1 or manifest["toolchain"] != "1.92.0"
            or set(manifest["files"]) != ALLOWED):
        raise ValueError("unapproved_package_closure")
    entries = {name: pinned_file(root, fixture + "/" + name, pin) for name, pin in manifest["files"].items()}
    workspace = tomllib.loads(entries["Cargo.toml"].decode())
    if workspace != {"workspace": {"members": ["amounts", "credit-assurance"], "resolver": "2"}}:
        raise ValueError("unapproved_workspace")
    for package in PACKAGES:
        manifest = tomllib.loads(entries[f"{package}/Cargo.toml"].decode())
        package_fields = {"name": package, "version": "0.1.0", "edition": "2021", "publish": False, "build": False}
        allowed = {"package": package_fields}
        if package == "credit-assurance":
            allowed["dependencies"] = {"amounts": {"path": "../amounts", "version": "=0.1.0"}}
        if manifest != allowed:
            raise ValueError("unapproved_crate_configuration")
    for name, data in entries.items():
        path = target / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def invoke(name, *arguments, target="default"):
    result = subprocess.run([f"/rust/bin/{name}", *arguments], cwd="/app",
                            env=dict(ENV, CARGO_TARGET_DIR=f"/scratch/{target}"), check=False,
                            capture_output=True, timeout=15)
    if result.returncode or len(result.stdout) > 65536 or len(result.stderr) > 65536:
        print(json.dumps({"tool": name, "exit_code": result.returncode,
                          "diagnostic": result.stderr[-400:].decode(errors="replace")}), file=sys.stderr)
        raise ValueError("native_command_failed")
    return result.stdout


def closure():
    graph = json.loads(invoke("cargo", "metadata", "--frozen", "--format-version", "1"))
    packages = {p["name"]: p for p in graph["packages"]}
    if set(packages) != PACKAGES or len(graph["packages"]) != 2 or any(
            row["source"] is not None or row["version"] != "0.1.0"
            or row["manifest_path"] != f"/app/{name}/Cargo.toml"
            or [target["kind"] for target in row["targets"]] != [["lib"]] for name, row in packages.items()):
        raise ValueError("unexpected_native_dependency")
    nodes = {item["id"]: item["dependencies"] for item in graph["resolve"]["nodes"]}
    if nodes != {packages["amounts"]["id"]: [], packages["credit-assurance"]["id"]: [packages["amounts"]["id"]]}:
        raise ValueError("unexpected_native_dependency_edge")
    return sorted(packages)


def build_digest(target):
    invoke("cargo", "build", "--frozen", "--release", "--lib", "-p", "credit-assurance", target=target)
    files = ("libcredit_assurance.rlib", "libamounts.rlib")
    folder = Path("/scratch", target, "release")
    # Cargo publishes only the requested crate at the output root.
    results = {files[0]: hashlib.sha256((folder / files[0]).read_bytes()).hexdigest()}
    dependencies = list((folder / "deps").glob("libamounts-*.rlib"))
    if len(dependencies) != 1:
        raise ValueError("unexpected_build_outputs")
    results[files[1]] = hashlib.sha256(dependencies[0].read_bytes()).hexdigest()
    return results


def lint(rule=RULE):
    output = invoke("cargo", "clippy", "--frozen", "--lib", "-p", "credit-assurance", "--message-format=json",
                    "--", "-A", "clippy::all", "-W", rule, target="lint")
    findings = []
    for line in output.splitlines():
        event = json.loads(line)
        if event["reason"] != "compiler-message":
            continue
        message = event["message"]
        if message["level"] not in {"warning", "error"}:
            continue
        (span,) = (span for span in message["spans"] if span["is_primary"])
        if message["code"]["code"] != rule or span["file_name"] != "credit-assurance/src/lib.rs":
            raise ValueError("unexpected_lint_diagnostic")
        findings.append({"rule": rule, "source": span["file_name"], "line": span["line_start"]})
    return findings


def verify():
    packages = closure()
    versions = {name: invoke(name, *args).decode().strip() for name, args in (
        ("rustc", ("--version",)), ("cargo", ("--version",)), ("cargo-clippy", ("--version",)))}
    if not all("1.92.0" in version or version.startswith("clippy 0.1.92") for version in versions.values()):
        raise ValueError("unexpected_native_tool_versions")
    first = build_digest("build-a")
    second = build_digest("build-b")
    findings = lint()
    if first != second:
        raise ValueError("native_reproduction_mismatch")
    return {"status": "measured", "toolchain": versions,
            "fixture_manifest_sha256": PIN, "packages": packages, "isolated_linux": True, "offline": True,
            "artifact_sha256": first, "build_repetitions": 2, "lint_findings": findings}


def grade(root, evidence):
    if evidence["status"] != "measured" or evidence["fixture_manifest_sha256"] != PIN:
        raise ValueError("native_measurement_unavailable")
    labels = json.loads(pinned_file(root, "tests/labels/p23-clippy.json", LABEL_PIN))
    expected = {(x["source"], x["line"], x["rule"]) for x in labels["findings"]}
    measured = {(x["source"], x["line"], x["rule"]) for x in evidence["lint_findings"]}
    if len(measured) != len(evidence["lint_findings"]):
        raise ValueError("duplicate_lint_location")
    return dict(evidence, status="verified" if expected == measured else "mismatch",
                false_positives=len(measured - expected), missed_findings=len(expected - measured),
                correct_locations=len(measured & expected))


if __name__ == "__main__":
    try:
        if len(sys.argv) == 4 and sys.argv[1] == "stage":
            stage(Path(sys.argv[2]), Path(sys.argv[3]))
        elif sys.argv[1:] == ["verify"]:
            evidence = verify()
            print(json.dumps(evidence, sort_keys=True))
        elif sys.argv[1:] == ["grade"]:
            raw = sys.stdin.buffer.read(64 * 1024 + 1)
            if len(raw) > 64 * 1024:
                raise ValueError("native_measurement_size_limit")
            evidence = grade(Path(__file__).resolve().parents[1], json.loads(raw))
            print(json.dumps(evidence, sort_keys=True))
            sys.exit(0 if evidence["status"] == "verified" else 1)
        else:
            sys.exit(72)
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as error:
        print(json.dumps({"status": "incomplete", "code": str(error)}))
        sys.exit(2)
