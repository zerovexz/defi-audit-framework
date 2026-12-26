"""Link existing source-attributed context to unresolved portfolio questions."""
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"src"),str(ROOT/"tools")]
import assessment_portfolio as portfolio
import systematic_coverage as coverage
from history_review_intake import intake


def inventory(primary_pin,transfer_pin):
    dossiers=[portfolio.assess(ROOT,f"evaluation/portfolios/practical-{name}.json",pin)
              for name,pin in (("primary",primary_pin),("transfer",transfer_pin))]
    requested={}
    for dossier in dossiers:
        for case,report in dossier["packages"].items():
            for key,role in report["obligations"].items():
                if role["verdict"] in {"incomplete","unsupported"}:
                    rid="LOCAL-"+role["requirement"]
                    requested.setdefault(rid,[]).append({"package":case,"obligation":key,"status":role["verdict"]})
    registered={row["id"] for row in coverage.document(ROOT,coverage.REGISTER)["records"]}
    for path in (coverage.EXTENSIONS,coverage.ADDITIONAL_EXTENSIONS):
        registered.update(row["id"] for row in coverage.document(ROOT,path)["records"])
    overview, index=coverage.historical(ROOT,registered)
    queue=intake(ROOT)
    links=[]
    for req,questions in sorted(requested.items()):
        admitted=[{"record":row["record"],"title":row["title"],"sources":row["sources"],
                   "attribution":row["attribution"]} for row in index.get(req,[])]
        leads=[row["id"] for row in queue["candidates"] if req in row["possible_requirement_ids"]]
        links.append({"requirement":req,"questions":questions,"source_context":admitted,
                      "metadata_leads":len(leads),"sample_leads":leads[:8],"execution_credit":0})
    return {"schema":1,"links":links,"verified_history_records":overview["reviewed_source_records"],
            "pending_metadata":queue["pending"],"identity_confirmations":0,"execution_credit":0,"network":False}


if __name__=="__main__":
    report=inventory(*sys.argv[1:])
    print(json.dumps(report,sort_keys=True))
