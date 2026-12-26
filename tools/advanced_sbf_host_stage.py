"""Stage a fixed SBF-loading observer using the existing locked host dependency graph."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'src')]
from foundation import Blocked
from package_preparation import encoded
from product_acceptance import put
from solana_native_graph import verify_graph


def stage(jail):
    for name in ('Cargo.toml','Cargo.lock'):
        (jail/'app'/name).write_bytes((ROOT/'fixtures/solana-native'/name).read_bytes())
    (jail/'app/src/main.rs').write_bytes((ROOT/'fixtures/advanced-sbf/harness.rs').read_bytes())
    (jail/'graph.json').write_bytes((ROOT/'tools/locks/solana-native-linux.json').read_bytes())


def publish(path):
    raw=path.read_bytes()
    if raw[:6]!=b'\x7fELF\x02\x01' or raw[18:20]!=b'\x3e\x00':raise Blocked('sbf_host_binary_invalid')
    inputs={name:sha256((ROOT/name).read_bytes()).hexdigest() for name in
        ('fixtures/advanced-sbf/harness.rs','fixtures/solana-native/Cargo.toml','fixtures/solana-native/Cargo.lock',
         'tools/locks/solana-native-linux.json','tools/build_advanced_sbf_host.sh','tools/advanced_sbf_host_stage.py')}
    identity=sha256(encoded(inputs)).hexdigest();destination=ROOT/'runs/advanced-sbf-host'/identity
    put(destination/'observer',raw)
    result={'schema':1,'status':'built','source_inputs':inputs,'binary_sha256':sha256(raw).hexdigest(),
        'bytes':len(raw),'route':'sbf-elf-litesvm','identity':identity,'host_dependencies':'Existing reviewed LiteSVM 0.15.2 graph',
        'limitations':'Local SBF loading observer only; CPI, Anchor, token programs and cluster equivalence remain separate.'}
    put(destination/'build.json',encoded(result));print(json.dumps(result))


if __name__=='__main__':
    action,argument=sys.argv[1:]
    if action=='stage':stage(Path(argument))
    elif action=='publish':publish(Path(argument))
    elif action=='verify':
        graph=json.loads(Path(argument).read_bytes());metadata=json.load(sys.stdin)
        verify_graph(graph,metadata)
    else:raise Blocked('sbf_host_stage_action')
