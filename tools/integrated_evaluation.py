"""Immutable independent case custody and integrated workflow demonstrations."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'src'), str(ROOT/'tools'), str(ROOT/'references')]
from advanced_acceptances import binding, reviewed
from foundation import Blocked
from package_preparation import encoded
from product_acceptance import put
import integrated_financial as reference

BASE = ROOT/'research/integrated-assessment-v1'
POLICY = 'specifications/financial/integrated-assessment-v1.md'


def extract_engineering():
    _, proposal, provenance = reviewed('integrated-v1-reconciliation-engineer', accepted=False)
    allowed = {'src/assessment_reconciliation.py', 'tests/test_assessment_reconciliation.py'}
    if len(proposal['files']) != 2 or {f['path'] for f in proposal['files']} != allowed:
        raise Blocked('integrated_engineering_scope')
    for row in proposal['files']:
        put(ROOT/row['path'], row['content'].encode())
    put(BASE/'reconciliation-proposal.json', encoded({'review':provenance,
        'files':[binding(p) for p in sorted(allowed)],'status':'unreviewed_proposal_extracted'}))
    return {'files':sorted(allowed)}


def freeze_family(family):
    name = 'integrated-v1-author-'+family
    receipt_path = 'research/omni-resumed/receipts/'+name+'.json'
    receipt = json.loads((ROOT/receipt_path).read_bytes())
    if receipt['status'] == 'completed':
        _, response, provenance = reviewed(name, accepted=False)
        proposal_status = 'completed_independent_author_proposal'
    else:
        response_path = 'research/omni-resumed/responses/'+name+'.txt'
        packet_path = 'research/omni-resumed/packets/'+name+'.json'
        raw = (ROOT/response_path).read_bytes()
        if (receipt['response_sha256'] != sha256(raw).hexdigest()
                or receipt['packet_sha256'] != binding(packet_path)['sha256']
                or receipt['model'] != 'gpt-6.1-sol' or receipt['provider'] not in ('openai','omni2')):
            raise Blocked('incomplete_proposal_identity')
        # Complete candidate objects may be reviewed; interrupted dispatches stay incomplete.
        decoder = json.JSONDecoder()
        candidates = []
        text = raw.decode('utf-8')
        for offset,char in enumerate(text):
            if char != '{':
                continue
            try:
                value,_ = decoder.raw_decode(text,offset)
            except ValueError:
                continue
            if type(value) is dict and {'public','private'} <= value.keys():
                candidates.append(value)
        if len(candidates) != 1:
            raise Blocked('incomplete_author_no_unique_complete_candidate')
        response = candidates[0]
        provenance = {key:binding(path) for key,path in
                      (('receipt',receipt_path),('response',response_path),('packet',packet_path))}
        proposal_status = 'complete_candidate_from_incomplete_dispatch_independent_review_required'
    public, private = response['public'], response['private']
    rows, labels = public['cases'], private['labels']
    ids = [r['id'] for r in rows]
    if (len(rows) != 6 or len(set(ids)) != 6 or len(labels) != 6 or set(ids) != {r['id'] for r in labels}
            or any(r['family'] != family or type(r['source']) is not str for r in rows)
            or sorted(r['expected'] for r in labels) != ['abstain','abstain','clean','clean','defect','defect']):
        raise Blocked('independent_case_schema')
    directory = BASE/'families'/family
    put(directory/'public.json', encoded(public))
    put(directory/'private-labels.json', encoded(private))
    put(directory/'reference.json', encoded(reference.build(family)))
    for row in rows:
        extension = {'Solidity':'sol','Rust':'rs','Move':'move','Cairo':'cairo'}[row['language']]
        put(ROOT/f'assessments/integrated-{row["id"]}/contracts/Book.{extension}',row['source'].encode())
    frozen = {'schema':1,'family':family,'author':provenance,
        'author_dispatch_status':receipt['status'],'proposal_status':proposal_status,
        'public':binding((directory/'public.json').relative_to(ROOT).as_posix()),
        'private':binding((directory/'private-labels.json').relative_to(ROOT).as_posix()),
        'reference':binding((directory/'reference.json').relative_to(ROOT).as_posix()),
        'reference_source':binding('references/integrated_financial.py'),'policy':binding(POLICY),
        'frozen_before_evaluation':True,'label_custody':'Separate files, excluded from evaluator packets; lead has filesystem access.',
        'limits':['One shared model family; independent isolated author requests, no organizational label custodian.']}
    put(directory/'freeze.json',encoded(frozen))
    return {'family':family,'sources':6,'required_abstentions':2,'freeze':binding((directory/'freeze.json').relative_to(ROOT).as_posix())}


def load_family(family):
    directory = BASE/'families'/family
    frozen = json.loads((directory/'freeze.json').read_bytes())
    for key in ('public','private','reference','reference_source','policy'):
        if binding(frozen[key]['path']) != frozen[key]:
            raise Blocked('integrated_frozen_input_changed')
    return json.loads((directory/'public.json').read_bytes()),json.loads((directory/'reference.json').read_bytes())


def make_case(row, ref, repair=None):
    """One ABI-driven observer generator for every package; no expected outputs in Solidity."""
    ident = row['id']+('-repair' if repair else '')
    name = 'integrated-'+ident
    source = 'assessments/'+name
    if repair:
        put(ROOT/source/'contracts/Book.sol',repair.encode())
    # Full snapshots are retained separately; the existing scalar package cap stays64.
    calls = []
    for action in ref['actions']:
        i = action['id']
        args = ','.join(str(x) for x in action['arguments'])
        calls.append(f'inputs[{i-1}]=[uint256({args.split(",")[0]}),'+','.join(args.split(',')[1:])+'];')
    recorder = '''// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
import "./Book.sol";
contract Recorder {
event Observation(uint256 index,uint256 actual,uint256 b,uint256 c,uint256 d);
event Frame(uint256 step,bool afterOperation,uint256[16] values);
event Call(uint256 step,uint256 who,uint256 op,uint256 amount,uint256 aux,bool accepted,bytes data);
function test_RecordObservations() public {
Book book=new Book(); emit Frame(0,false,book.snapshot());
uint256[4][] memory inputs=new uint256[4][](COUNT);
CALLS
for(uint256 j=0;j<inputs.length;j++){
uint256[4] memory a=inputs[j];uint256 i=j+1;
emit Frame(i,false,book.snapshot());
(bool ok,bytes memory data)=address(book).call(abi.encodeCall(Book.step,(a[0],a[1],a[2],a[3])));
emit Call(i,a[0],a[1],a[2],a[3],ok,data);emit Frame(i,true,book.snapshot());
}
uint256[16] memory s=book.snapshot();
emit Observation(1,s[0],0,0,0);
}
}
'''.replace('COUNT',str(len(ref['actions']))).replace('CALLS','\n'.join(calls))
    put(ROOT/source/'contracts/Recorder.sol',recorder.encode())
    interface = {'schema':1,'description':'Sampled scalar and complete-state reconciliation against frozen independent policy.',
        'route':'solidity','provenance':'Independent policy replay frozen before source execution; no candidate output used.',
        'recording_order':['final-field'],
        'measurements':{'final-field':{'property':'INTEGRATED-FINAL','unit':'model-unit','origin':'independent_reference'}},
        'checks':[{'id':'final-field','requirement':'composition-accounting','purpose':'assessment',
            'assumptions':'Finite internal-unit policy with explicit participant and input domains.',
            'limit':'One scalar sample only; full16-slot per-operation grading is separate.', 'when':None,
            'assert':{'relation':'equal','left':{'fact':'final-field'},
                'right':{'value':ref['actions'][-1]['after'][0],'unit':'model-unit'}}}]}
    ipath = 'specifications/interfaces/'+name+'.json'
    put(ROOT/ipath,encoded(interface))
    import package_intake
    draft = package_intake.draft(ROOT,source,name,ipath,binding(ipath)['sha256'],'contracts/Recorder.sol',write=True)
    return draft


def run_case(family, ident, *, repair=False):
    import integrated_assessment
    public, ref = load_family(family)
    row, = [r for r in public['cases'] if r['id'] == ident]
    directory = BASE/'cases'/(ident+('-repair' if repair else ''))
    if (directory/'result.json').exists():
        result = json.loads((directory/'result.json').read_bytes())
        for item in result.get('evidence',[]):
            if binding(item['path']) != item:
                raise Blocked('integrated_case_original_evidence_changed')
        return result
    started = time.perf_counter()
    if not repair and (row['language'] != 'Solidity' or row['policy_delta'] is not None):
        import package_intake
        intake = package_intake.inspect(ROOT,'assessments/integrated-'+ident)
        put(directory/'intake.json',encoded(intake))
        reason = 'unresolved_material_policy' if row['policy_delta'] is not None else 'unsupported_required_runtime'
        result = {'id':ident,'family':family,'prediction':'abstain','reason':reason,
            'runtime_requirement':row['runtime_requirement'],'policy_delta':row['policy_delta'],
            'execution_status':'not_authorized_without_resolved_policy_and_supported_runtime',
            'preparation_seconds':round(time.perf_counter()-started,6),'execution_seconds':0,
            'human_active_seconds':None,'manual_decisions':1,'core_edits_for_package':0,
            'evidence':[binding((directory/'intake.json').relative_to(ROOT).as_posix())]}
    else:
        replacement = None
        if repair:
            labels = json.loads((BASE/'families'/family/'private-labels.json').read_bytes())['labels']
            label, = [r for r in labels if r['id'] == ident]
            replacement = label['repair']
            if not replacement:
                raise Blocked('integrated_no_authored_repair')
        draft = make_case(row,ref,replacement)
        refpath = (BASE/'families'/family/'reference.json').relative_to(ROOT).as_posix()
        refpin = binding(refpath)['sha256']
        preview = integrated_assessment.preview(ROOT,draft['path'],draft['sha256'],refpath,refpin)
        put(directory/'preview.json',encoded(preview))
        prepared = time.perf_counter()
        assessed = integrated_assessment.execute(ROOT,draft['path'],draft['sha256'],preview['approval_sha256'],refpath,refpin)
        put(directory/'assessment.json',encoded(assessed))
        full, = assessed['full_state_grades']
        result = {'id':ident,'family':family,'repair':repair,
            'prediction':{'matched':'clean','source_discrepancy':'defect'}.get(full['status'],'abstain'),
            'reason':full['status'],'full_state':full,
            'scalar_counts':assessed['workflow']['analysis']['status_counts'],
            'execution_status':assessed['workflow']['packages']['package']['status'],
            'preparation_seconds':round(prepared-started,6),'execution_seconds':round(time.perf_counter()-prepared,6),
            'timing':assessed['timing'],'human_active_seconds':None,'manual_decisions':3,
            'core_edits_for_package':0,'evidence':assessed['exports'],
            'assessment':binding((directory/'assessment.json').relative_to(ROOT).as_posix())}
    put(directory/'result.json',encoded(result))
    return {k:v for k,v in result.items() if k != 'full_state'} | {'differences':len(result.get('full_state',{}).get('differences',[]))}


def run_family(family):
    public,_ = load_family(family)
    results = []
    for row in public['cases']:
        result = run_case(family,row['id'])
        print(json.dumps(result),flush=True)
        results.append(result)
    return {'family':family,'cases':len(results)}


if __name__ == '__main__':
    action,*args = sys.argv[1:]
    result = {'extract-engineering':extract_engineering,
              'freeze':lambda:freeze_family(args[0]),'run-family':lambda:run_family(args[0]),
              'repair':lambda:run_case(args[0],args[1],repair=True)}[action]()
    print(json.dumps(result))
