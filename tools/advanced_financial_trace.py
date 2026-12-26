"""Regrade retained raw financial traces without executing any candidate source."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'tools')]
from foundation import Blocked
from package_preparation import encoded
from product_acceptance import put
import package_evidence
import advanced_financial_evidence as evidence
from advanced_cohort_assurance import calldata

BASE=ROOT/'research/advanced-program/financial'


def inspect(name):
    result=json.loads((BASE/name/'result.json').read_bytes());binding=result['packages']['pool'];job=binding['job']
    report=json.loads((ROOT/f'runs/exports/{job}.json').read_bytes())
    prepared=json.loads((BASE/name/'preparation.json').read_bytes())
    scope=report['scope']
    trace=package_evidence.trace(ROOT,report,scope['project'],scope['source'],scope['manifest_sha256'],report['evidence_hash'])
    forge=next(row for row in trace['tools'] if row['tool']=='forge-package')
    if name.startswith('advanced-concentrated'):
        frozen=json.loads((BASE/'concentrated-freeze.json').read_bytes());graded=evidence.inspect_range(forge,frozen)
    else:
        frozen=json.loads((BASE/'cohort-freeze.json').read_bytes())
        ident=name[len('advanced-cohort-'):].split('--',1)[0];scenario=next(row for row in frozen['scenarios'] if row['id']==ident)
        graded=evidence.inspect_cohort(forge,scenario,[calldata(row['input']).hex() for row in scenario['actions']])
    for key in ('reference','policy'):
        row=frozen[key]
        if sha256((ROOT/row['path']).read_bytes()).hexdigest()!=row['sha256']:raise Blocked('financial_frozen_input_changed')
    graded.update(name=name,job=job,evidence_sha256=report['evidence_hash'],reference_sha256=frozen['reference']['sha256'],
        grader_revision=2,grader_inputs={path:sha256((ROOT/path).read_bytes()).hexdigest() for path in
            ('src/advanced_financial_evidence.py','src/sequence_properties.py','tools/advanced_financial_trace.py','tools/advanced_cohort_assurance.py')},
        adjudication='Revision 2 admits the specified empty ABI-decoder rejection for short fixed-array calldata; numeric/reference expectations and runtime evidence unchanged.')
    put(BASE/name/'full-state-grade-v2.json',encoded(graded))
    return {key:graded[key] for key in ('name','job','status','transitions','state_snapshots')}|{'differences':len(graded['differences']),
        'sequence':graded['sequence_properties']['status']}


if __name__=='__main__':
    if len(sys.argv)!=2:raise Blocked('expected_financial_trace_candidate')
    print(json.dumps(inspect(sys.argv[1])))
