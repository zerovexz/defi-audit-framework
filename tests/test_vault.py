"""Opt-in local WSL acceptance tests for the pinned synthetic vault."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from phase2 import Queue, execute
import vault


@unittest.skipUnless("--wsl" in sys.argv, "use --wsl to run the local Ubuntu controls")
class VaultAcceptance(unittest.TestCase):
    def setUp(self):
        (ROOT / "runs").mkdir(exist_ok=True)
        directory = tempfile.TemporaryDirectory(dir=ROOT / "runs", prefix="vault-acceptance-")
        self.addCleanup(directory.cleanup)
        self.database = Path(directory.name, "acceptance.sqlite3")
        self.queue = Queue(self.database)
        self.addCleanup(self.queue.db.close)
        self.digest = vault.input_digest(ROOT)

    def run_control(self, kind):
        job = self.queue.submit("vault-" + kind, self.digest)
        execute(self.queue, ROOT, job)
        report = self.queue.report(job)
        self.assertTrue(report["artifact_verified"])
        return report

    def groups(self):
        wsl = Path(os.environ["SystemRoot"], "System32", "wsl.exe")
        command = """for f in /sys/fs/cgroup/defi-vault-*; do
          if [ -d "$f" ]; then printf '%s\n' "$f"; fi
        done"""
        output = subprocess.check_output([str(wsl), "-d", "Ubuntu-24.04", "-u", "root",
                                          "--exec", "/bin/sh", "-c", command], timeout=6)
        return set(output.decode().splitlines())

    def wait_groups(self, before, present):
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            if bool(self.groups() - before) == present:
                return
            time.sleep(0.1)
        self.fail("worker cgroup did not reach expected lifecycle state")

    def spawn(self, job):
        code = ("import sys;from pathlib import Path;sys.path.insert(0,sys.argv[1]);"
                "from phase2 import Queue,execute;execute(Queue(sys.argv[2]),Path(sys.argv[3]),sys.argv[4])")
        return subprocess.Popen([sys.executable, "-I", "-S", "-B", "-c", code,
                                 str(ROOT / "src"), str(self.database), str(ROOT), job])

    def test_queue_connected_containment(self):
        before = self.groups()
        report = self.run_control("probe")
        self.assertEqual(report["code"], "containment_verified")
        checks = report["artifact"]["observation"]["containment"]
        self.assertEqual(len(checks), 7)
        self.assertTrue(all(checks.values()))
        self.wait_groups(before, False)

    def test_vault_tool_results_and_replay(self):
        observed = []
        for _ in range(2):
            report = self.run_control("verify")
            observation = report["artifact"]["observation"]
            tools = {record["tool"]: record for record in observation["tools"]}
            self.assertEqual(report["code"], "benchmark_controls_verified")
            self.assertEqual(tools["slither"]["status"], "completed")
            self.assertEqual(len(tools["forge"]["tests"]), 5)
            self.assertTrue(tools["python-fraction"]["control_expectations_met"])
            observed.append(tools["python-fraction"]["checks"])
        self.assertEqual(observed[0], observed[1])

    def test_invalid_compile_does_not_report_clean(self):
        report = self.run_control("invalid")
        self.assertEqual((report["status"], report["code"]), ("failed", "compilation_or_output_error"))
        tools = report["artifact"]["observation"]["tools"]
        self.assertEqual([tool["status"] for tool in tools], ["failed", "skipped", "skipped"])
        self.assertIn("Invalid.sol", tools[0]["stderr"] + tools[0]["stdout"])

    def test_timeout_removes_containment(self):
        before = self.groups()
        report = self.run_control("delay")
        self.assertEqual((report["status"], report["code"]), ("timed_out", "runner_wall_limit"))
        self.wait_groups(before, False)

    def test_cancellation_and_controller_crash_remove_containment(self):
        for crash in (False, True):
            with self.subTest(crash=crash):
                before = self.groups()
                job = self.queue.submit("vault-delay", self.digest)
                process = self.spawn(job)
                try:
                    self.wait_groups(before, True)
                    if crash:
                        process.kill()
                    else:
                        self.queue.cancel(job)
                    process.wait(timeout=8)
                    self.wait_groups(before, False)
                    if crash:
                        # The OS terminates the real worker. Advance the lease clock to test replay.
                        self.assertEqual(self.queue.report(job)["status"], "running")
                        current = self.queue.clock
                        try:
                            self.queue.clock = lambda: current() + vault.LEASE_SECONDS + 1
                            token = self.queue.claim(job)
                            self.assertIsNotNone(token)
                            self.assertEqual(self.queue.report(job)["attempt"], 2)
                        finally:
                            self.queue.clock = current
                        self.queue.cancel(job)
                    self.assertEqual(self.queue.report(job)["status"], "cancelled")
                finally:
                    if process.poll() is None:
                        process.kill()
                        process.wait()


if __name__ == "__main__":
    unittest.main(argv=[arg for arg in sys.argv if arg != "--wsl"])
