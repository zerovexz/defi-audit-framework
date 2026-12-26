"""Durable execution of the project-owned ledger and Solidity vault fixtures."""
import contextlib
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import tempfile
import time
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parent))
from foundation import Blocked, DiagnosticParser, FIXTURE, ROOT, diagnostic, local_path
import vault

MAX_ATTEMPTS = 3
LEASE_SECONDS = 12
WALL_SECONDS = 2
CASES = ("success", "failure", "timeout")
TERMINAL = {"completed", "failed", "blocked", "cancelled", "timed_out"}
EXIT = {"completed": 0, "blocked": 2, "failed": 3, "pending": 0,
        "running": 5, "cancelled": 6, "timed_out": 7}
DDL = """CREATE TABLE IF NOT EXISTS task (
    id TEXT PRIMARY KEY, kind TEXT NOT NULL, input_hash TEXT NOT NULL,
    status TEXT NOT NULL, code TEXT NOT NULL, attempt INTEGER NOT NULL DEFAULT 0,
    lease REAL, owner TEXT, updated REAL NOT NULL, evidence BLOB, evidence_hash TEXT
);
CREATE TABLE IF NOT EXISTS events (
    seq INTEGER PRIMARY KEY, id TEXT NOT NULL REFERENCES task(id),
    status TEXT NOT NULL, code TEXT NOT NULL, attempt INTEGER NOT NULL, time REAL NOT NULL
);"""


