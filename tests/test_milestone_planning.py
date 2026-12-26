"""Readiness must retain missing specifications, toolchain issues and unsupported capabilities."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest
import tempfile
import json
from hashlib import sha256
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src')]
import assessment_plan
import package_gate
from foundation import Blocked


class PlanningTests(unittest.TestCase):
    def plan(self, **changes):
        row = {'status':'available','missing_dependencies':[],'limitation':'bounded','shared_components':[]}
        inventory = {'languages':['Solidity'],'compiler':{'declared_foundry_solc':'0.8.30'},
            'build_systems':['solc'],'dependencies':{},'sources':[],'tests':[],'manifests':[]}
        scope = {'type':'admitted_package','project':'example','source':'assessments/example',
            'inventory':inventory,'language':'Solidity','capabilities':['compile'],
            'specification':{'checks':[{'property':'TEST'}]}}
        scope.update(changes)
        with patch.object(assessment_plan.engine_results,'describe',return_value={'solc':row,'forge':row,'pashov':row}), \
             patch.object(assessment_plan.spec_library,'latest',return_value={'requirements':[], 'sha256':'0'*64,'version':'1'}), \
             patch.object(assessment_plan.package_compatibility,'inspect',return_value={'status':changes.get('_compatibility','ready')}):
            return assessment_plan.report(ROOT,scope)

    def test_unknown_required_capability_is_not_silently_dropped(self):
        result = self.plan(capabilities=['compile','unimplemented_capability'])
        self.assertEqual(result['status'],'blocked')
        self.assertIn('unimplemented_capability',[x['capability'] for x in result['engine_steps'] if x['status']=='unsupported'])

    def test_missing_financial_specification_blocks_ready(self):
        result = self.plan(specification={},capabilities=['compile','observations'])
        self.assertEqual(result['status'],'blocked')
        self.assertIn('no_approved_property_specification',result['operator_review'])

    def test_declared_compiler_mismatch_blocks_ready(self):
        result = self.plan(inventory={'languages':['Solidity'],'compiler':{'declared_foundry_solc':'0.7.6'},
            'build_systems':['solc'],'dependencies':{},'sources':[],'tests':[],'manifests':[]})
        self.assertEqual(result['status'],'blocked')

    def test_unsupported_executable_language_blocks_ready(self):
        self.assertEqual(self.plan(language='Rust')['status'],'blocked')

    def test_valid_plan_is_ready_with_execution_still_unmeasured(self):
        result = self.plan()
        self.assertEqual(result['status'],'ready')
        self.assertEqual(result['execution_evidence'],'unmeasured')

    def test_intentional_compile_only_has_no_property_requirement(self):
        result=self.plan(specification={},review=None,capabilities=['compile'])
        self.assertEqual(result['status'],'ready')
        self.assertEqual(result['property_checks'],[])

    def test_recorded_relations_without_checks_and_unknown_review_are_blocked(self):
        for review in ('recorded_relations','invented_review'):
            with self.subTest(review=review):
                self.assertEqual(self.plan(specification={},review=review)['status'],'blocked')

    def test_assessment_blocks_incompatibility_already_rejected_by_workflow(self):
        result=self.plan(review='recorded_relations',_compatibility='unsupported')
        self.assertEqual(result['status'],'blocked')
        self.assertIn('incompatible_approved_source_route',result['operator_review'])

    def test_real_gate_compile_only_is_ready_without_forge(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'runs') as directory:
            root=Path(directory);source=root/'assessments/example';(source/'contracts').mkdir(parents=True)
            raw=b'pragma solidity 0.8.30; contract Example {}\n'
            (source/'contracts/Example.sol').write_bytes(raw)
            manifest={'schema':1,'compiler':'0.8.30','build':'solc','source_root':'contracts',
                'sources':{'contracts/Example.sol':sha256(raw).hexdigest()},'tests':{},'review':None,'documentation':{}}
            data=json.dumps(manifest).encode();(source/'assessment.json').write_bytes(data)
            scope=package_gate.make_scope(root,'example','assessments/example',sha256(data).hexdigest())
            row={'status':'available','missing_dependencies':[],'limitation':'bounded','shared_components':[]}
            with patch.object(assessment_plan.engine_results,'describe',return_value={'solc':row,'pashov':row}), \
                 patch.object(assessment_plan.spec_library,'latest',return_value={'requirements':[],'sha256':'0'*64,'version':'1'}):
                result=assessment_plan.report(root,scope)
            self.assertEqual(result['status'],'ready')
            self.assertNotIn('forge',[item['engine'] for item in result['engine_steps']])


if __name__ == '__main__':
    unittest.main()
