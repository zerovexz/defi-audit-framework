"""Six opposed cohort accounting rules, preserving original recorder and frozen expectations."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'src')]
from product_acceptance import put
from package_preparation import encoded


def prepare():
    source=(ROOT/'assessments/advanced-cohort/contracts/Cohort.sol').read_text();variants={}
    def changed(old,new):
        assert source.count(old)==1
        return source.replace(old,new)
    variants['funding-sign']=changed('paid += a.quantity[i] * rates[i];','paid += _abs(a.quantity[i]) * rates[i];')
    variants['net-maintenance']=changed('result[6] = result[4] + result[5];',
        'result[6] = _abs(a.quantity[0] * prices[0] + a.quantity[1] * prices[1]);')
    variants['close-all']=changed('a.quantity[instrument] = 0;','a.quantity[0] = 0; a.quantity[1] = 0;')
    variants['keeper-floor']=changed('(_abs(quantity) * prices[instrument] + 99) / 100','(_abs(quantity) * prices[instrument]) / 100')
    variants['insurance']=changed('if (payment > insuranceCash) payment = insuranceCash;','// Opposed educational control: omit insurance cap.')
    variants['debt-reset']=changed('a.residualDebt += -a.cash;','a.residualDebt = -a.cash;')
    cases=[]
    for scenario in ('funding-withdrawal','partial-insurance','positive-realization'):
        base=ROOT/f'assessments/advanced-cohort-{scenario}/contracts'
        for control,text in variants.items():
            name=f'advanced-cohort-{scenario}--{control}';destination=ROOT/'assessments'/name/'contracts'
            put(destination/'Cohort.sol',text.encode());put(destination/'Recorder.sol',(base/'Recorder.sol').read_bytes())
            cases.append({'name':name,'scenario':scenario,'control':control,'source_sha256':sha256(text.encode()).hexdigest(),
                'recorder_sha256':sha256((base/'Recorder.sol').read_bytes()).hexdigest(),'reference_changed':False})
    row={'schema':1,'source_sha256':sha256(source.encode()).hexdigest(),'cases':cases,
        'meaning':'All six rules are executed in each independently frozen scenario; a control may be inapplicable to a particular scenario and is not counted as detected there.'}
    put(ROOT/'research/advanced-program/financial/cohort-controls.json',encoded(row));return row


if __name__=='__main__':print(json.dumps(prepare()))
