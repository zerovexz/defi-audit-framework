"""Reviewable manifest drafting must preserve all original source bindings."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from anchor_workspace_draft import draft
from foundation import Blocked


class AnchorWorkspaceDraftTests(unittest.TestCase):
    def test_explicit_cpi_workspace_reproduces_approved_source_bindings(self):
        workspace="fixtures/anchor-cpi-workspace"
        manifest=json.loads((ROOT/workspace/"workspace-approval.json").read_bytes())
        self.assertEqual(draft(ROOT,workspace),manifest)

    def test_glob_members_require_explicit_reviewed_paths(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary)
            base=root/"fixtures/educational"
            base.mkdir(parents=True)
            (base/"Cargo.toml").write_text('[workspace]\nmembers=["programs/*"]\n',encoding="utf-8")
            (base/"Anchor.toml").write_text("[programs.localnet]\n",encoding="utf-8")
            with self.assertRaisesRegex(Blocked,"anchor_workspace_explicit_members_required"):
                draft(root,"fixtures/educational")


if __name__=="__main__":
    unittest.main()
