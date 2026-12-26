"""Audit receipts, scope and interrupted workflow recovery remain fail-closed."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import assessment_workflow
import auditor_session as audit
from foundation import Blocked
from phase2 import Queue


class AuditorSessionTests(unittest.TestCase):
    def setUp(self):
        temporary=tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root=Path(temporary.name)
        (self.root/"assessments/control").mkdir(parents=True)
        self.scope="specifications/audits/control.json"
        self.pin=self.input(self.scope,{"schema":1,"id":"control","source":"assessments/control",
             "authorization":"Approved synthetic control.","limits":["Fixed approved local input."],
             "documentation":[],"supplements":[]})

    def input(self,path,value):
        target=self.root/path
        target.parent.mkdir(parents=True,exist_ok=True)
        raw=json.dumps(value).encode()
        target.write_bytes(raw)
        return sha256(raw).hexdigest()

    def test_scope_and_recipe_cannot_change_after_authorization(self):
        audit.start(self.root,self.scope,self.pin)
        path="specifications/preparations/wrong.json"
        pin=self.input(path,{"source":"assessments/unapproved"})
        with patch("integrated_assessment.preview",side_effect=AssertionError("foreign source inspected")):
            with self.assertRaisesRegex(Blocked,"audit_recipe_outside_scope"):
                audit.plan(self.root,"control",path,pin)
        self.input(self.scope,{"source":"assessments/changed"})
        with self.assertRaisesRegex(Blocked,"audit_bound_input_changed"):
            audit.status(self.root,"control")

    def test_receipt_publication_is_idempotent_and_preserves_original(self):
        first=audit.start(self.root,self.scope,self.pin)
        self.assertEqual(audit.start(self.root,self.scope,self.pin),first)
        with self.assertRaisesRegex(Blocked,"audit_immutable_receipt_differs"):
            audit.publish(self.root,first["receipt"]["path"],{"replacement":True})
        self.assertEqual(audit.start(self.root,self.scope,self.pin),first)

    def test_workflow_can_rejoin_a_committed_identity_after_interruption(self):
        name="a"*32
        plan={"packages":{},"path":"scope.json","sha256":"1"*64}
        with closing(Queue(self.root/"queue.sqlite3").db) as database:
            class ExistingQueue:
                db=database
            queue=ExistingQueue()
            with patch("workflow_plan.read",return_value=plan):
                self.assertEqual(assessment_workflow.start(self.root,queue,plan["path"],plan["sha256"],None,
                                                          identity=name),name)
                self.assertEqual(assessment_workflow.start(self.root,queue,plan["path"],plan["sha256"],None,
                                                          identity=name),name)
                with self.assertRaisesRegex(Blocked,"workflow_approval_identity_changed"):
                    assessment_workflow.start(self.root,queue,plan["path"],"2"*64,None,identity=name)
            self.assertEqual(database.execute("SELECT COUNT(*) FROM product_workflow").fetchone()[0],1)
