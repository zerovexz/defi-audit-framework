"""Compare unchanged and versioned adapters on independently specified missing-evidence controls."""
import importlib.util
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import ModuleType,SimpleNamespace
from unittest.mock import Mock,patch

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'tools')]
from product_acceptance import put
from package_preparation import encoded


def load(path):
    spec=importlib.util.spec_from_file_location('contribution_'+path.stem+str(len(str(path))),path)
    module=importlib.util.module_from_spec(spec)
    amm=ModuleType('amm_worker');amm.measured=lambda invoke,name,args,timeout:invoke(name,args,timeout)
    resource=ModuleType('resource');resource.RUSAGE_CHILDREN=0
    resource.getrusage=lambda _:SimpleNamespace(ru_utime=0,ru_stime=0,ru_maxrss=0)
    pashov=ModuleType('pashov_entry_points');pashov.entry_points=lambda _:[]
    with patch.dict(sys.modules,{'amm_worker':amm,'resource':resource,'pashov_entry_points':pashov}):spec.loader.exec_module(module)
    return module


def package(module,stage,status):
    with TemporaryDirectory() as temp:
        root=Path(temp);(root/'A.sol').write_text('contract A {}')
        plan={'sources':['A.sol'],'tests':[],'manifest_sha256':'0'*64,'review':None}
        if stage=='scan':plan['scan']='A.sol'
        else:plan['layout']={'upgrades_core':stage=='upgrades-core'}
        (root/'assessment.json').write_text(json.dumps(plan));module.PACKAGE=root
        module.compile_package=lambda *_:{'tool':'solc-package','status':'completed'}
        module.inventory=lambda *_:{'tool':'pashov-package','status':'completed'}
        layout=ModuleType('package_layout')
        layout.execute=lambda *_:[{'tool':'solc-package-layout','status':status if stage=='layout' else 'completed'},
            *([{'tool':'upgrades-core','status':status}] if stage=='upgrades-core' else [])]
        with patch.dict(sys.modules,{'package_layout':layout}):
            return module.execute(None,lambda *_:'0.8.30',lambda *_args,**_kw:{'tool':'slither','status':status})['status']


def curve_empty(module):
    with TemporaryDirectory() as temp:
        root=Path(temp);source=root/'input.json';source.write_text('{"cases":[]}')
        module.MODEL=source
        output={'tool':'curvesim','status':'completed','exit_code':0,'stdout':'{"observations":[]}'}
        with patch.object(module.Path,'is_file',return_value=True),patch.object(module.Path,'is_dir',return_value=True):
            return module.execute(lambda *_:dict(output))['status']


def measure():
    rows=[]
    for stage in ('layout','upgrades-core','scan'):
        for status in ('failed','timed_out','skipped','unavailable'):
            old=package(load(ROOT/'tools/package_worker.py'),stage,status)
            new=package(load(ROOT/'research/advanced-program/engine-proposals/package_worker.py'),stage,status)
            rows.append({'case':stage+'-'+status,'expected':'failed','baseline':old,'versioned':new,
                'contribution':old=='completed' and new=='failed'})
    old=curve_empty(load(ROOT/'tools/curve_fee_worker.py'))
    new=curve_empty(load(ROOT/'research/advanced-program/engine-proposals/curve_fee_worker.py'))
    rows.append({'case':'empty-financial-corpus','expected':'failed','baseline':old,'versioned':new,'contribution':old=='completed' and new=='failed'})
    result={'schema':1,'cases':rows,'prevented_incorrect_completions':sum(row['contribution'] for row in rows),
        'mode':'Local adapter contract controls with explicit process doubles; not upstream compiler/simulator observations.',
        'upstream_runtime_acceptance':['runs/advanced-engine/0682ac691ce04f289dcc257a0f18a220/grade.json',
            'runs/advanced-engine/329dad4698234a86b30dfe5e7973a510/grade.json']}
    put(ROOT/'research/advanced-program/engines/contribution.json',encoded(result));return result


if __name__=='__main__':print(json.dumps(measure()))
