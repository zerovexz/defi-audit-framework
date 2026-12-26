import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from phase2 import LEASE_SECONDS, Queue, execute, input_digest
from providers import Broker, ProviderError, load_selected, readiness, validate


class QueueTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for name in ("fixtures", "projects"):
            shutil.copytree(ROOT / name, self.root / name)
        (self.root / "runs").mkdir()
        self.path = self.root / "runs/queue.sqlite3"
        self.wall = 100.0
        self.queue = Queue(self.path, lambda: self.wall)
        self.addCleanup(self.queue.db.close)
        self.digest = input_digest(self.root)

    def test_completed_artifact_survives_restart_without_rerun(self):
        job = self.queue.submit("success", self.digest)
        execute(self.queue, self.root, job)
        with Restart(self.path) as resumed:
            execute(resumed, self.root, job)
            report = resumed.report(job)
        self.assertEqual(report["status"], "completed")
        self.assertEqual(report["attempt"], 1)
        self.assertTrue(report["artifact_verified"])
        self.assertEqual(report["artifact"]["observation"], "balanced")

    def test_crash_recovery_and_fencing(self):
        job = self.queue.submit("success", self.digest)
        # The child commits a lease and exits without cleanup or an artifact.
        code = ("import os,sys;sys.path.insert(0,sys.argv[1]);from phase2 import Queue;"
                "q=Queue(sys.argv[2],lambda:100.0);print(q.claim(sys.argv[3]),flush=True);os._exit(99)")
        child = subprocess.run([sys.executable, "-I", "-S", "-B", "-c", code,
                                str(ROOT / "src"), str(self.path), job],
                               capture_output=True, text=True, timeout=5)
        self.assertEqual(child.returncode, 99)
        previous = child.stdout.strip()
        self.assertIsNone(self.queue.claim(job))
        self.wall += LEASE_SECONDS
        token = self.queue.claim(job)
        self.assertIsNotNone(token)
        self.assertFalse(self.queue.finish(job, previous, "completed", "stale"))
        self.assertTrue(self.queue.finish(job, token, "completed", "ledger_checked", "balanced"))
        report = self.queue.report(job)
        self.assertEqual(report["attempt"], 2)
        self.assertIn("lease_expired", [event["code"] for event in report["events"]])

    def test_expired_attempts_are_bounded(self):
        job = self.queue.submit("success", self.digest)
        for _ in range(3):
            self.assertIsNotNone(self.queue.claim(job))
            self.wall += LEASE_SECONDS
        self.assertIsNone(self.queue.claim(job))
        self.assertEqual(self.queue.report(job)["code"], "attempts_exhausted")

    def test_cancelled_lease_cannot_publish(self):
        job = self.queue.submit("success", self.digest)
        token = self.queue.claim(job)
        self.queue.cancel(job)
        self.assertFalse(self.queue.finish(job, token, "completed", "stale"))
        self.assertEqual(self.queue.report(job)["status"], "cancelled")

    def test_running_worker_stops_on_cancel(self):
        job = self.queue.submit("timeout", self.digest)
        with subprocess.Popen([sys.executable, "-I", "-S", "-B", "-c",
                               "import sys;from pathlib import Path;sys.path.insert(0,sys.argv[1]);"
                               "from phase2 import Queue,execute;execute(Queue(sys.argv[2]),Path(sys.argv[3]),sys.argv[4])",
                               str(ROOT / "src"), str(self.path), str(self.root), job]) as controller:
            deadline = time.monotonic() + 1.5
            while not list((self.root / "runs").glob("ledger-*/ledger.json")):
                self.assertLess(time.monotonic(), deadline)
                time.sleep(0.01)
            self.queue.cancel(job)
            self.assertEqual(controller.wait(timeout=1), 0)
        self.assertEqual(self.queue.report(job)["status"], "cancelled")
        self.assertEqual(list((self.root / "runs").glob("ledger-*")), [])

    def test_timeout_and_failure_are_distinct(self):
        for case, status, code in (("timeout", "timed_out", "wall_limit"),
                                   ("failure", "failed", "synthetic_worker_failed")):
            with self.subTest(case=case):
                job = self.queue.submit(case, self.digest)
                execute(self.queue, self.root, job)
                result = self.queue.report(job)
                self.assertEqual((result["status"], result["code"]), (status, code))
                self.assertTrue(result["artifact_verified"])
        self.assertEqual(list((self.root / "runs").glob("ledger-*")), [])

    def test_tampered_artifact_not_returned(self):
        job = self.queue.submit("failure", self.digest)
        execute(self.queue, self.root, job)
        self.queue.db.execute("UPDATE task SET evidence=? WHERE id=?", (b"tampered", job))
        report = self.queue.report(job)
        self.assertFalse(report["artifact_verified"])
        self.assertNotIn("artifact", report)

    def test_validly_hashed_artifact_cannot_be_reassigned_to_another_job(self):
        first = self.queue.submit("success", self.digest)
        second = self.queue.submit("success", self.digest)
        execute(self.queue, self.root, first)
        execute(self.queue, self.root, second)
        old = self.queue.get(first)
        self.queue.db.execute("UPDATE task SET evidence=?,evidence_hash=? WHERE id=?",
                              (old["evidence"], old["evidence_hash"], second))
        with Restart(self.path) as resumed:
            result = resumed.report(second)
        self.assertFalse(result["artifact_verified"])
        self.assertNotIn("artifact", result)

    def test_changed_input_requires_new_submission(self):
        job = self.queue.submit("success", self.digest)
        manifest = self.root / "projects/synthetic.json"
        manifest.write_bytes(manifest.read_bytes() + b"\n")
        execute(self.queue, self.root, job)
        self.assertEqual(self.queue.report(job)["code"], "input_scope_changed")


