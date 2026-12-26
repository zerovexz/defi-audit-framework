"""Missing approvals and unexercised checks remain distinct from financial violations."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from foundation import Blocked
from scenario_audit import assess


class ScenarioAuditTests(unittest.TestCase):
    def setUp(self):
        self.row={"requirement":"composition-accounting","scope":"Reviewed sample.","roles":{"opening":["one"],"closing":["two"]}}
        self.contract={"schema":1,"assertion_plan":{},"obligations":{"trial":self.row}}
        self.plan={"checks":[{"id":"one","purpose":"assessment","requirement":"composition-accounting"}]}
        self.runtime={"obligations":{"trial":{"roles":{"opening":{"checks":{"one":"satisfied"}}}}}}

    def test_missing_assertion_status(self):
        found=assess(self.contract,self.plan,self.runtime)["trial"]
        self.assertEqual(found["verdict"],"insufficient_evidence")
        self.assertEqual(found["roles"]["closing"]["checks"],{"two":"unplanned"})

    def test_present_assertion_omitted_from_runtime_profile(self):
        self.plan["checks"].append(dict(self.plan["checks"][0],id="two"))
        found=assess(self.contract,self.plan,self.runtime)["trial"]
        self.assertEqual(found["verdict"],"insufficient_evidence")
        self.assertEqual(found["roles"]["closing"]["checks"],{"two":"unreviewed_runtime_role"})

    def test_recorder_control_cannot_take_place_of_required_assertion(self):
        self.plan["checks"].append(dict(self.plan["checks"][0],id="two",purpose="recorder_control"))
        with self.assertRaisesRegex(Blocked,"scenario_review_wrong_check_scope"):
            assess(self.contract,self.plan,self.runtime)

    def test_measured_violation_takes_precedence_over_unplanned_role(self):
        self.runtime["obligations"]["trial"]["roles"]["opening"]["checks"]["one"]="violated"
        self.assertEqual(assess(self.contract,self.plan,self.runtime)["trial"]["verdict"],"violated")


if __name__=="__main__":
    unittest.main()
