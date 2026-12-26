"""Organize existing archive metadata into leads for source review."""
from collections import Counter
import json
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from systematic_coverage import LEDGER,PINS,pinned

FAMILIES=(
    ("lending",r"\b(lending|borrow|liquidation|collateral|lender|money market)\b",
     ("LOCAL-collateral-transition-health","LOCAL-collateral-borrow-cap")),
    ("amm",r"\b(amm|dex|swap|liquidity pool|automated market maker)\b",
     ("LOCAL-constant-product-multiuser","LOCAL-oracle-source-validation")),
    ("stablecoin",r"\b(stablecoin|backing|redemption)\b",("LOCAL-backing-supply",)),
    ("bridge",r"\b(bridge|cross.chain)\b",("LOCAL-bridge-backing","LOCAL-composition-accounting")),
    ("derivatives",r"\b(perpetual|derivatives|margin)\b",("LOCAL-signed-accounting",)),
    ("governance",r"\b(governance|voting|quorum)\b",("LOCAL-initialization-once",)),
    ("vault",r"\b(vault|yield|staking|rewards)\b",("LOCAL-vault-share-pricing",)),
)
ENVIRONMENTS=(
    ("evm",r"\b(evm|solidity|ethereum|arbitrum|optimism|base chain|bnb|polygon|avalanche|fantom)\b"),
    ("solana",r"\b(solana|anchor|spl.token)\b"),
    ("move",r"\b(aptos|sui|move vm)\b"),
    ("cosmos",r"\b(cosmos|cosmwasm|terra|osmosis)\b"),
    ("polkadot",r"\b(polkadot|acala|substrate)\b"),
    ("cairo",r"\b(starknet|cairo)\b"),
)


def intake(root):
    groups=Counter()
    rows=[]
    for line in pinned(root,LEDGER,PINS[LEDGER]).splitlines():
        candidate=json.loads(line)
        if candidate["disposition"]!="unreviewed_archive_metadata":
            continue
        title=candidate["title"].lower()
        family_matches=[(name,requirements) for name,pattern,requirements in FAMILIES if re.search(pattern,title)]
        environment_matches=sorted(name for name,pattern in ENVIRONMENTS if re.search(pattern,title))
        families=sorted(name for name,_ in family_matches) or ["unclassified"]
        environments=environment_matches or ["unclassified"]
        sources=sorted({source["status"] for source in candidate["public_sources"]})
        if candidate["source"].get("url"):
            sources.append("archive_citation_unverified")
        if not sources:
            sources=["no_reference_in_ledger"]
        requirements=sorted({key for _,keys in family_matches for key in keys})
        groups[("|".join(families),"|".join(environments),"|".join(sources))]+=1
        rows.append({"id":candidate["id"],"family_hints":families,"environment_hints":environments,
                     "references":sources,"possible_requirement_ids":requirements})
    rows.sort(key=lambda row:(row["references"]==["no_reference_in_ledger"],
                              not row["possible_requirement_ids"],row["id"]))
    return {"schema":1,"basis":"title and source metadata only","archive_ledger":{"path":LEDGER,"sha256":PINS[LEDGER]},
            "pending":len(rows),"groups":[{"family_hint":family,"environment_hint":environment,
                "reference_status":source,"candidates":count} for (family,environment,source),count in sorted(groups.items())],
            "candidates":rows,"accepted":0,"identity_validated":0,"network":False}


if __name__=="__main__":
    print(json.dumps(intake(ROOT),ensure_ascii=True,sort_keys=True))
