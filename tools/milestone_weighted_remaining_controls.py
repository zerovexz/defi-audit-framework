"""Execute every opposed behavior required by the frozen weighted financial specification."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'tools')]
from package_preparation import encoded
from product_acceptance import put


def prepare():
    source=ROOT/'assessments/milestone-weighted-trace/contracts'
    original=(source/'Pool.sol').read_text()
    variants={}
    anchor='        supply = _add64(supply, q);'
    assert original.count(anchor)==1
    variants['entry']=original.replace(anchor,anchor+'''
        // Opposed control: redistribute all historical X fees over current shares.
        index[0] = fees[0] * SCALE / supply;
        checkpoint[lpA][0] = 0; checkpoint[lpB][0] = 0;
        credit[lpA][0] = 0; credit[lpB][0] = 0;''')
    anchor='uint256 retainedX = _sqrtFloor(k / nextInput);'
    assert original.count(anchor)==1
    variants['reverse']=original.replace(anchor,
        'uint256 retainedX = (reserve[0] * reserve[1] + nextInput - 1) / nextInput;')
    anchor='        require(output >= minOut, "slippage");'
    assert original.count(anchor)==1
    variants['rollback']=original.replace(anchor,'''        // Opposed control: report a zero-output logical failure but retain debit.
        // EVM REVERT would roll back atomically; this intentionally omits REVERT.
        if (output < minOut) {
            require(_asset(asset).transferFrom(msg.sender, address(this), gross), "take");
            return 0;
        }''')
    start=original.index('    function claim(');end=original.index('    function _quote(',start)
    claim=original[start:end]
    assert claim.count('transfer(msg.sender,')==2
    variants['beneficiary']=original[:start]+claim.replace('transfer(msg.sender,',
        'transfer(msg.sender == lpA ? lpB : lpA,')+original[end:]
    rows=[]
    for name,pool in variants.items():
        destination=ROOT/f'assessments/milestone-weighted-trace-{name}/contracts'
        for file in ('Asset.sol','Recorder.sol'):
            put(destination/file,(source/file).read_bytes())
        put(destination/'Pool.sol',pool.encode())
        rows.append({'name':name,'source':destination.relative_to(ROOT).as_posix(),
            'original_sha256':sha256(original.encode()).hexdigest(),'opposed_sha256':sha256(pool.encode()).hexdigest(),
            'reference_changed':False,'recorder_changed':False,
            'meaning':'Logical failure returns zero while committing debit; this does not bypass EVM REVERT.' if name=='rollback' else 'Minimal educational source mutation of the stated financial rule.'})
    put(ROOT/'research/milestone-weighted/remaining-controls.json',encoded(rows))
    return rows


if __name__=='__main__':
    print(json.dumps(prepare()))
