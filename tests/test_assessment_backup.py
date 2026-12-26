"""Check portable local recovery and fail-closed archive controls."""
from contextlib import closing
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import assessment
import assessment_backup as backup
from foundation import Blocked
from phase2 import Queue


class AssessmentBackupTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name)
        package = self.root / "assessments/credit-fixture"
        package.mkdir(parents=True)
        (package / "Book.sol").write_bytes(b"// reviewed fixture")
        sources = {"Book.sol": backup.sha(b"// reviewed fixture")}
        manifest = backup.canonical({"schema": 1, "sources": sources, "tests": {}, "documentation": {}})
        (package / "assessment.json").write_bytes(manifest)
        self.scope = {"schema": 2, "type": "admitted_package", "project": "test-credit", "network": False,
                      "source": "assessments/credit-fixture", "review": None, "approved_inputs": sources,
                      "manifest_sha256": backup.sha(manifest)}
        self.root.joinpath("projects").mkdir()
        assessment.save_project(self.root, self.scope["project"], self.scope)
        self.root.joinpath("runs").mkdir()
        self.root.joinpath("api.env").write_bytes(b"FAKE_EXAMPLE=EXAMPLE_VALUE")
        self.root.joinpath("runs/ai-spend.sqlite3").write_bytes(b"not backup material")
        self.queue = Queue(self.root / "runs/queue.sqlite3")
        self.addCleanup(self.queue.db.close)
        self.done = self.new_job()
        token = self.queue.claim(self.done)
        self.assertTrue(self.queue.finish(self.done, token, "completed", "fixture_recorded"))
        self.waiting = self.new_job()
        self.cancelled = self.new_job()
        self.queue.cancel(self.cancelled)
        path = assessment.publish_export(self.root, self.done, assessment.report(self.queue, self.done))
        path.parent.joinpath(".evidence-interrupted").write_bytes(b'{"unfinished":')
        self.original = self.root / "snapshot.zip"
        self.pin = backup.create(self.root, self.original, [self.done, self.waiting, self.cancelled])["snapshot_sha256"]

    def new_job(self):
        return self.queue.submit("vault-package", "0" * 64,
                                 on_create=lambda job: assessment.attach_scope(self.queue, job, self.scope))

    def test_restores_fresh_queue_with_same_states_and_exports(self):
        with ZipFile(self.original) as archive:
            names = archive.namelist()
        self.assertFalse(any("api.env" in name or "spend" in name or ".evidence-" in name for name in names))
        destination = self.root / "restored"
        result = backup.restore(self.original, self.pin, destination)
        self.assertEqual({row["status"] for row in result["jobs"]}, {"pending", "completed", "cancelled"})
        restored = Queue(destination / "runs/queue.sqlite3")
        with closing(restored.db):
            for job in (self.done, self.waiting, self.cancelled):
                self.assertEqual(assessment.report(restored, job), assessment.report(self.queue, job))
        relative = f"runs/exports/{self.done}.json"
        self.assertEqual((self.root / relative).read_bytes(), (destination / relative).read_bytes())

    def rewritten(self, transform):
        altered = self.root / "altered.zip"
        with ZipFile(self.original) as src, ZipFile(altered, "w") as dst:
            for name in src.namelist():
                replacement = transform(name, src.read(name))
                if replacement is not None:
                    dst.writestr(name, replacement)
        return altered, backup.sha(altered.read_bytes())

    def expect_block(self, transform, reason):
        path, pin = self.rewritten(transform)
        destination = self.root / "refused"
        with self.assertRaisesRegex(Blocked, reason):
            backup.restore(path, pin, destination)
        self.assertFalse(destination.exists())

    def test_incompatible_format_is_rejected(self):
        self.expect_block(lambda name, data: backup.canonical(dict(json.loads(data), schema=2))
                          if name == "snapshot.json" else data, "incompatible_snapshot_version")

    def test_missing_export_and_corrupted_input_are_rejected(self):
        export = f"data/runs/exports/{self.done}.json"
        self.expect_block(lambda name, data: None if name == export else data, "snapshot_file_set_mismatch")
        self.expect_block(lambda name, data: data + b"x" if name.endswith("/Book.sol") else data,
                          "snapshot_file_digest_mismatch")

    def test_queue_artifact_mismatch_and_truncated_snapshot_are_rejected(self):
        def modify(name, data):
            if name != "snapshot.json":
                return data
            doc = json.loads(data)
            row = next(item for item in doc["jobs"] if item["task"]["id"] == self.done)
            row["task"]["evidence_hash"] = "f" * 64
            return backup.canonical(doc)
        self.expect_block(modify, "unverified_queue_artifact")
        short = self.root / "truncated.zip"
        short.write_bytes(self.original.read_bytes()[:40])
        with self.assertRaisesRegex(Blocked, "snapshot_digest_mismatch"):
            backup.restore(short, self.pin, self.root / "invalid")
        self.assertFalse((self.root / "invalid").exists())

    def test_live_lease_is_excluded_and_existing_backup_is_preserved(self):
        job = self.new_job()
        self.queue.claim(job)
        with self.assertRaisesRegex(Blocked, "job_not_quiescent"):
            backup.create(self.root, self.root / "other.zip", [job])
        with self.assertRaises(FileExistsError):
            backup.create(self.root, self.original, [self.done])
        self.assertEqual(backup.sha(self.original.read_bytes()), self.pin)


if __name__ == "__main__":
    unittest.main()
