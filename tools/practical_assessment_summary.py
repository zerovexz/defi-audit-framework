"""Produce one assessment record spanning the primary and transfer cohorts."""
from collections import Counter
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import practical_assessment_study as study
import assessment_portfolio as portfolio
import systematic_coverage

ROOT=study.ROOT
BASE=study.BASE


def summary(primary,transfer):
    cohorts={}
    sampled={}
    unresolved={}
    role_count=Counter()
    for name,pin in (("primary",primary),("transfer",transfer)):
        path=f"evaluation/portfolios/practical-{name}.json"
        result=portfolio.assess(ROOT,path,pin)
        cohorts[name]=result
        for key,row in result["packages"].items():
            sampled[key]=study.read(f"{BASE}/{key}.json")
            if sampled[key]["assessment"]!=row["assessment"]:
                raise study.Blocked("practical_receipt_scope_changed")
            for obligation in row["obligations"].values():
                role_count[obligation["verdict"]]+=1
                rid=obligation["requirement"]
                if obligation["verdict"] in {"unsupported","incomplete"}:
                    unresolved.setdefault(rid,[]).append({"package":key,"scope":obligation["scope"],
                                                          "status":obligation["verdict"]})
    matrix=systematic_coverage.make(ROOT,needs_runtime=True,summary=False)
    all_gaps={}
    for row in matrix["records"]:
        all_gaps.setdefault(row["runtime_status"],[]).append(row["id"])
    return {"schema":1,"cohorts":cohorts,"package_preparation":sampled,
            "role_counts":dict(role_count),"portfolio_boundaries":unresolved,
            "register_without_recorded_bounded_runtime":all_gaps,
            "scope":"No claim that requirements absent from these portfolios are globally inapplicable.",
            "live_ai":"pending","network":False}


if __name__=="__main__":
    print(json.dumps(summary(*sys.argv[1:]),sort_keys=True))
