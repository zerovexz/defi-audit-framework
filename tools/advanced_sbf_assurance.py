"""Freeze SBF cases, stage pinned artifacts and collect isolated loaded-ELF execution."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'tools')]
from foundation import Blocked,bounded_read,local_path
from package_preparation import encoded
from product_acceptance import put
import sbf_evidence

BASE=ROOT/'research/advanced-program/solana'
INPUTS=('src/sbf_evidence.py','tools/advanced_sbf_assurance.py','tools/advanced_sbf_worker.py','tools/run_advanced_sbf.sh')


def prepare():
    cases=json.loads((ROOT/'assessments/solana-ledger/cases.json').read_bytes())
    put(BASE/'sbf-cases.json',encoded(cases))
    frozen={'schema':1,'frozen_before_sbf_execution':True,'expected':[sbf_evidence.expected(case) for case in cases['cases']],
        'compute_rule':'Positive integer <= 1400000; simulation and execution agree. No fixed native consumption.',
        'fees':'Pinned LiteSVM 5000 lamports per required signature; not a network fee claim.'}
    put(BASE/'sbf-expectations.json',encoded(frozen))
    builds=[]
    for path in (ROOT/'runs/advanced-sbf-host').glob('*/build.json'):
        row=json.loads(path.read_bytes())
        if all(sha256((ROOT/name).read_bytes()).hexdigest()==pin for name,pin in row['source_inputs'].items()):builds.append((path,row))
    if len(builds)!=1:raise Blocked('expected_one_current_sbf_host')
    path,build=builds[0]
    elf='runs/advanced-sbf-build/46710c86821f4ca7933e21acaf9ed965/program.so'
    files={'observer':path.with_name('observer').relative_to(ROOT).as_posix(),'elf':elf,
        'cases':(BASE/'sbf-cases.json').relative_to(ROOT).as_posix(),
        'expected':(BASE/'sbf-expectations.json').relative_to(ROOT).as_posix(),
        'source':'assessments/advanced-sbf-ledger/src/lib.rs'}
    bindings={key:{'path':value,'sha256':sha256((ROOT/value).read_bytes()).hexdigest()} for key,value in files.items()}
    approval={'schema':1,'route':'sbf-elf-litesvm','bindings':bindings,'host_build':build,
        'inputs':{name:sha256((ROOT/name).read_bytes()).hexdigest() for name in INPUTS},
        'authorization':'Project-owned isolated educational source and fixed independent cases only.'}
    put(BASE/'sbf-approval.json',encoded(approval))
    return {'cases':len(cases['cases']),'approval_sha256':sha256(encoded(approval)).hexdigest(),'elf_sha256':bindings['elf']['sha256']}


def approval(pin=None):
    raw=(BASE/'sbf-approval.json').read_bytes()
    if pin is not None and sha256(raw).hexdigest()!=pin:raise Blocked('sbf_approval_changed')
    row=json.loads(raw)
    for item in row['bindings'].values():
        if sha256(bounded_read(local_path(ROOT,item['path']),32<<20)).hexdigest()!=item['sha256']:raise Blocked('sbf_artifact_changed')
    for name,digest in row['inputs'].items():
        if sha256((ROOT/name).read_bytes()).hexdigest()!=digest:raise Blocked('sbf_runner_changed')
    for name,digest in row['host_build']['source_inputs'].items():
        if sha256((ROOT/name).read_bytes()).hexdigest()!=digest:raise Blocked('sbf_host_source_changed')
    return row,sha256(raw).hexdigest()


def stage(jail,pin):
    row,_=approval(pin)
    for key,target in (('observer','bin/observer'),('elf','program.so'),('cases','cases.json')):
        item=row['bindings'][key];destination=jail/target
        destination.write_bytes((ROOT/item['path']).read_bytes());destination.chmod(0o555 if key=='observer' else 0o444)
    (jail/'binding.json').write_bytes(encoded(row));(jail/'binding.json').chmod(0o444)


def execute():
    row,pin=approval();directory=ROOT/'runs/advanced-sbf'/uuid4().hex
    put(directory/'request.json',encoded({'approval_sha256':pin,'approval':row}))
    linux='/mnt/'+ROOT.as_posix()[0].lower()+ROOT.as_posix()[2:]
    command=['wsl.exe','-d','Ubuntu-24.04','-u','root','--','/bin/bash',linux+'/tools/run_advanced_sbf.sh',pin]
    proc=subprocess.run(command,capture_output=True,timeout=80)
    put(directory/'stdout.json',proc.stdout);put(directory/'stderr.log',proc.stderr)
    result={'status':'incomplete','exit_code':proc.returncode,'receipt':directory.relative_to(ROOT).as_posix()}
    try:
        observation=json.loads(proc.stdout)
        if (proc.returncode!=0 or proc.stderr or observation['status']!='observed' or observation['stderr']
                or any(value is not True for value in observation['containment'].values())
                or set(observation['containment'])!={'unprivileged_pid_namespace','no_inherited_environment','host_paths_hidden',
                    'immutable_input','scratch_writable','egress_denied','limits'}
                or observation['binding']!=row):raise Blocked('sbf_execution_incomplete')
        result.update(sbf_evidence.grade(observation['stdout'],json.loads((BASE/'sbf-expectations.json').read_bytes())))
        result.update(approval_sha256=pin,elf_sha256=row['bindings']['elf']['sha256'])
    except (Blocked,ValueError,KeyError,TypeError) as error:result['reason']=str(error)
    put(directory/'grade.json',encoded(result));print(json.dumps(result));return result


if __name__=='__main__':
    if sys.argv[1:]==['prepare']:print(json.dumps(prepare()))
    elif sys.argv[1:]==['--execute-approved']:execute()
    elif len(sys.argv)==4 and sys.argv[1]=='stage':stage(Path(sys.argv[2]),sys.argv[3])
    else:raise Blocked('expected_sbf_action')
