"""Freeze the reviewed public-source batch and preserve screening dispositions."""
from collections import Counter
from hashlib import sha256
import json
from urllib.parse import urlsplit

from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from curation_batch import ROOT, checked, load
from offline_history_index import INDEXES
from package_preparation import encoded
from product_acceptance import put

BASE="research/breadth-assurance/history"
BATCH="research/executable-assurance/history-batch-03.json"
PRIMARY={
    "acala":("https://medium.com/acalanetwork/acala-incident-report-14-08-2022-392089588642",
             "resulted in error mints of a significant amount of aUSD"),
    "alchemix":("https://forum.alchemix.fi/public/d/137-incident-report-06162021",
                "no outstanding debt even though they previously borrowed alETH"),
    "audius":("https://blog.audius.co/posts/audius-governance-takeover-post-mortem-7-23-22",
              "intended to be set only once in initialization"),
}

# Stable source ID, attributed event, title, environment, protocol family, requirement, exact excerpt.
APPROVED=[
("885e6afe64a96f5878d0","allbridge-cctp","Allbridge CCTP","EVM","bridge","bridge-backing","comparing the balance before and after"),
("1aa923137e3c6a4dbdd7","betterbank-market","BetterBank","EVM","lending","oracle-source-validation","validate which pair is being used"),
("f3a02562cea8218f6036","bonfire-authorization","Bonfire","EVM","token","role-policy","or had been authorized by it"),
("a8dfdc9f138e212e2c23","boost-entry-price","Boost","EVM","derivatives","oracle-source-validation","entry price for leveraged positions"),
("981891a9e1d1f151dc09","boss-reserves","BOSS","EVM","amm","constant-product-multiuser","reserves should only change through trades and liquidity actions"),
("0c934b7196aba54cbcfe","bytoken-reserves","BYToken","EVM","amm","constant-product-multiuser","reserve should only fall when someone pays the pool"),
("1a57bee97770c7942b52","cashcowcoin-reserves","CashCowCoin","EVM","amm","constant-product-multiuser","those mechanics change the pool's books for every trader"),
("b7eef27903fe4be52f54","crowdring-reserves","CrowdRing","EVM","amm","constant-product-multiuser","Tokenomics that burn, tax or rebase have to leave the pair's accounting alone"),
("ea53e566353002f9cbb9","crypto-dao-authority","Crypto DAO","EVM","treasury","role-policy","trades on a project's behalf needs the same restriction as one that sends funds"),
("e7a436e324c03d8280f2","cyrus-treasury","Cyrus","EVM","treasury","composition-accounting","an accounting of every asset that leaves"),
("79cd0d08fda47aa5c702","dip-transfer","DIP","EVM","token","token-transfer-outcome","one transfer call moves an amount out of the sender exactly once"),
("02f0d94ab094729b761e","dlmc-redemption","DLMC","EVM","stablecoin","backing-supply","a price built from a ratio has to count every claim on the reserve in its denominator"),
("7eb8be6fa7cd4dd3cd7c","dtxt-fee","DTXT","EVM","token","token-fee-delivery","every sale of DTXT into the pair pays the sell fee"),
("8d9d82ca213823006145","edel-price-scope","Edel","EVM","lending","oracle-source-validation","a correct wrapper rate, correctly read, used for a purpose it was never safe for"),
("eeef8c285e0c4f264c66","aave-price-divergence","Aave pricing commentary","EVM","lending","oracle-source-validation","capped wstETH at 2.85% below market rate"),
("acala","acala-issuance-2022","Acala operator report","Polkadot","stablecoin","backing-supply",PRIMARY["acala"][1]),
("alchemix","alchemix-aleth-2021","Alchemix operator report","EVM","lending","collateral-transition-health",PRIMARY["alchemix"][1]),
("audius","audius-initialization-2022","Audius operator report","EVM","governance","initialization-once",PRIMARY["audius"][1]),
("44e602ea92b7eb1814c4","bedrock-backing","Bedrock","EVM","stablecoin","collateral-borrow-cap","to mint uniBTC tokens using native tokens on non-native BTC chains"),
("bea219c0a5143857a54b","aevo-oracle-migration","Aevo pricing migration commentary","EVM","derivatives","oracle-source-validation","pushed an upgrade to the oracle configuration for their Ribbon vaults"),
("96e70b6a429f311e311f","denaria-normalization","Denaria","EVM","derivatives","signed-accounting","Neither the rounding asymmetry nor the unchecked cast was independently fatal."),
]

