"""Root graph drift must be rejected independently of unchanged dependency rows."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'src')]
from foundation import Blocked
from solana_native_graph import verify_graph
from litesvm_preflight import REGISTRY


class RootGraphTests(unittest.TestCase):
    def setUp(self):
        self.graph=json.loads((ROOT/'tools/locks/solana-native-linux.json').read_bytes())
        self.root=self.graph['root']
        packages=[];nodes=[]
        for row in self.graph['packages']:
            identity=row['name']+'@'+row['version'];folder=Path('/vendor')/(row['name']+'-'+row['version'])
            packages.append({'id':identity,'name':row['name'],'version':row['version'],'source':REGISTRY,
                'manifest_path':str(folder/'Cargo.toml'),'license':row['license'],'links':row['links'],
                'rust_version':row['rust'],'targets':[{'kind':[kind],'src_path':str(folder/path)} for kind,path in row['targets'].items()]})
            nodes.append({'id':identity,'features':row['features'],'dependencies':row['dependencies']})
        identity=self.root['name']+'@'+self.root['version']
        packages.append({'id':identity,'name':self.root['name'],'version':self.root['version'],
            'source':None,'manifest_path':'/app/Cargo.toml','targets':self.root['targets']})
        nodes.append({'id':identity,'features':[],'dependencies':self.root['dependencies']})
        self.metadata={'packages':packages,'resolve':{'root':identity,'nodes':nodes}}

    def test_revised_root_reuses_identical_pinned_dependency_rows(self):
        verify_graph(self.graph,self.metadata)
        original=json.loads((ROOT/'tools/locks/litesvm-linux.json').read_bytes())
        self.assertEqual(original['packages'],self.graph['packages'])

    def test_missing_root_edge_is_rejected(self):
        self.metadata['resolve']['nodes'][-1]['dependencies']=self.root['dependencies'][:-1]
        with self.assertRaisesRegex(Blocked,'root_mismatch'):
            verify_graph(self.graph,self.metadata)

    def test_root_features_and_extra_build_target_are_rejected(self):
        self.metadata['resolve']['nodes'][-1]['features']=['unreviewed']
        with self.assertRaisesRegex(Blocked,'root_mismatch'):
            verify_graph(self.graph,self.metadata)
        self.metadata['resolve']['nodes'][-1]['features']=[]
        self.metadata['packages'][-1]['targets']=self.root['targets']+[dict(self.root['targets'][0],kind=['custom-build'])]
        with self.assertRaisesRegex(Blocked,'root_mismatch'):
            verify_graph(self.graph,self.metadata)


if __name__=='__main__':
    unittest.main()
