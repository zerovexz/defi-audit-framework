"""A false guard requires a recorded complementary witness before it can establish scope."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from foundation import Blocked
from scenario_disposition import disposition


class ScenarioDispositionTests(unittest.TestCase):
    def setUp(self):
        target={"fact":"liability"}
        self.witness={"id":"zero","when":None,"purpose":"assessment","package":"pkg","requirement":"credit",
                      "assert":{"relation":"equal","left":target,"right":{"unit":"cash","value":0}}}
        self.check={"id":"scope","when":{"relation":"at_most","left":{"unit":"cash","value":1},"right":target},
                    "package":"pkg","requirement":"credit"}
        self.audit={"obligations":{
            "only-active":{"verdict":"insufficient_evidence","roles":{"active":{"checks":{"scope":"not_applicable"}}}},
            "zero-witness":{"verdict":"satisfied","roles":{"control":{"checks":{"zero":"satisfied"}}}},
        }}
        self.policy={"schema":1,"assertion_plan":{},"zero_witnesses":{"only-active":"zero"}}
        self.plan={"checks":[self.witness,self.check]}

    def test_inapplicable_requires_false_guard_and_complementary_measurement(self):
        self.assertEqual(disposition(self.audit,self.plan,self.policy)["only-active"]["verdict"],"inapplicable")
        del self.audit["obligations"]["zero-witness"]
        self.assertEqual(disposition(self.audit,self.plan,self.policy)["only-active"]["verdict"],"incomplete")

    def test_different_fact_cannot_discharge_scope(self):
        self.check["when"]["right"]={"fact":"other"}
        with self.assertRaisesRegex(Blocked,"scenario_disposition_guard_mismatch"):
            disposition(self.audit,self.plan,self.policy)

    def test_incomplete_check_does_not_inherit_inapplicable_status(self):
        self.audit["obligations"]["only-active"]["roles"]["active"]["checks"]["scope"]="incomplete"
        self.assertEqual(disposition(self.audit,self.plan,self.policy)["only-active"]["verdict"],"incomplete")


if __name__=="__main__":
    unittest.main()