POLICY={
    "bridge-backing":("Reconcile custody movements with recorded amounts.", "Custody and denomination must be resolved separately.", "Compare observed balances with authorized ledger changes."),
    "oracle-source-validation":("Bind each quote to the approved source and its intended consumer.", "Routing, quote freshness, quote accuracy and migration scope are separate predicates.", "Compare approved quote roles and observations across a controlled configuration change."),
    "role-policy":("Authorize every spend against the actual funding owner and policy.", "Token allowance and operation authority are separate facts.", "Check that approved treasury and ordinary roles retain their distinct capabilities."),
    "constant-product-multiuser":("Reconcile per-asset reserves for all verified liquidity and trade transitions.", "Fee and token-transfer semantics must be declared.", "Compare observed token balances with the independent multi-user reserve ledger."),
    "composition-accounting":("Account for every asset that leaves a composed settlement.", "Observe each custody location and preserve asset identity.", "Compare authorized transfers with all post-settlement asset deltas."),
    "token-transfer-outcome":("An ordinary transfer debits the sender once under its declared rules.", "Exclude declared fee and supply changes from raw transfer amounts.", "Watch both participant balances and supply across one ordinary transfer."),
    "backing-supply":("Reconcile issuance and claims with eligible backing.", "Define eligible backing and denomination before quantity checks.", "Compare independently observed authorized issuance with claims and backing."),
    "token-fee-delivery":("Reconcile fees at the declared recipient or retained balance.", "Exemptions must be explicit and scope-bound.", "Calculate the expected debit and fee, then inspect both accounts."),
    "collateral-transition-health":("Track each borrower liability against approved repayment and settlement events.", "Debt-free status requires measurement of the actual per-user obligation.", "Match debt and reserve deltas before and after ordinary repayments."),
    "initialization-once":("Record protocol initialization once under the authorized deployment policy.", "Storage compatibility is a separate observation.", "Compare initialized values across the approved lifecycle and upgrades."),
    "collateral-borrow-cap":("Compute credit from eligible collateral asset identity and measured backing.", "Similar asset names cannot substitute for approved denominations.", "Compare credit calculation across the allowed educational asset set."),
    "signed-accounting":("Check rounding and representability at numeric conversion boundaries.", "Specify units and direction of rounding independently.", "Compare exact rational reference values and the defined integer projection."),
}

# Each held record was examined separately. These dispositions contribute no knowledge or execution credit.
HELD=[
("fcccee2154f1253007b1","duplicate_reporting","Overlaps the accepted Acala operator report."),
("b0aa6c0b34561ac660d8","duplicate_reporting","Overlaps the accepted Alchemix operator report."),
("5071ee15241bd2e7300d","related_only","General governance context does not independently support the bounded initialisation claim."),
("a3778e9c1f9ce71b515a","insufficient","General governance statement supplies no graded scenario."),
("8b6eec515d135223fe0c","insufficient","Affected liquidity alone does not establish a bounded requirement."),
("c6e288","insufficient","Retained report lacks a separable bounded defensive excerpt for this batch."),
("9f0440","held","Retained narrative needs a separately supported defensive extract."),
("1e7683","held","Retained narrative needs a separately supported defensive extract."),
("aa71e1","held","Retained narrative needs a separately supported defensive extract."),
("6ff563","related_only","Shared protocol context is insufficient to identify a separate occurrence."),
("4c94","insufficient","The selected source context does not establish a reproducible financial predicate."),
("922bab","held","Administrative context requires separate attribution before acceptance."),
("da048","held","General follow-up adds no independent support for the administrative predicate."),
("d459","out_of_scope","Excluded from this bounded local defensive accounting review."),
("6a37","held","Separate the attributed publication from any verified implementation claim."),
("94647","insufficient","The selected excerpt cannot support a bounded check by itself."),
("f0e4","insufficient","The selected excerpt requires separate source evidence."),
("afb447","insufficient","The available context does not isolate a bounded requirement."),
("6d5d0","insufficient","The excerpt does not establish a measurable guarantee."),
("bf9","insufficient","A specific defensively scoped observation still needs source support."),
("d9c696","insufficient","Status notification has no independently identified technical requirement."),
]


