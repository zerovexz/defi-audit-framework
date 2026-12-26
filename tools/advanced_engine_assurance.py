"""Execute explicitly selected versioned engine improvements without changing old runner identities."""
from hashlib import sha256
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import time
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'tools')]
from foundation import Blocked
from package_preparation import encoded
from product_acceptance import put
import package_gate
import model_scope
from advanced_model_evidence import qualify

BASE=ROOT/'research/advanced-program/engines'
PROPOSALS='research/advanced-program/engine-proposals/'
PINS={'package_worker.py':'2f6bdf5795cf5984534e82b5307b871d8bf0660ce759be14f789b87e16772765',
      'curve_fee_worker.py':'8b2579cd215b3f7c97c0a7244fef67422fbec399c80ba4cf062f7b7438404f8b'}
MODEL_PROFILES={'quint':(['R'],['quint']),'circom-proof':(['Q'],['circuit','circom-proof'])}
MODEL_COMMON=['tools/advanced_model_worker.py','tools/defensive_models.py','tools/deep_models.py',
    'tools/r1cs_reference.py','tools/phase26_engines.py','src/advanced_model_evidence.py',
    'src/circom_proof_evidence.py','src/circuit_source_evidence.py',model_scope.SOURCE]
MODEL_FILES={'quint':['tools/advanced_quint_worker.py','tools/quint_trace_validation.py',
        'tools/vault-runtime/quint-node-0.35.0.tar.gz','tools/vault-runtime/node-v24.12.0-linux-x64.tar.xz'],
    'circom-proof':['tools/advanced_crypto_worker.py','tools/circom_relationships.py',
        PROPOSALS+'circom_proof_worker.py','tools/vault-runtime/circom-2.2.3',
        'tools/vault-runtime/circom-groth16','tools/vault-runtime/circom-replay']}


def inputs(mode,source,pin):
    paths=['tools/vault_runner.sh','tools/vault_worker.py','tools/amm_worker.py','src/package_gate.py',
        'src/model_scope.py','tools/package_layout.py','tools/nested_layout.py','tools/curve_fee_entry.py',
        'tools/vendor/pashov/entry_points.py','tools/advanced_engine_assurance.py']
    files={path:sha256((ROOT/path).read_bytes()).hexdigest() for path in paths}
    for file,pinned in (PINS.items() if mode not in MODEL_PROFILES else ()):
        path=PROPOSALS+file
        if sha256((ROOT/path).read_bytes()).hexdigest()!=pinned:raise Blocked('advanced_engine_source_changed')
        files[path]=pinned
    if mode=='package':
        scope=package_gate.make_scope(ROOT,'advanced-engine-package',source,pin)
        files.update({source+'/'+name:digest for name,digest in scope['approved_inputs'].items()})
    elif mode in MODEL_PROFILES:
        if source is not None or pin is not None:raise Blocked('advanced_engine_unexpected_package')
        modules,engines=MODEL_PROFILES[mode]
        scope=model_scope.scope(ROOT,'advanced-engine-'+mode,modules,engines)
        for path in MODEL_COMMON+MODEL_FILES[mode]:files[path]=sha256((ROOT/path).read_bytes()).hexdigest()
        files.update({name:digest for name,(_,digest) in model_scope.verification_inputs(ROOT,engines).items()})
    else:
        if source is not None or pin is not None:raise Blocked('advanced_engine_unexpected_package')
        model_scope.scope(ROOT,'advanced-engine-curve',['G'],['curvesim'])
        files.update({name:digest for name,(_,digest) in model_scope.verification_inputs(ROOT,['curvesim']).items()})
        scope={'module':'G','engine':'curvesim','policy':'Balanced two-reserve fee corpus, exact reserve/admin accounting, bounded independent gross tolerance.'}
    return files,scope


def model_launcher(runner,mode):
    old='"$root/tools/model_worker.py"'
    if runner.count(old)!=1:raise Blocked('advanced_model_launcher_anchor')
    runner=runner.replace(old,'"$root/tools/advanced_model_worker.py"')
    # Install the selected version under the legacy import name only inside this fresh jail.
    anchor='        install -m 0444 "$root/fixtures/layout/Layout.sol" "$jail/models/Layout.sol"'
    common='        mv "$jail/advanced_model_worker.py" "$jail/model_worker.py"\n'
    if mode=='quint':
        added='        install -m 0444 "$root/tools/advanced_quint_worker.py" "$root/tools/quint_trace_validation.py" "$jail/"\n'
    else:
        added=('        mkdir "$jail/tools"\n'
            '        install -m 0444 "$root/tools/advanced_crypto_worker.py" "$jail/"\n'
            '        install -m 0444 "$root/tools/circom_relationships.py" "$jail/tools/"\n'
            '        install -m 0444 "$root/'+PROPOSALS+'circom_proof_worker.py" "$jail/circom_relationship_worker.py"\n')
    if runner.count(anchor)!=1:raise Blocked('advanced_model_launcher_stage_anchor')
    return runner.replace(anchor,common+added+anchor)