class Restart:
    def __init__(self, path):
        self.queue = Queue(path)

    def __enter__(self):
        return self.queue

    def __exit__(self, *_):
        self.queue.db.close()


class ProviderTests(unittest.TestCase):
    def setUp(self):
        config = json.loads((ROOT / "config/providers.json").read_bytes())
        self.primary, self.worker = config["providers"]
        for profile in (self.primary, self.worker):
            profile.update(enabled=True, model="dummy", max_requests=2, budget_micros=1)

    def test_mode_requirements_and_optional_provider_absence(self):
        profiles = validate({"schema": 1, "providers": [self.primary, self.worker]})
        report = readiness(profiles, {"OPENAI_API_KEY": "dummy"})
        self.assertEqual(report["modes"], {"deterministic": "ready", "ai_assisted": "mock_configured",
                                           "worker": "unavailable"})
        report = readiness(profiles, {"OPENAI_API_KEY": "dummy", "DEEPSEEK_API_KEY": "dummy"})
        self.assertEqual(report["modes"]["worker"], "mock_configured")

    def test_origin_and_cross_provider_slots(self):
        self.primary["endpoint"] = "https://example.org/v1"
        with self.assertRaisesRegex(ProviderError, "credential_origin_mismatch"):
            Broker(self.primary, {})
        self.primary["credential_origin"] = "https://example.org"
        broker = Broker(self.primary, {"DEEPSEEK_API_KEY": "dummy"})
        with self.assertRaisesRegex(ProviderError, "missing_credential"):
            broker.review_fixture("DEEPSEEK_API_KEY")

    def test_shared_budget_across_two_authorized_slots(self):
        self.primary["credential_names"].append("PRIMARY_SECOND_KEY")
        broker = Broker(self.primary, {"OPENAI_API_KEY": "first", "PRIMARY_SECOND_KEY": "second"})
        broker.review_fixture("OPENAI_API_KEY")
        with self.assertRaisesRegex(ProviderError, "budget_exhausted"):
            broker.review_fixture("PRIMARY_SECOND_KEY")

    def test_auth_failure_does_not_retry_or_rotate(self):
        broker = Broker(self.primary, {"OPENAI_API_KEY": "dummy"})
        with self.assertRaisesRegex(ProviderError, "provider_auth_or_quota"):
            broker.review_fixture("OPENAI_API_KEY", "unauthorized")
        with self.assertRaisesRegex(ProviderError, "provider_stopped"):
            broker.review_fixture("OPENAI_API_KEY")
        self.assertEqual(broker.requests, 1)

    def test_dummy_loader_and_echo_redaction(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "dummy.env")
            path.write_text('OPENAI_API_KEY="secret-canary"\nUNRELATED_KEY=unrelated\n', encoding="utf-8")
            secrets = load_selected(path, ["OPENAI_API_KEY"])
        self.assertEqual(set(secrets), {"OPENAI_API_KEY"})
        broker = Broker(self.primary, secrets)
        with self.assertRaisesRegex(ProviderError, "^invalid_response$"):
            broker.review_fixture("OPENAI_API_KEY", "echo")
        self.assertNotIn("secret-canary", json.dumps(readiness([self.primary], secrets)))


if __name__ == "__main__":
    unittest.main()
