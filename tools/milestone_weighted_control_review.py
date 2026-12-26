"""Supply every required executed source control, including exact first changed-path evidence."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'src')]
from milestone_packets import save
from package_preparation import encoded
from product_acceptance import put
import weighted_transition_evidence as evidence


def prepare():
    rows={}
    paths=['specifications/financial/lp-entry-exit-fee-ledger.md','src/weighted_transition_evidence.py',
        'assessments/milestone-weighted-trace/contracts/Pool.sol',
        'research/omni-resumed/responses/ms-weighted-trace-final-review.txt',
        'research/milestone-weighted/remaining-controls.json','research/milestone-weighted/trace-independent-grade.json']
    for suffix in ('history','gross','entry','reverse','rollback','beneficiary'):
        name='milestone-weighted-trace-'+suffix
        base=ROOT/f'research/milestone-weighted/{name}'
        saved=json.loads((base/'result.json').read_bytes())
        job=saved['packages']['pool']['job']
        report=json.loads((ROOT/f'runs/exports/{job}.json').read_bytes())
        forge=next(row for row in report['artifact']['observation']['tools'] if row['tool']=='forge-package')
        grade=evidence.inspect(ROOT,forge)
        put(base/'raw-grade.json',encoded(grade))
        if grade['status']!='mismatch' or not saved['analysis']['status_counts'].get('violated'):
            raise ValueError('required_opposed_control_not_detected '+suffix)
        document=json.loads(forge['stdout'])
        logs=next(iter(document.values()))['test_results']['test_RecordObservations()']['logs']
        step=min(row['step'] for row in grade['differences'])
        excerpts=[log for log in logs if log['topics'] in ([evidence.STATE],[evidence.ACTION],[evidence.AUDIT])
            and evidence.word(bytes.fromhex(log['data'][2:]),0)==step]
        paths.append('assessments/'+name+'/contracts/Pool.sol')
        rows[suffix]={'job':job,'evidence_sha256':report['evidence_hash'],
            'input_sha256':report['artifact']['input_sha256'],
            'manifest_sha256':report['scope']['manifest_sha256'],'source':report['scope']['source'],
            'counts':saved['analysis']['status_counts'],'scalar_rows':forge['observations'],
            'raw_verdict':grade['status'],'raw_differences':len(grade['differences']),
            'first_difference_step':step,'first_differences':[row for row in grade['differences'] if row['step']==step],
            'first_changed_path_original_logs':excerpts,
            'recorder_sha256':sha256((ROOT/('assessments/'+name+'/contracts/Recorder.sol')).read_bytes()).hexdigest()}
    put(ROOT/'research/milestone-weighted/all-controls.json',encoded(rows))
    paths.append('research/milestone-weighted/all-controls.json')
    return save('ms-weighted-controls-final-review','openai',
        'Final independent adjudication of ALL SIX opposed source behaviors explicitly required by frozen weighted specification. Earlier reviewer accepted clean source,64 scalar matches,16actions,33complete states,34rational audits and closed raw gap; it vetoed only four missing controls. Current six real changed source paths all compiled and executed through unchanged recorder/reference. Supply exact variant source, scalar results and original raw State/Action/Audit logs at first mismatch. Check each changed path is measured, not merely a compiler or recorder exception. Entry reallocates old X fee5/5; history discards exit credit and audit rejects; gross corrupts custody and audit rejects; reverse uses product-style retention and commits wrong output; rollback means logical slippage failure returns zero WITHOUT EVM REVERT, retaining token debit (not an EVM rollback bypass); beneficiary pays the other LP and leaves per-LP wallets wrong. Explain this policy-failure interpretation precisely. Frozen sequence/labels remain unchanged. Both audit-induced failures qualify only as independently explained changed paths, not proof each wrong ledger would persist. The prior clean trace review and complete raw decoder are supplied; no need to re-demand missing raw clean data already accepted, but identify any actual defect. Return complete JSON top-level acceptance and decisions["lp-entry-exit-fee-ledger"].acceptance accept_bounded/reject/incomplete. Keep all original boundaries and rejected prior reviews, and state whether the six-control gate is closed. No execution or production assurance claim. Response under1500 words.',paths,
        evidence={'clean_job':'42daa196892d4e8282fa6bfd5dbd1af7','clean_counts':{'satisfied':64},
            'clean_raw_grade':json.loads((ROOT/'research/milestone-weighted/trace-independent-grade.json').read_bytes()),
            'control_counts':{key:{k:value[k] for k in ('counts','raw_verdict','raw_differences','first_difference_step')} for key,value in rows.items()},
            'production_assurance':'not_established'})


if __name__=='__main__':
    print(json.dumps({'prepared':prepare()}))
