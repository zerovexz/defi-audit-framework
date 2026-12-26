"""Snapshot and validate selected local Solidity assessments without provider state."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import tempfile
from zipfile import BadZipFile, ZIP_STORED, ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assessment
from foundation import Blocked, DiagnosticParser, ROOT, bounded_read, local_path
from package_gate import relative_path, unique_fields
from phase2 import Queue, TERMINAL, transaction


JOB = re.compile(r"[a-f0-9]{32}")
PIN = re.compile(r"[a-f0-9]{64}")
NAME = re.compile(r"[a-z][a-z0-9-]{0,39}")
PACKAGE = re.compile(r"assessments/[a-z][a-z0-9-]{0,39}")
TASK_FIELDS = ("id", "kind", "input_hash", "status", "code", "attempt", "lease", "owner",
               "updated", "evidence", "evidence_hash")
EVENT_FIELDS = ("status", "code", "attempt", "time")
FILE_LIMIT = 4 * 1024 * 1024
ARCHIVE_LIMIT = 48 * 1024 * 1024
MAX_JOBS = 12


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def json_data(value):
    return json.loads(value, object_pairs_hook=unique_fields)


def project_paths(scope):
    name, source = scope["project"], scope["source"]
    if (scope["type"] != "admitted_package" or scope["network"] is not False
            or not NAME.fullmatch(name) or not PACKAGE.fullmatch(source)):
        raise Blocked("unsupported_backup_scope")
    paths = {f"projects/local/{name}.json": None, f"{source}/assessment.json": scope["manifest_sha256"]}
    for filename, pin in scope["approved_inputs"].items():
        relative_path(filename)
        if re.search(r"(?i)(?:^|[./_-])(?:env|credentials?|secrets?|api[-_]?keys?)(?:[./_-]|$)", filename):
            raise Blocked("credential_path_excluded")
        paths[f"{source}/{filename}"] = pin
    return paths


def compliant_files(root, scope, job, report, published=None):
    files = {}
    paths = project_paths(scope)
    for name, pin in paths.items():
        data = bounded_read(local_path(root, name), FILE_LIMIT)
        if pin is not None and sha(data) != pin:
            raise Blocked("approved_input_digest_mismatch")
        files[name] = data
    if canonical(json_data(files[f"projects/local/{scope['project']}.json"])) != canonical(scope):
        raise Blocked("project_scope_changed")
    plan = json_data(files[f"{scope['source']}/assessment.json"])
    approved = {name: pin for role in ("sources", "tests", "documentation") for name, pin in plan[role].items()}
    if plan.get("schema") not in (1, 2, 3, 4) or approved != scope["approved_inputs"]:
        raise Blocked("manifest_binding_mismatch")
    name = f"runs/exports/{job}.json"
    path = local_path(root, name)
    exists = path.exists()
    if published is not None and published != exists:
        raise Blocked("published_export_missing")
    if exists:
        if report.get("artifact_verified") is not True:
            raise Blocked("unverified_export_job")
        data = bounded_read(path, FILE_LIMIT)
        saved = json_data(data)
        for key in ("id", "status", "scope", "artifact", "artifact_verified", "evidence_hash"):
            if canonical(saved[key]) != canonical(report[key]):
                raise Blocked("published_export_mismatch")
        files[name] = data
    return files, exists


def record_job(root, queue, job):
    report = assessment.report(queue, job)
    task = dict(queue.get(job))
    if task["status"] not in TERMINAL | {"pending"} or task["lease"] is not None or task["owner"] is not None:
        raise Blocked("job_not_quiescent")
    if task["kind"] != "vault-package":
        raise Blocked("unsupported_backup_scope")
    if task["status"] in TERMINAL and report.get("artifact_verified") is not True:
        raise Blocked("unverified_queue_artifact")
    if task["status"] == "pending" and (task["attempt"] or task["evidence"] or task["evidence_hash"]):
        raise Blocked("invalid_pending_job")
    if task["evidence"] is not None:
        task["evidence"] = task["evidence"].decode("utf-8")
    files, published = compliant_files(root, report["scope"], job, report)
    record = {"task": task, "scope": report["scope"], "events": report["events"], "published": published,
              "report_sha256": sha(canonical(report))}
    return record, files


def create(root, destination, job_ids):
    if (not 1 <= len(job_ids) <= MAX_JOBS or len(set(job_ids)) != len(job_ids)
            or not all(JOB.fullmatch(job) for job in job_ids)):
        raise Blocked("invalid_job_selection")
    records, files = [], {}
    database = local_path(root, "runs/queue.sqlite3")
    if not database.is_file():
        raise Blocked("source_queue_missing")
    queue = Queue(database)
    with closing(queue.db):
        queue.db.execute("BEGIN")
        for job in sorted(job_ids):
            record, included = record_job(root, queue, job)
            records.append(record)
            for name, data in included.items():
                if name in files and files[name] != data:
                    raise Blocked("snapshot_inputs_changed")
                files[name] = data
    packet = canonical({"schema": 1, "queue_schema": 1, "jobs": records,
                        "files": {name: sha(data) for name, data in files.items()}})
    if len(packet) > ARCHIVE_LIMIT // 2 or len(packet) + sum(map(len, files.values())) > ARCHIVE_LIMIT - 65536:
        raise Blocked("snapshot_size_limit")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".backup-", dir=destination.parent) as temp:
        candidate = Path(temp, "snapshot.zip")
        with ZipFile(candidate, "x", ZIP_STORED) as archive:
            archive.writestr("snapshot.json", packet)
            for name, data in sorted(files.items()):
                archive.writestr("data/" + name, data)
        data = bounded_read(candidate, ARCHIVE_LIMIT)
        with candidate.open("r+b") as handle:
            os.fsync(handle.fileno())
        os.link(candidate, destination)
    return {"status": "created", "snapshot_sha256": sha(data), "jobs": len(records), "files": len(files)}


def read_archive(path, expected_pin):
    from io import BytesIO

    data = bounded_read(path, ARCHIVE_LIMIT)
    if not PIN.fullmatch(expected_pin) or sha(data) != expected_pin:
        raise Blocked("snapshot_digest_mismatch")
    with ZipFile(BytesIO(data), "r") as archive:
        entries = archive.infolist()
        names = {entry.filename for entry in entries}
        if (len(entries) != len(names) or "snapshot.json" not in names or len(entries) > 540
                or any(entry.compress_type != ZIP_STORED or entry.is_dir() for entry in entries)
                or sum(entry.file_size for entry in entries) > ARCHIVE_LIMIT):
            raise Blocked("invalid_archive_entries")
        packet = json_data(archive.read("snapshot.json"))
        if (type(packet) is not dict or set(packet) != {"schema", "queue_schema", "jobs", "files"}
                or type(packet["schema"]) is not int or packet["schema"] != 1
                or type(packet["queue_schema"]) is not int or packet["queue_schema"] != 1):
            raise Blocked("incompatible_snapshot_version")
        jobs = packet["jobs"]
        ids = set()
        expected = set()
        if type(jobs) is not list or not 1 <= len(jobs) <= MAX_JOBS:
            raise Blocked("invalid_job_selection")
        for record in jobs:
            job = record["task"]["id"]
            if not JOB.fullmatch(job) or job in ids or type(record["published"]) is not bool:
                raise Blocked("invalid_job_selection")
            ids.add(job)
            expected.update(project_paths(record["scope"]))
            if record["published"]:
                expected.add(f"runs/exports/{job}.json")
        if expected != set(packet["files"]) or names != {"snapshot.json"} | {"data/" + name for name in expected}:
            raise Blocked("snapshot_file_set_mismatch")
        files = {}
        for name in expected:
            item = archive.getinfo("data/" + name)
            if item.file_size > FILE_LIMIT:
                raise Blocked("snapshot_size_limit")
            content = archive.read(item)
            if sha(content) != packet["files"][name]:
                raise Blocked("snapshot_file_digest_mismatch")
            files[name] = content
    return jobs, files


def restore(source, pin, destination):
    jobs, files = read_archive(source, pin)
    destination.parent.mkdir(parents=True, exist_ok=True)
    lock = destination.with_name(destination.name + ".restore-lock")
    lock.mkdir()
    try:
        if destination.exists():
            raise Blocked("restore_destination_exists")
        with tempfile.TemporaryDirectory(prefix=".restore-", dir=destination.parent) as temp:
            stage = Path(temp, "state")
            for name, data in files.items():
                path = local_path(stage, name)
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("xb") as handle:
                    handle.write(data)
                    handle.flush()
                    os.fsync(handle.fileno())
            (stage / "runs").mkdir(exist_ok=True)
            queue = Queue(local_path(stage, "runs/queue.sqlite3"))
            results = []
            with closing(queue.db):
                with transaction(queue.db):
                    for record in jobs:
                        task = record["task"]
                        job = task["id"]
                        values = [task[field] for field in TASK_FIELDS]
                        evidence_index = TASK_FIELDS.index("evidence")
                        if values[evidence_index] is not None:
                            values[evidence_index] = values[evidence_index].encode("utf-8")
                        queue.db.execute("INSERT INTO task VALUES (?,?,?,?,?,?,?,?,?,?,?)", values)
                        assessment.attach_scope(queue, job, record["scope"])
                        for event in record["events"]:
                            queue.event(job, *(event[field] for field in EVENT_FIELDS))
                if (queue.db.execute("PRAGMA integrity_check").fetchone()[0] != "ok"
                        or queue.db.execute("PRAGMA foreign_key_check").fetchone() is not None):
                    raise Blocked("restored_database_invalid")
                for record in jobs:
                    task = record["task"]
                    actual, _ = record_job(stage, queue, task["id"])
                    if canonical(actual) != canonical(record):
                        raise Blocked("restored_report_mismatch")
                    results.append({"job": task["id"], "status": task["status"], "published": record["published"],
                                    "evidence_hash": task["evidence_hash"], "report_sha256": record["report_sha256"]})
            stage.rename(destination)
    finally:
        lock.rmdir()
    return {"status": "restored", "jobs": results, "files": len(files)}


def main():
    parser = DiagnosticParser(description=__doc__)
    parser.add_argument("mode", choices=("create", "restore"))
    parser.add_argument("name")
    parser.add_argument("--job", action="append", default=[])
    parser.add_argument("--sha256")
    parser.add_argument("--destination")
    options = parser.parse_args()
    try:
        if not NAME.fullmatch(options.name):
            raise Blocked("invalid_snapshot_name")
        path = local_path(ROOT, f"runs/backups/{options.name}.zip")
        if options.mode == "create" and not options.sha256 and not options.destination:
            result = create(ROOT, path, options.job)
        elif (options.mode == "restore" and not options.job and options.sha256
              and options.destination and NAME.fullmatch(options.destination)):
            target = local_path(ROOT, f"runs/restores/{options.destination}")
            result = restore(path, options.sha256, target)
        else:
            raise Blocked("invalid_snapshot_options")
        print(json.dumps(result, sort_keys=True))
        return 0
    except Blocked as error:
        print(json.dumps({"status": "blocked", "code": str(error) or "snapshot_inputs_blocked"}))
    except (OSError, sqlite3.Error, BadZipFile, AttributeError, KeyError, TypeError, ValueError, RecursionError):
        print('{"status":"blocked","code":"snapshot_unavailable_or_invalid"}')
    return 2


if __name__ == "__main__":
    sys.exit(main())
