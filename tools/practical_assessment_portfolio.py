"""Bind the pre-reviewed obligation map to actual primary and transfer-run receipts."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import practical_assessment_study as study

ROOT=study.ROOT
BASE=study.BASE
RULES=f"{BASE}/reviewed-obligations.json"
PRIMARY=("lending","weighted","perpetual","vyper","waterfall")
TRANSFER=("native","redemption")


def role(kind,requirement,scope,*checks):
    return {"kind":kind,"requirement":requirement,"scope":scope,"checks":list(checks)}


def rules():
    return {
        "lending":{
            "collateral-boundary":role("typed","collateral-transition-health","First debt and pledged ceiling under the approved local clock.",
                                      "first-loan","first-limit","pledged-loan-bound"),
            "stale-repayment":role("typed","collateral-transition-health","Debt and reserve after a repayment with an expired quote.",
                                    "stale-repayment-first-debt","stale-repayment-reserve"),
            "illustrative-budget":role("typed","collateral-transition-health","Independent 50-unit negative control for the observed 60-unit debt.",
                                        "observed-budget-fifty"),
            "external-custody":role("typed","token-delivery","Independent custodian observation would be required.",
                                     "external-custodian-observation"),
        },
        "weighted":{
            "weighted-trace":role("trace","composition-accounting","Complete finite trace of approved reserve, share and fee-accounting transitions."),
            "token-delivery":role("unsupported","token-delivery","The weighted book uses internal wallet slots without token transfers."),
            "oracle-prices":role("unsupported","oracle-source-validation","No external price source is admitted in the weighted interface."),
        },
        "perpetual":{
            "margin-trace":role("trace","composition-accounting","Pinned finite source trace with margin, liabilities and internal funding state."),
            "keeper-credit":role("typed","signed-accounting","A positive keeper credit and separately attributed beneficiary witness are required.",
                                 "positive-keeper-credit","keeper-beneficiary-witness"),
            "external-mark":role("unsupported","oracle-source-validation","The margin model consumes a synthetic mark without market provenance."),
        },
        "vyper":{
            "funded-payment":role("typed","vyper-component-settlement","Settlement and component balances after the retained funded retry.",
                                  "row-12","row-13","row-14","row-15","closed-conservation"),
            "deferred-payment":role("typed","vyper-component-settlement","Underfunded payment preserves cash and the queued liability.",
                                    "row-08","row-09","row-10","row-11"),
            "multi-asset-custody":role("unsupported","token-delivery","Admitted Vyper profile models fixed custody units and types."),
        },
        "waterfall":{
            "rounded-entitlement":role("typed","composition-accounting","Four-quantity regular-case allocation and residual.",
                                       "regular-share-a","regular-share-b","regular-share-c","regular-residual"),
            "insufficient-collateral":role("typed","composition-accounting","Cash coverage, unpaid debt and surplus in the separately labeled shortfall case.",
                                          "shortfall-covered","shortfall-unpaid","shortfall-surplus","shortfall-debt-reconciles"),
            "external-borrower":role("typed","temporary-liquidity-close","Prefer confirmation from an actual borrower receipt for round-trip settlement.",
                                     "borrower-return-receipt"),
        },
        "native":{
            "native-payout":role("typed","native-admitted-schema-compatibility","All three accounts and the committed payout decision.",
                                "reserve-payout-committed","reserve-payout-account-0","reserve-payout-account-1","reserve-payout-account-2"),
            "native-rollback":role("typed","native-admitted-schema-compatibility","All accounts after a rejected prefix in the admitted native batch.",
                                  "rejected-prefix-committed","rejected-prefix-account-0","rejected-prefix-account-1","rejected-prefix-account-2"),
            "custom-native-source":role("unsupported","native-admitted-schema-compatibility","The route admits input data and its fixed processor; arbitrary native packages require a separately qualified harness."),
        },
        "redemption":{
            "claim-payout":role("typed","redemption-eligibility","Observed actual client cash after the first ordinary par redemption.",
                               "first-redeemed"),
            "liability-retirement":role("typed","collateral-transition-health","Observed first- and second-position debt retirement under the supplied mark.",
                                       "first-debt","second-debt"),
            "whole-trace":role("trace","composition-accounting","Replay of the existing authored underpayment control."),
            "production-custody":role("unsupported","token-delivery","No external token or custodian participates in this fixture."),
        },
    }


def freeze():
    return study.app.immutable(ROOT,RULES,{"schema":1,"obligations":rules(),
        "basis":"Current evidence review of retained author-isolated expectations and explicit required observations before fresh runtime. No independent external reviewer for this review."})


def manifest(cohort, cases, pin):
    if study.app.pin(ROOT,RULES)["sha256"] != pin:
        raise study.Blocked("practical_reviewed_obligations_changed")
    declarations=study.read(RULES)["obligations"]
    package_rows={}
    for case in cases:
        row=study.read(f"{BASE}/{case}.json")
        approval_path=row["assessment"]["path"].removesuffix("/result.json")+"/approval.json"
        package_rows[case]={"assessment":row["assessment"],"approval":study.app.pin(ROOT,approval_path),
                            "obligations":declarations[case]}
    return study.app.immutable(ROOT,f"evaluation/portfolios/practical-{cohort}.json",
        {"schema":1,"description":"Explicitly reviewed local educational scope.","packages":package_rows})


if __name__=="__main__":
    if sys.argv[1:]==["freeze"]:
        print(json.dumps(freeze(),sort_keys=True))
    else:
        pin,=sys.argv[1:]
        print(json.dumps([manifest("primary",PRIMARY,pin),manifest("transfer",TRANSFER,pin)],sort_keys=True))