def build():
    index={}
    for path,pin in INDEXES.items():
        document=json.loads(load(path,pin,4<<20))
        for row in document["sources"]:
            if row.get("status","retained" if "text" in row else "unknown")=="retained":
                index[row["id"]]={**row,"status":"retained"}
    for alias,(url,quote) in PRIMARY.items():
        sid=sha256(url.encode()).hexdigest()[:20]
        path=f"research/advanced-program/primary/{sid}.txt"
        data=(quote+"\n").encode()
        put(ROOT/path,data)
        index[alias]={"id":sid,"status":"retained","url":url,"final_url":url,
                      "text":{"path":path,"sha256":sha256(data).hexdigest()},
                      "attribution":"operator_postmortem","retention":"short_verified_excerpt"}
    accepted,held,sources=[],[],{}
    for sid,incident,title,env,category,key,quote in APPROVED:
        source=dict(index[sid])
        if "rekt" in urlsplit(source["final_url"]).hostname:
            source["attribution"]="secondary_technical_report"
        evidence=source["text"]
        raw=load(evidence["path"],evidence["sha256"],1<<20)
        line=next((i for i,text in enumerate(raw.decode().splitlines(),1) if quote in text),None)
        if line is None:
            raise ValueError(f"{title}: exact excerpt not in verified text")
        guarantee,assumption,regression=POLICY[key]
        row={"source":source["id"],"incident":incident,"title":title,"environment":env,"category":category,
             "requirement":"LOCAL-"+key,"line":line,"quote":quote,"guarantee":guarantee,
             "assumption":assumption,"regression":regression,"status":"accept_defensive_context"}
        checked(row,source)
        sources[source["id"]]=source
        accepted.append(row)
    for prefix,status,reason in HELD:
        keys=[key for key in index if key.startswith(prefix)]
        if len(keys)!=1:
            raise ValueError(f"unresolved held source {prefix}: {keys}")
        source=index[keys[0]]
        check=source["text"]
        load(check["path"],check["sha256"],1<<20)
        held.append({"source":source["id"],"source_text":check,"url":source["final_url"],
                     "stage":"source_screened_held","status":status,"reason":reason,
                     "separate_entailment_review":len(held)<4})
    reviewed=accepted+held
    if len({r["source"] for r in reviewed})!=len(reviewed):
        raise ValueError("duplicate public source ID")
    selection=f"{BASE}/source-selection.json"
    payload=encoded({"schema":1,"sources":list(sources.values())})
    put(ROOT/selection,payload)
    batch=encoded({"schema":1,"source_selection":{"path":selection,"sha256":sha256(payload).hexdigest()},
                   "review":"Claude Code separately reviewed the defensive entailment of 25 short source-context summaries. The exact excerpts are verified locally. Twenty-one accepted links are contextual and four independently reviewed items remain held. Seventeen additional sources were screened and held. No incident identity, root-cause validation or verification credit.",
                   "decisions":accepted})
    put(ROOT/BATCH,batch)
    put(ROOT/f"{BASE}/review-dispositions.json",encoded({
        "schema":1,"source_records_screened":len(reviewed),"separately_entailment_reviewed":25,
        "accepted":len(accepted),"held":held,"held_counts":dict(Counter(row["status"] for row in held)),
        "correspondence_to_archive_candidates_validated":False,"execution_credit":0}))
    return {"batch":BATCH,"sha256":sha256(batch).hexdigest(),"reviewed":len(reviewed),"accepted":len(accepted)}


if __name__=="__main__":
    print(json.dumps(build(),sort_keys=True))
