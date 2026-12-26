import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import unittest

root = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("foundation", root / "src/foundation.py")
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)


class FoundationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for name in ("projects/synthetic.json", "fixtures/ledger.json"):
            dest = self.root / name
            dest.parent.mkdir()
            shutil.copyfile(root / name, dest)

    def test_account_free_success(self):
        record = app.diagnostic(self.root, "success")
        self.assertEqual((record["status"], record["matches"], record["provider_calls"]),
                         ("completed", True, 0))

    def test_failure_retained(self):
        self.assertEqual(app.diagnostic(self.root, "failure")["status"], "tool_error")

    def test_command_denied(self):
        self.assertEqual(app.diagnostic(self.root, "../api.env")["status"], "blocked")

    def test_private_path_denied(self):
        p = self.root / "projects/synthetic.json"
        m = json.loads(p.read_bytes())
        m["source"] = "../api.env"
        p.write_text(json.dumps(m))
        self.assertEqual(app.diagnostic(self.root, "success")["status"], "blocked")

    def test_source_revision_and_diagnostic_redaction(self):
        (self.root / "fixtures/ledger.json").write_bytes(b"SECRET_CANARY")
        record = app.diagnostic(self.root, "success")
        self.assertEqual(record["status"], "blocked")
        self.assertNotIn("SECRET_CANARY", json.dumps(record))

    def test_missing_manifest(self):
        (self.root / "projects/synthetic.json").unlink()
        self.assertEqual(app.diagnostic(self.root, "success")["status"], "blocked")

    def test_path_escape(self):
        for path in ("../api.env", "C:/Windows", "/absolute"):
            with self.subTest(path=path), self.assertRaises(app.Blocked):
                app.local_path(self.root, path)


if __name__ == "__main__":
    unittest.main()
