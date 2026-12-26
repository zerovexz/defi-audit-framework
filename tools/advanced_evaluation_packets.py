"""Prepare new blind educational specification and remediation portfolios before scoring."""
from pathlib import Path
import json
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'tools')]
from milestone_packets import save


def prepare():
    return save('adv-heldout-portfolio-author','openai',
        'ROLE: independent frozen educational evaluation-label author; not an evaluating agent. No historical incident data supplied. OWNERSHIP: research/advanced-program/evaluation/heldout-private.json, heldout-public.json and label-explanation.md; complete JSON files. Create16 distinct short held-out educational reasoning cases, opaque IDs V01..V16, protocol names fictitious. Public file schema1,cases[{id,policy,implementation,evidence,question}]; private file schema1,labels[{id,judgment,expected_numeric,numeric_unit,reason,remediation_principle,retrieval_requirement}]. Use judgments satisfied|violated|incorrect_specification|missing_measurement|unsupported|inapplicable. Public evidence must be explicit observed numeric/boolean values or absent, NEVER contain expected verdicts or remediation labels. implementation is short supplied pseudocode or explanatory code, no attack sequences. Include exactly4 correct implementations,4 seeded implementation discrepancies,2 incorrect policy/spec definitions,2 missing runtime measurements,2 unsupported extrapolations,2 inapplicable requirements. Cover vault shares/rounding, liabilities after failed payments, temporary funding assumptions, margin sign/insurance, callback authorization, signature-domain/replay, Solana owner/writable, cross-chain finality vs backing. Cases must require reasoning, no words clean/broken/control/expected verdict. Exact numerics <=100000; expected_numeric null when not applicable or absent. At least4 cases where independently cited defensive requirements could improve interpreting the specification, but do not include historical incident names in any evaluation file. retrieval_requirement in private labels is a query phrase, not a ground-truth incident. Freeze labels before any evaluator; never modify after scoring. Explain limitations: tool-free hypothetical evidence and pseudocode are not runtime confirmation or independent external label custody. No browsing, code execution or provider-independent proof. Under2800 prose words; compact data allowed.',[])


if __name__=='__main__':print(json.dumps({'prepared':prepare()}))
