"""Run explicitly admitted educational native-SVM processors and retain independently graded receipts."""
from datetime import datetime, timezone
from hashlib import sha256
import argparse
import json
from pathlib import Path
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'),str(ROOT / 'tools')]
from foundation import Blocked, bounded_read, local_path
from package_preparation import encoded
from product_acceptance import put
import solana_native
import solana_native_evidence


def run(source,pin):
    entries, approval = solana_native.approve(ROOT,source,pin)
    relative = 'runs/solana-native/' + pin
    build = json.loads(bounded_read(local_path(ROOT,relative + '/build.json'),8192))
    if sha256(bounded_read(local_path(ROOT,relative + '/program'),128 << 20)).hexdigest() != build['binary_sha256']:
        raise Blocked('solana_native_binary_pin_mismatch')
    identity = uuid.uuid4().hex
    directory = ROOT / relative / identity
    inputs = {name:sha256((ROOT / name).read_bytes()).hexdigest() for name in (
        'src/solana_native.py','src/solana_native_evidence.py','tools/solana_native_stage.py',
        'tools/solana_native_worker.py','tools/run_solana_native.sh','tools/build_solana_native.sh','tools/solana_native_graph.py',
        'tools/locks/solana-native-reviewed.json')}
    put(directory / 'request.json',encoded({'source':source,'manifest_sha256':pin,'build':build,'inputs':inputs,
        'created_utc':datetime.now(timezone.utc).isoformat(),'authorization':'approved_isolated_educational_execution'}))
    path = ROOT.as_posix()
    linux = '/mnt/' + path[0].lower() + path[2:]
    try:
        proc = subprocess.run(['wsl.exe','-d','Ubuntu-24.04','-u','root','--','/bin/bash',
            linux + '/tools/run_solana_native.sh',source,pin],capture_output=True,timeout=35)
    except subprocess.TimeoutExpired as error:
        put(directory / 'stdout.json',error.stdout or b'')
        put(directory / 'stderr.txt',error.stderr or b'')
        put(directory / 'collection.json',encoded({'status':'collector_timeout','timeout_seconds':35,
            'partial_output':True,'descendant_termination':'not_established_by_launcher_timeout'}))
        raise Blocked('solana_native_collector_timeout '+str(directory)) from error
    except OSError as error:
        put(directory / 'collection.json',encoded({'status':'spawn_failed','error_type':type(error).__name__}))
        raise Blocked('solana_native_spawn_failed '+str(directory)) from error
    put(directory / 'stdout.json',proc.stdout)
    put(directory / 'stderr.txt',proc.stderr)
    put(directory / 'collection.json',encoded({'status':'returned','returncode':proc.returncode}))
    if proc.returncode != 0 or proc.stderr:
        raise Blocked('solana_native_runtime_failed ' + str(directory))
    try:
        observation = solana_native.parse_json(proc.stdout)
        result = solana_native_evidence.grade(ROOT,observation,source,pin)
    except (Blocked,ValueError,KeyError,TypeError) as error:
        put(directory / 'grade-failure.json',encoded({'status':'blocked','error_type':type(error).__name__,'reason':str(error)}))
        raise
    put(directory / 'grade.json',encoded(result))
    return {'id':identity,'directory':directory.relative_to(ROOT).as_posix(),
        'status':result['status'],'matched_cases':result['matched_cases'],'cases':result['cases'],
        'differences':[{'case':x['case'],'field':x['field']} for x in result['differences']]}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',required=True)
    parser.add_argument('--manifest-sha256',required=True)
    parser.add_argument('--execute-approved',action='store_true',required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.source,args.manifest_sha256)))
