"""Stage one hash-approved native source policy and record its actual lint diagnostics."""
import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cargo_assurance as cargo


FIXTURE = "assessments/p26-clippy"
PIN = "963deedf0f40c9933a485da259937543018069dd5ae4909dbbd0de54c0ffb1c5"
RULE = "clippy::arithmetic_side_effects"


def observe():
    packages = cargo.closure()
    versions = {tool: cargo.invoke(tool, "--version").decode().strip()
                for tool in ("cargo", "rustc", "cargo-clippy")}
    if not (versions["cargo"].startswith("cargo 1.92.0 ") and versions["rustc"].startswith("rustc 1.92.0 ")
            and versions["cargo-clippy"].startswith("clippy 0.1.92 ")):
        raise ValueError("native_version_mismatch")
    findings = cargo.lint(RULE)
    return {"toolchain": versions, "packages": packages, "findings": findings,
            "fixture_manifest_sha256": PIN, "rule": RULE}


if __name__ == "__main__":
    try:
        if len(sys.argv) == 4 and sys.argv[1] == "stage":
            cargo.stage(Path(sys.argv[2]), Path(sys.argv[3]), FIXTURE, PIN)
        elif sys.argv[1:] == ["measure"]:
            print(json.dumps(observe(), sort_keys=True))
        else:
            sys.exit(72)
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as error:
        print(json.dumps({"status": "incomplete", "code": str(error)}))
        sys.exit(2)
