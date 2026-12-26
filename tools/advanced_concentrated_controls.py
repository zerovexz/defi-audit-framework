"""Preserve the failed recorder and prepare corrected observer plus five policy controls."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'src')]
from package_preparation import encoded
from product_acceptance import put


def prepare():
    original=ROOT/'assessments/advanced-concentrated/contracts'
    target=ROOT/'assessments/advanced-concentrated-corrected/contracts'
    pool=(original/'RangePool.sol').read_bytes();put(target/'RangePool.sol',pool)
    recorder=(original/'Recorder.sol').read_text()
    recorder=recorder.replace('token.approve(spender,type(uint256).max)','token.approve(spender,type(uint64).max)')
    recorder=recorder.replace('        Asset x=new Asset();Asset y=new Asset();\n','')
    recorder=recorder.replace('        x.mint(address(a),10000);x.mint(address(b),10000);x.mint(address(t),10000);\n'
        '        y.mint(address(a),10000);y.mint(address(b),10000);y.mint(address(t),10000);',
        '        Asset x=new Asset(address(a),address(b),address(t));\n'
        '        Asset y=new Asset(address(a),address(b),address(t));')
    put(target/'Recorder.sol',recorder.encode())
    text=pool.decode();variants={}
    def change(old,new):
        assert text.count(old)==1
        return text.replace(old,new)
    variants['stale']=change('activeLiquidity = _liquidity(target, up);','activeLiquidity = 1200;')
    variants['boundary']=change('(p == MID && !up)','(p == MID && up)')
    variants['rounding']=change('s.output = l * SCALE * (q - p) / (p * q);','s.output = _ceil(l * SCALE * (q - p), p * q);')
    variants['gross']=change('reserveY += net;','reserveY += gross;').replace('reserveX += net;','reserveX += gross;')
    variants['beneficiary']=text.replace('transfer(msg.sender, amount)','transfer(msg.sender == lpA ? lpB : lpA, amount)')
    assert variants['beneficiary']!=text
    rows=[]
    for name,value in variants.items():
        destination=ROOT/f'assessments/advanced-concentrated-{name}/contracts'
        for file in ('Asset.sol','Recorder.sol'):put(destination/file,(target/file).read_bytes())
        put(destination/'RangePool.sol',value.encode())
        rows.append({'name':name,'source':destination.relative_to(ROOT).as_posix(),
            'original_sha256':sha256(pool).hexdigest(),'control_sha256':sha256(value.encode()).hexdigest(),
            'recorder_unchanged':True,'reference_unchanged':True})
    record={'schema':1,'prior_failure':{'job':'7efe3ba5ed174a06b95e4bca9262a2f6',
        'kind':'recorder_api_mismatch','details':'Recorder assumed no-argument mintable Asset; proposal supplied named constructor, immutable 90000 supply and u64 allowances.',
        'old_candidate_preserved':True},'correction':'Separate policy-matching fixed 30000 Asset and corrected constructor/approval observer. Fraction expectations unchanged.',
        'controls':rows}
    put(ROOT/'research/advanced-program/financial/concentrated-controls.json',encoded(record));return record


if __name__=='__main__':print(json.dumps(prepare()))
