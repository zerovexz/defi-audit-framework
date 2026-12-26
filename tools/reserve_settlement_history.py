"""Freeze official public excerpts relevant to local settlement assurance."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from curation_batch import ROOT, checked
from package_preparation import encoded
from product_acceptance import put

BASE="research/reserve-settlement/history"
BATCH="research/executable-assurance/history-batch-04.json"
# The excerpts are the retained text. The source URLs give full public provenance.
SOURCES=(
("aave-crv-debt-2023","Aave debt repayment proposal","EVM","lending","composition-accounting",
 "operator_governance_record","https://governance-v2.aave.com/governance/proposal/146/",
 "the excessive debt must be repaid in CRV",
 "Track residual debt in its settlement denomination.",
 "Governance records report an approved debt repayment. They do not establish independent custody or market prices.",
 "Compare residual principal and approved recovery in one declared asset."),
("dydx-yfi-reserve-2023","dYdX insurance fund postmortem","dYdX v3","derivatives","composition-accounting",
 "operator_postmortem","https://dydx.exchange/blog/sushi-yfi-incident",
 "use an insurance fund as the first line of defense",
 "Measure the capped insurance allocation and preserve residual liabilities.",
 "The cited architecture describes a possible insurance policy. Other resolution mechanisms need separate observations.",
 "Check liquidation settlement at a funded boundary and with partial reserve coverage."),
("circle-reserve-availability-2023","Circle reserve availability statement","banking and token settlement","stablecoin","redemption-eligibility",
 "operator_statement","https://www.circle.com/pressroom/3-3-billion-of-usdc-reserve-risk-removed-dollar-de-peg-closes",
 "will be fully available when U.S. banks open tomorrow morning",
 "Distinguish reserve backing from liquidity available at redemption time.",
 "This is an issuer statement about availability. Independent cash timing and redemption proof are separate.",
 "Observe the liquid reserve and fulfilled claims under a scheduled local withdrawal budget."),
("llamalend-crv-recovery-2025","LlamaLend market recovery proposal","EVM","lending","stress-liquidity-solvency",
 "operator_governance_record","https://gov.curve.finance/t/crv-long-llamalend-market-recovery/11062/1",
 "they got a bad debt and cannot withdraw their positions",
 "Track how residual liabilities and liquid balances affect withdrawals.",
 "The text attributes a market-specific effect to a recovery proposal. Implementation and outcome require separate evidence.",
 "Compare residual debt and successful or blocked withdrawals at the modeled liquidity floor."),
("aave-v4-liquidation-design","Aave V4 liquidation description","EVM","lending","collateral-transition-health",
 "operator_technical_reference","https://governance.aave.com/t/overview-of-aave-v4-s-liquidation-engine/23531",
 "to a specific level called the Target Health Factor",
 "Measure eligibility and the stated post-liquidation amount rule independently.",
 "Protocol design context, not an incident classification. Our local full-close policy uses a different rule.",
 "Record debt and collateral before and after the allowed settlement and compare with its exact rule."),
("sky-mcd-auction-design","Sky collateral auction design","EVM","stablecoin","composition-accounting",
 "operator_technical_reference","https://makerdao.com/whitepaper/",
 "the deficit is converted into Protocol debt",
 "Separate amounts recovered from residual protocol debt.",
 "Architecture context, not a reconstruction of any historical auction.",
 "Reconcile proceeds, retained reserves, borrower surplus and residual liabilities."),
)


def write(path, data):
    raw=data if isinstance(data,bytes) else encoded(data)
    put(ROOT/path,raw)
    return {"path":path,"sha256":sha256(raw).hexdigest()}


def build():
    sources=[]
    decisions=[]
    for incident,title,environment,category,key,attribution,url,quote,guarantee,assumption,regression in SOURCES:
        ident=sha256(url.encode()).hexdigest()[:20]
        retained=write(f"research/advanced-program/primary/{ident}.txt", (quote+"\n").encode())
        source={"id":ident,"status":"retained","url":url,"final_url":url,"text":retained,
                "retention":"short_verified_excerpt","attribution":attribution}
        decision={"source":ident,"incident":incident,"title":title,"environment":environment,
                  "category":category,"requirement":"LOCAL-"+key,"line":1,"quote":quote,
                  "guarantee":guarantee,"assumption":assumption,"regression":regression,"status":"accept_defensive_context"}
        checked(decision,source)
        sources.append(source)
        decisions.append(decision)
    selection=write(f"{BASE}/source-selection.json",{"schema":1,"sources":sources})
    held=(
        {"source":"https://www.circle.com/blog/march-15-update-on-usdc-operations",
         "reason":"The original article redirects to a generic USDC page. Its earlier summary supplies no retained exact context."},
        {"source":"https://www.theblock.co/news/defi/2023-11-18-dydxs-insurance-fund-lost-9-million-as-a-result-of-targeted-attack-ceo-263632",
         "reason":"Secondary reporting about the same dYdX event. Keep the approved operator report as the contextual anchor."},
        {"source":"https://andytudhope.github.io/community/governance/governance-and-risk-meetings/summaries/episode-77/",
         "reason":"An archived meeting summary does not independently settle auction quantities or deployment assumptions."},
    )
    write(f"{BASE}/review-dispositions.json",{"schema":1,"screened":len(sources)+len(held),"accepted":len(sources),
          "distinct_incident_contexts":4,"architecture_references":2,"separate_reviewer":False,"held":held,
          "archive_identity_validated":False,"execution_credit":0})
    return write(BATCH,{"schema":1,"source_selection":selection,
        "review":"Exact excerpts reviewed against operator pages and retained in short form. Four incident contexts and two architecture references. Current coding model conducted this review. Execution credit and archive identity confirmation are excluded.",
        "decisions":decisions})


if __name__=="__main__":
    print(json.dumps(build(),sort_keys=True))