def pin_launcher(runner,files):
    # Recheck requested bytes in both outer and inner launcher invocations before staging.
    root_line=next((line for line in runner.splitlines() if line.startswith('root=')),None)
    if root_line is None or runner.count(root_line)!=1:raise Blocked('advanced_engine_root_anchor')
    linux='/mnt/'+ROOT.as_posix()[0].lower()+ROOT.as_posix()[2:]
    arguments=' '.join(shlex.quote(part) for path,pin in sorted(files.items()) for part in (pin,linux+'/'+path))
    check="printf '%s  %s\\n' "+arguments+' | sha256sum --check --status'
    return runner.replace(root_line,root_line+'\n'+check)


def collect(mode,source=None,pin=None):
    if mode not in ('package','curvesim',*MODEL_PROFILES):raise Blocked('advanced_engine_mode')
    files,scope=inputs(mode,source,pin);identity=uuid4().hex;directory=ROOT/'runs/advanced-engine'/identity
    linux='/mnt/'+ROOT.as_posix()[0].lower()+ROOT.as_posix()[2:]
    runner=(ROOT/'tools/vault_runner.sh').read_text(encoding='utf-8')
    runner=runner.replace('root=$(dirname "$(dirname "$script")")','root='+shlex.quote(linux))
    if mode in MODEL_PROFILES:runner=model_launcher(runner,mode)
    else:
        for filename in PINS:runner=runner.replace('"$root/tools/'+filename+'"','"$root/'+PROPOSALS+filename+'"')
    runner=pin_launcher(runner,files)
    path=directory/'launcher.sh';put(path,runner.encode())
    command=['wsl.exe','-d','Ubuntu-24.04','-u','root','--','/bin/sh',linux+'/'+path.relative_to(ROOT).as_posix()]
    command+=(['package',source,pin] if mode=='package' else
        ['models',','.join(MODEL_PROFILES[mode][0]),','.join(MODEL_PROFILES[mode][1])] if mode in MODEL_PROFILES
        else ['models','G','curvesim'])
    request={'schema':1,'mode':mode,'scope':scope,'inputs':files,'launcher_sha256':sha256(runner.encode()).hexdigest(),
        'authorization':'Approved isolated local educational implementation; original runner and receipts remain unchanged.',
        'command':command,'proposal_dispatch':'incomplete; complete extracted source objects retained with provenance'}
    put(directory/'request.json',encoded(request))
    with subprocess.Popen(command,env={key:os.environ[key] for key in ('SystemRoot',) if key in os.environ},
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,bufsize=0) as proc:
        # Drain bounded child pipes concurrently; never wait on a blocked output pipe.
        import threading
        outputs={'stdout':bytearray(),'stderr':bytearray()}
        def drain(stream,label):
            while chunk:=stream.read(8192):
                if len(outputs[label])+len(chunk)>2<<20:
                    proc.kill();return
                outputs[label].extend(chunk)
        readers=[threading.Thread(target=drain,args=(getattr(proc,label),label)) for label in outputs]
        for thread in readers:thread.start()
        deadline=time.monotonic()+35
        try:
            while proc.poll() is None:
                if time.monotonic()>deadline:proc.kill();break
                try:proc.stdin.write(b'alive\n')
                except (BrokenPipeError,OSError):pass
                time.sleep(0.5)
            proc.wait(timeout=5)
        finally:
            proc.stdin.close()
            for thread in readers:thread.join(timeout=5)
    put(directory/'stdout.json',bytes(outputs['stdout']));put(directory/'stderr.log',bytes(outputs['stderr']))
    result={'schema':1,'status':'incomplete','mode':mode,'exit_code':proc.returncode,'receipt':directory.relative_to(ROOT).as_posix(),
        'request_sha256':sha256(encoded(request)).hexdigest(),'original_runner_unchanged':True}
    try:
        evidence=json.loads(outputs['stdout'])
        if (proc.returncode!=0 or any(value is not True for value in evidence['containment'].values())
                or evidence['schema']!=1):raise Blocked('advanced_engine_execution_incomplete')
        result.update(status=evidence['status'],code=evidence['code'],tools=[{'tool':row['tool'],'status':row['status'],
            'code':row.get('code'),'checks':len(row.get('checks',[]))} for row in evidence['tools']])
        if mode=='quint' and evidence['tools'][-1].get('witness_itf_hex') is not None:
            text=evidence['tools'][-1]['witness_itf_hex']
            if type(text) is not str or len(text)>131072:raise Blocked('advanced_quint_witness_size')
            put(directory/'opposed.itf.json',bytes.fromhex(text))
        if mode in MODEL_PROFILES:
            result['qualification']=qualify(mode,evidence)
            result['status']='verified'
    except (Blocked,ValueError,KeyError,TypeError) as error:result.update(status='incomplete',reason=str(error))
    put(directory/'grade.json',encoded(result));return result


if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--execute-approved' and sys.argv[2] in ('curvesim',*MODEL_PROFILES):result=collect(sys.argv[2])
    elif len(sys.argv)==5 and sys.argv[1:3]==['--execute-approved','package']:result=collect('package',sys.argv[3],sys.argv[4])
    else:raise Blocked('expected_advanced_engine_action')
    print(json.dumps(result))
