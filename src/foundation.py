"""Offline diagnostics for the approved, project-owned ledger fixture."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import sqlite3
import stat
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = b'{"assets":12,"liabilities":12}\n'
REVISION = hashlib.sha256(FIXTURE).hexdigest()
POLICY = {
    "schema": 1, "id": "foundation-ledger", "source": "fixtures/ledger.json",
    "sha256": REVISION, "permission": "project-owned synthetic diagnostic",
    "techniques": ["read-ledger"], "environment": "local", "network": False,
    "language": "JSON", "build": None, "compiler": None,
    "expected": "assets equal liabilities", "exclude": ["all other files and targets"],
}


class Blocked(ValueError):
    pass


def local_path(root, relative):
    # No symlinks or Windows junctions, including directories above the leaf.
    current = root
    for part in Path(relative).parts:
        if part in {".", ".."} or ":" in part or Path(part).anchor:
            raise Blocked
        current = current / part
        try:
            info = current.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 1024:
            raise Blocked
    return current


def bounded_read(path, limit):
    if not stat.S_ISREG(path.lstat().st_mode):
        raise Blocked
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise Blocked
    return data


def diagnostic(root, case):
    now = lambda: datetime.now(timezone.utc).isoformat()
    result = {"schema": 1, "id": uuid.uuid4().hex, "adapter": "ledger-mock/1",
              "case": case if case in ("success", "failure") else "invalid",
              "started": now(), "python": platform.python_version(),
              "status": "blocked", "code": "scope_denied", "findings": [],
              "provider_calls": 0}
    try:
        if case not in ("success", "failure"):
            raise Blocked
        manifest = bounded_read(local_path(root, "projects/synthetic.json"), 4096)
        # Compare normalized JSON, preserving the distinction between false and 0.
        if json.dumps(json.loads(manifest), sort_keys=True) != json.dumps(POLICY, sort_keys=True):
            raise Blocked
        data = bounded_read(local_path(root, POLICY["source"]), 512)
        if hashlib.sha256(data).hexdigest() != REVISION:
            raise Blocked
        result.update(source_sha256=REVISION, manifest_sha256=hashlib.sha256(manifest).hexdigest())
        if case == "failure":
            result.update(status="tool_error", code="injected_adapter_failure")
        else:
            ledger = json.loads(data)
            result.update(status="completed", code="fixture_checked",
                          matches=ledger["assets"] == ledger["liabilities"])
    except (Blocked, OSError, ValueError, UnicodeError, RecursionError):
        pass  # Only allowlisted codes cross the diagnostics boundary.
    result["finished"] = now()
    return result


class DiagnosticParser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, '{"status":"blocked","code":"invalid_arguments"}\n')


def main():
    parser = DiagnosticParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor")
    smoke = sub.add_parser("smoke")
    smoke.add_argument("--case", choices=["success", "failure"], default="success")
    args = parser.parse_args()
    if args.command == "doctor":
        print(json.dumps({"python": platform.python_version(), "sqlite": sqlite3.sqlite_version,
                          "adapter": "ledger-mock/1", "provider": "disabled"}))
        return 0
    record = diagnostic(ROOT, args.case)
    try:
        run = local_path(ROOT, "runs") / record["id"]
        run.mkdir(parents=True, exist_ok=False)
        tmp = run / "record.tmp"
        tmp.write_text(json.dumps(record, indent=2), encoding="utf-8")
        tmp.replace(run / "record.json")
    except (OSError, Blocked):
        print('{"status":"tool_error","code":"evidence_write_failed"}')
        return 4
    print(json.dumps(record))
    return {"completed": 0, "blocked": 2, "tool_error": 3}[record["status"]]


if __name__ == "__main__":
    sys.exit(main())
