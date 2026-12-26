"""Portfolio roles preserve missing, unsupported and contradicted observations."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import assessment_portfolio as portfolio
from foundation import Blocked


class AssessmentPortfolioTests(unittest.TestCase):
    def setUp(self):
        self.plan={"checks":[{"id":"measured","purpose":"assessment","requirement":"token-delivery"}]}
        self.typed={"checks":[{"id":"measured","purpose":"assessment","package":"pkg","status":"satisfied"}]}

    def evaluate(self, checks, kind="typed", requirement="token-delivery"):
        roles={"ordinary-transfer":{"kind":kind,"scope":"Closed local token ledger.",
                                    "requirement":requirement,"checks":checks}}
        return portfolio.roles(roles,self.plan,self.typed,{"token-delivery","role-policy"})["ordinary-transfer"]

    def test_partial_role_stays_incomplete(self):
        result=self.evaluate(["measured","external-witness"])
        self.assertEqual(result["verdict"],"incomplete")
        self.assertEqual(result["checks"]["external-witness"],"unplanned")

    def test_contradiction_remains_visible_with_an_unplanned_role(self):
        self.typed["checks"][0]["status"]="violated"
        self.assertEqual(self.evaluate(["measured","external-witness"])["verdict"],"discrepancy")

    def test_recorder_failure_invalidates_typed_and_full_state_scope(self):
        self.typed["checks"].append({"id":"control","purpose":"recorder_control","package":"pkg","status":"violated"})
        self.assertEqual(self.evaluate(["measured"])["verdict"],"incomplete")
        self.assertEqual(portfolio.trace(None,None,None,None,self.typed)["verdict"],"incomplete")

    def test_existing_check_cannot_be_reassigned_to_another_requirement(self):
        with self.assertRaisesRegex(Blocked,"portfolio_wrong_obligation_check_binding"):
            self.evaluate(["measured"],requirement="role-policy")

    def test_explicit_unsupported_scope_is_structurally_distinct(self):
        self.assertEqual(self.evaluate([],kind="unsupported")["verdict"],"unsupported")
