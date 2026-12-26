"""Reconcile the original twenty areas with measured evidence types and explicit open subareas."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'),str(ROOT / 'tools')]
import assessment
from defensive_coverage import coverage
from phase2 import Queue
from package_preparation import encoded
from product_acceptance import put

# These crosswalks map the original numbered areas explicitly. Historical DF IDs
# belong to an earlier vocabulary and must not silently become section numbers.
AREAS = {
 1:('A','Delegation hierarchies, per-position permissions and all administration paths remain unmeasured.'),
 2:('N','General callback gas, arbitrary token hooks and cross-module reentrancy remain unmeasured.'),
 3:('E','Compiler correctness, optimizer defects and general fork/runtime equivalence remain unmeasured.'),
 4:('C','Factories, beacons, diamonds, arbitrary layouts and cross-chain activation remain unmeasured.'),
 5:('EG','General rounding histories, arbitrary weighted denominators and cumulative economic drift remain unmeasured.'),
 6:('B','Arbitrary mutable/restricted tokens, token identity aliases and Token-2022 behavior remain unmeasured.'),
 7:('D','Permit2, forwarded multicalls, aggregate signatures and arbitrary ERC-1271 policies remain unmeasured.'),
 8:('R','General gas, persistent retry storage, randomness and unconditional liveness remain unmeasured.'),
 9:('H','Live feed authenticity, manipulation and correlated data/service failures remain unmeasured.'),
10:('F','Portfolio solvency, live auctions and endogenous liquidation liquidity remain unmeasured.'),
11:('F','Realized strategy losses, donations, recursive holdings and broad ERC-4626 compliance remain unmeasured.'),
12:('IJK','Correlated economic runs, continuous shock distributions and perpetual cohort margin remain unmeasured.'),
13:('L','Elapsed-time token rewards, slashing, arbitrary eligibility and adversarial staking economics remain unmeasured.'),
14:('MN','Moving voter weights, mutable payload safety and production governance capture remain unmeasured.'),
15:('O','Cryptographic finality, reorganization rollback and cross-machine durable recovery remain unmeasured.'),
16:('Q','Production setup trust, consensus, data availability and forced exits remain unmeasured.'),
17:('P','SBF, CPI, Anchor, SPL/Token-2022, Move, Cairo and generic native source admission remain unmeasured.'),
18:('','Production RPC, indexers, keepers and relayers are outside the approved protocol-local execution scope.'),
19:('','Project websites, cloud credentials and service APIs are outside the approved protocol-local execution scope.'),
20:('','Frontend, DNS, CDN and release delivery are outside the approved protocol-local execution scope.')}


def build():
    queue = Queue(ROOT / 'runs/queue.sqlite3')
    with closing(queue.db):
        result = coverage(ROOT,lambda job:assessment.report(queue,job))
    names = {int(index):title for index,title in re.findall(r'^### (\d+)\. (.+)$',
        (ROOT / 'defi-security-taxonomy.md').read_text(),re.M)}
    entries = []
    for area,(modules,gap) in AREAS.items():
        selected = [row for row in result['requirements'] if row['module'] in modules]
        if area==3:
            selected = [row for row in selected if row['id'] in ('bytecode-state-conformance',
                'concrete-evm-return-replay','vyper-typed-accounting-interface','precision-assertion')]
        if area==11:
            selected = [row for row in selected if row['id'].startswith('vault-')]
        kinds = sorted({row['evidence_kind'] for row in selected if row['operational_evidence']=='verified'})
        entries.append({'area':area,'name':names[area],'crosswalk_basis':'explicit_selected_local_obligations',
            'documentation':True,'available_but_narrow_tooling':bool(modules),'abstract_model':'model' in kinds,
            'bounded_implementation':'implementation' in kinds,
            'compiler_constraint_proof':sorted(set(kinds)&{'compiler','constraint','proof'}),
            'separately_graded':any(row['benchmark_checks'] for row in selected),
            'unmeasured_generalization':True,'excluded':not bool(modules), 'open_subareas':gap,
            'unsupported_obligations':[row['id'] for row in selected if row['operational_evidence']=='unsupported'],
            'evidence':[{'requirement':row['id'],'kind':row['evidence_kind'],'status':row['operational_evidence'],
                'anchor':row['implementation'] or row['abstract_model'] or row['other_evidence']} for row in selected]})
    document = {'schema':1,'taxonomy_sha256':sha256((ROOT / 'defi-security-taxonomy.md').read_bytes()).hexdigest(),
        'denominator_boundary':'Local obligation counts are not taxonomy-wide or production security coverage.',
        'local_obligations':{key:result[key] for key in ('total','bounded_anchors','unsupported','partial')},
        'historical_vocabulary':'Legacy DF identifiers are preserved; this report maps original numbered sections explicitly.',
        'areas':entries}
    document['preserved_baseline']='research/milestone-coverage/matrix.json'
    put(ROOT / 'research/milestone-coverage/current-matrix.json',encoded(document))
    out = ['# Original taxonomy evidence matrix','',
        'Flags mark the presence of bounded evidence somewhere in an area. Every area retains unmeasured subareas. '
        'The local obligation denominator does not measure complete taxonomy coverage.','',
        '|Area|Documentation|Available, narrow|Abstract model|Implementation|Compiler/constraint/proof|Separately graded|Open subareas|',
        '|---|---|---|---|---|---|---|---|']
    for row in entries:
        flag=lambda value:'yes' if value else '—'
        out.append('|'+ '|'.join([str(row['area'])+'. '+row['name'],flag(row['documentation']),
            flag(row['available_but_narrow_tooling']),flag(row['abstract_model']),flag(row['bounded_implementation']),
            ', '.join(row['compiler_constraint_proof']) or '—',flag(row['separately_graded']),row['open_subareas']])+'|')
    out += ['', 'The new native Solana processor has separate build and grading records in '
        '`research/milestone-solana/`; it does not change the original System Program anchor. '
        f"Current bounded local obligations: {result['bounded_anchors']}/{result['total']}; the original 88/97 matrix "
        'remains in `research/milestone-coverage/matrix.json`. The weighted closure covers the reviewed fixed '
        '2:1 entry/exit/fee sequence only.', '']
    (ROOT / 'docs/TAXONOMY_EVIDENCE_MATRIX.md').write_bytes('\n'.join(out).encode())
    return {'areas':len(entries),'current':document['local_obligations'],'source':'research/milestone-coverage/current-matrix.json'}


if __name__ == '__main__':
    print(json.dumps(build()))