@contextlib.contextmanager
def transaction(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
    except BaseException:
        db.rollback()
        raise
    else:
        db.commit()


class Queue:
    def __init__(self, path, clock=time.time):
        self.clock = clock
        self.db = sqlite3.connect(path, isolation_level=None, timeout=5)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.execute("PRAGMA synchronous = FULL")
        with transaction(self.db):
            version = self.db.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                for sql in DDL.split(";"):
                    if sql.strip():
                        self.db.execute(sql)
                self.db.execute("PRAGMA user_version = 1")
            elif version != 1:
                raise Blocked

    def get(self, job):
        row = self.db.execute("SELECT * FROM task WHERE id=?", (job,)).fetchone()
        if row is None:
            raise Blocked
        return row

    def event(self, job, status, code, attempt, now):
        self.db.execute("INSERT INTO events(id,status,code,attempt,time) VALUES (?,?,?,?,?)",
                        (job, status, code, attempt, now))

    def submit(self, kind, input_hash, on_create=None):
        if kind not in CASES + vault.VAULT_CASES:
            raise Blocked
        job = uuid.uuid4().hex
        now = self.clock()
        with transaction(self.db):
            self.db.execute("""INSERT INTO task(id,kind,input_hash,status,code,updated)
                               VALUES (?,?,?,'pending','queued',?)""", (job, kind, input_hash, now))
            self.event(job, "pending", "queued", 0, now)
            if on_create is not None:
                on_create(job)
        return job

    def claim(self, job):
        with transaction(self.db):
            row = self.get(job)
            now = self.clock()
            if row["status"] in TERMINAL or (row["status"] == "running" and row["lease"] > now):
                return None
            attempt = row["attempt"] + 1
            if row["status"] == "running":
                self.event(job, "timed_out", "lease_expired", row["attempt"], now)
            if attempt > MAX_ATTEMPTS:
                self.set_terminal(row, "timed_out", "attempts_exhausted", now)
                return None
            token = uuid.uuid4().hex
            duration = vault.LEASE_SECONDS if row["kind"] in vault.VAULT_CASES else LEASE_SECONDS
            self.db.execute("""UPDATE task SET status='running',code='leased',attempt=?,
                               lease=?,owner=?,updated=? WHERE id=?""",
                            (attempt, now + duration, token, now, job))
            self.event(job, "running", "leased", attempt, now)
            return token

    def set_terminal(self, row, status, code, now, observation=None):
        adapter = "synthetic-vault/1" if row["kind"] in vault.VAULT_CASES else "ledger-process/1"
        payload = {"schema": 1, "id": row["id"], "attempt": row["attempt"],
                   "adapter": adapter, "input_sha256": row["input_hash"],
                   "status": status, "code": code, "observation": observation}
        data = json.dumps(payload, sort_keys=True).encode("utf-8")
        digest = hashlib.sha256(data).hexdigest()
        self.db.execute("""UPDATE task SET status=?,code=?,lease=NULL,owner=NULL,updated=?,
                           evidence=?,evidence_hash=? WHERE id=?""",
                        (status, code, now, data, digest, row["id"]))
        self.event(row["id"], status, code, row["attempt"], now)

    def finish(self, job, token, status, code, observation=None):
        with transaction(self.db):
            row = self.get(job)
            now = self.clock()
            if row["status"] != "running" or row["owner"] != token or row["lease"] <= now:
                return False
            self.set_terminal(row, status, code, now, observation)
            return True

    def cancel(self, job):
        with transaction(self.db):
            row = self.get(job)
            if row["status"] not in TERMINAL:
                self.set_terminal(row, "cancelled", "cancel_requested", self.clock())

    def report(self, job):
        row = self.get(job)
        report = {key: row[key] for key in ("id", "status", "code", "attempt", "evidence_hash")}
        report["events"] = [dict(event) for event in self.db.execute(
            "SELECT status,code,attempt,time FROM events WHERE id=? ORDER BY seq", (job,))]
        if row["evidence"] is not None:
            data = row["evidence"]
            report["artifact_verified"] = False
            if isinstance(data, bytes) and hashlib.sha256(data).hexdigest() == row["evidence_hash"]:
                try:
                    artifact = json.loads(data)
                except (ValueError, RecursionError):
                    return report
                adapter = "synthetic-vault/1" if row["kind"] in vault.VAULT_CASES else "ledger-process/1"
                envelope = {"schema": 1, "id": job, "attempt": row["attempt"], "adapter": adapter,
                            "input_sha256": row["input_hash"], "status": row["status"], "code": row["code"]}
                if (isinstance(artifact, dict) and set(artifact) == envelope.keys() | {"observation"}
                        and all(type(artifact[k]) is type(v) and artifact[k] == v for k, v in envelope.items())):
                    report["artifact_verified"] = True
                    report["artifact"] = artifact
        elif row["status"] in TERMINAL:
            report["artifact_verified"] = False
        return report


def input_digest(root):
    result = diagnostic(root, "success")
    if result["status"] != "completed":
        raise Blocked
    parts = (result["source_sha256"], result["manifest_sha256"],
             hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    return hashlib.sha256(":".join(parts).encode("ascii")).hexdigest()


def worker(kind):
    if kind == "timeout":
        time.sleep(6)
        return 7
    if kind == "failure":
        return 3
    if kind != "success":
        return 2
    with open("ledger.json", "rb") as stream:
        data = stream.read(len(FIXTURE) + 1)
    if data != FIXTURE:
        return 2
    ledger = json.loads(data)
    return 0 if ledger["assets"] == ledger["liabilities"] else 3


def remove_workspace(workspace):
    # Windows can retain the child working directory briefly after process exit.
    for attempt in range(10):
        try:
            (workspace / "ledger.json").unlink(missing_ok=True)
            workspace.rmdir()
            return
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(0.05)


def run_worker(queue, job, token, kind, workspace):
    environment = {name: os.environ[name] for name in ("SystemRoot",)
                   if name in os.environ}
    with subprocess.Popen(
        [sys.executable, "-I", "-S", "-B", str(Path(__file__).resolve()), "_worker", kind],
        cwd=workspace, env=environment, stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    ) as process:
        deadline = time.monotonic() + WALL_SECONDS
        try:
            while process.poll() is None:
                if queue.get(job)["owner"] != token:
                    return None
                if time.monotonic() >= deadline:
                    return "timed_out", "wall_limit", None
                time.sleep(0.05)
            if process.returncode == 0:
                return "completed", "ledger_checked", "balanced"
            return "failed", "synthetic_worker_failed", None
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()


def execute(queue, root, job):
    token = queue.claim(job)
    if token is None:
        return
    row = queue.get(job)
    try:
        if row["kind"] in vault.VAULT_CASES:
            outcome = vault.run(queue, root, job, token, row)
            if outcome is not None:
                queue.finish(job, token, *outcome)
            return
        if row["input_hash"] != input_digest(root):
            raise Blocked
        workspace = Path(tempfile.mkdtemp(prefix="ledger-", dir=root / "runs"))
        try:
            (workspace / "ledger.json").write_bytes(FIXTURE)
            outcome = run_worker(queue, job, token, row["kind"], workspace)
        finally:
            remove_workspace(workspace)
        if outcome is not None:
            queue.finish(job, token, *outcome)
    except Blocked:
        queue.finish(job, token, "blocked", "input_scope_changed")
    except OSError:
        queue.finish(job, token, "failed", "workspace_or_spawn_failed")
    except KeyboardInterrupt:
        queue.cancel(job)


def main(argv=None):
    parser = DiagnosticParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    submit = commands.add_parser("submit")
    submit.add_argument("--case", default="success", choices=CASES)
    analyze = commands.add_parser("analyze", help="Queue the fixed Solidity benchmark")
    analyze.add_argument("--project", choices=["synthetic-vault"], default="synthetic-vault")
    analyze.add_argument("--control", choices=[kind.removeprefix("vault-") for kind in vault.VAULT_CASES
                                               if kind not in {"vault-package", "vault-models"}],
                         default="verify")
    analyze.add_argument("--run", action="store_true", help="Run the queued analysis immediately")
    commands.add_parser("capabilities")
    commands.add_parser("tasks")
    for action in ("resume", "status", "cancel", "report"):
        commands.add_parser(action).add_argument("job")
    args = parser.parse_args(argv)
    try:
        if hasattr(args, "job") and not re.fullmatch(r"[a-f0-9]{32}", args.job):
            raise Blocked
        if args.command == "capabilities":
            runtime = local_path(ROOT, "tools/vault-runtime")
            print(json.dumps({"project": "synthetic-vault", "runner": "Ubuntu-24.04",
                              "forge_present": (runtime / "forge").is_file(),
                              "solc_present": (runtime / "solc").is_file(),
                              "slither_present": (runtime / "slither-packages.tar.gz").is_file(),
                              "z3_model_pilot_present": (runtime / "z3").is_file(),
                              "medusa_sequence_present": (runtime / "medusa").is_file(),
                              "erc4626_runtime_present": (runtime / "openzeppelin-5.4.0.tgz").is_file(),
                              "math": "Python Fraction", "providers": "offline_only"}))
            return 0
        runs = local_path(ROOT, "runs")
        runs.mkdir(exist_ok=True)
        db = local_path(ROOT, "runs/queue.sqlite3")
        # Refuse preexisting linked sidecars as well as a linked database.
        local_path(ROOT, "runs/queue.sqlite3-journal")
        queue = Queue(db)
        try:
            if args.command == "submit":
                job = queue.submit(args.case, input_digest(ROOT))
            elif args.command == "analyze":
                kind = "vault-" + args.control
                job = queue.submit(kind, vault.input_digest(ROOT, kind))
                if args.run:
                    execute(queue, ROOT, job)
            elif args.command == "tasks":
                rows = queue.db.execute(
                    "SELECT id,kind,status,code,attempt FROM task ORDER BY updated DESC LIMIT 50")
                print(json.dumps([dict(row) for row in rows]))
                return 0
            else:
                job = args.job
                if args.command == "resume":
                    execute(queue, ROOT, job)
                elif args.command == "cancel":
                    queue.cancel(job)
            result = queue.report(job)
        finally:
            queue.db.close()
        print(vault.markdown(result) if args.command == "report" else json.dumps(result))
        return 4 if result.get("artifact_verified") is False else EXIT[result["status"]]
    except Blocked:
        print('{"status":"blocked","code":"invalid_scope_or_task"}')
        return 2
    except (OSError, sqlite3.Error, ValueError):
        print('{"status":"failed","code":"state_or_artifact_error"}')
        return 4


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "_worker":
        sys.exit(worker(sys.argv[2]))
    sys.exit(main())
