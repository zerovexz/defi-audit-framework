"""Derive minimal opposed local sources without changing the accepted candidate or expectations."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'),str(ROOT / 'src')]
from package_preparation import encoded
from product_acceptance import put


def prepare():
    original = ROOT / 'assessments/milestone-weighted-lean/contracts'
    variants = {
        'history':('credit[actor][j] = _owed(actor, j);','credit[actor][j] = 0;'),
        'gross':('uint256 net = gross - fee;','uint256 net = gross;')}
    rows = []
    for name,(before,after) in variants.items():
        target = ROOT / ('assessments/milestone-weighted-'+name+'/contracts')
        for file in ('Asset.sol','Recorder.sol'):
            put(target / file,(original / file).read_bytes())
        pool = (original / 'Pool.sol').read_text()
        if pool.count(before)!=1:
            raise ValueError('opposed source anchor differs')
        put(target / 'Pool.sol',pool.replace(before,after).encode())
        rows.append({'name':name,'before':before,'after':after,'expectation':'violated independently frozen financial checks',
            'source_sha256':sha256((target / 'Pool.sol').read_bytes()).hexdigest()})
    put(ROOT / 'research/milestone-weighted/opposed-controls.json',encoded(rows))
    return rows


def traced():
    original=ROOT/'assessments/milestone-weighted-trace/contracts'
    for suffix in ('history','gross'):
        target=ROOT/('assessments/milestone-weighted-trace-'+suffix+'/contracts')
        for name in ('Asset.sol','Recorder.sol'):
            put(target/name,(original/name).read_bytes())
        put(target/'Pool.sol',(ROOT/('assessments/milestone-weighted-'+suffix+'/contracts/Pool.sol')).read_bytes())
    return {'traced_opposed_sources':['history','gross']}


if __name__ == '__main__':
    print(json.dumps(traced() if sys.argv[1:]==['--trace'] else prepare()))
