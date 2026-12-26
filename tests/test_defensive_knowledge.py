"""Trust and semantic-shape controls for the reviewed-source retrieval boundary."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from foundation import Blocked
import defensive_knowledge as knowledge


def encoded(value):return json.dumps(value,sort_keys=True).encode()


class KnowledgeBoundaryTests(unittest.TestCase):
    def setUp(self):
        temporary=tempfile.TemporaryDirectory();self.addCleanup(temporary.cleanup);self.root=Path(temporary.name)
        def write(path,value):
            data=value if type(value) is bytes else encoded(value)
            destination=self.root/path;destination.parent.mkdir(parents=True,exist_ok=True);destination.write_bytes(data)
            return {'path':path,'sha256':sha256(data).hexdigest()}
        self.write=write
        quote='The lending oracle must validate the configured account owner.'
        source=write('research/public-source.txt',quote.encode());url='https://example.org/defensive-report'
        identity=sha256(url.encode()).hexdigest()[:20]
        self.source={'id':identity,'url':url,'final_url':url,'text':source}
        record={'id':'educational-owner','incident_date':None,'title':'Lending account owner validation',
            'environment':['Solana'],'protocol_family':['lending'],'root_cause':'Reported account-owner validation gap.',
            'attribution':'technical_reported','failed_guarantee':'Derived: lending oracle inputs must authenticate account ownership.',
            'assumptions':[],'remediation':{'status':'derived','text':'Check the configured owner before consuming the value.'},
            'defensive_requirements':['Validate oracle account owner.'],'standards':[],'limitations':['Educational test record only.'],
            'existing_evidence':[],'citations':[{'source_id':identity,'field':'root_cause','quote':quote}]}
        self.record=record;records=write('knowledge/defensive/records.json',{'schema':1,'records':[record]})
        registry=write('knowledge/defensive/sources.json',{'schema':1,'sources':[self.source]})
        implementation=write('src/defensive_knowledge.py',(ROOT/'src/defensive_knowledge.py').read_bytes())
        auth=write('research/omni-resumed/authorization.json',{'scope':'synthetic test only'})
        name='test-independent-review'
        packet=write('research/omni-resumed/packets/'+name+'.json',{'id':name,'provider':'omni2',
            'files':{row['path']:{'sha256':row['sha256']} for row in (records,registry,implementation)}})
        response=write('research/omni-resumed/responses/'+name+'.txt',{'decisions':{'acceptance':'accept_bounded'}})
        receipt=write('research/omni-resumed/receipts/'+name+'.json',{'id':name,'status':'completed','model':'gpt-6.1-sol',
            'provider':'omni2','endpoint':'https://sub.omniai.cc/v1','authorization_sha256':auth['sha256'],
            'packet_sha256':packet['sha256'],'response_sha256':response['sha256']})
        self.index={'schema':1,'decision':'accept_bounded','files':[records],'source_registry':registry,
            'sources':[self.source],'implementation':implementation,'review':{'id':name,'packet':packet,'response':response,'receipt':receipt}}
        write(knowledge.INDEX,self.index)

    def test_query_returns_reviewed_facts_with_sources_not_archive(self):
        result=knowledge.search(self.root,'lending oracle account owner')
        self.assertEqual(result['status'],'matched');self.assertFalse(result['raw_archive_included'])
        self.assertEqual(result['records'][0]['citations'][0]['url'],self.source['url'])
        self.assertEqual(result['records'][0]['implementation_assurance'],'not_established_by_retrieval')

    def test_review_source_and_implementation_tampering_fail_closed(self):
        for path in ('research/public-source.txt','knowledge/defensive/sources.json','src/defensive_knowledge.py'):
            original=(self.root/path).read_bytes();(self.root/path).write_bytes(original+b' ')
            with self.subTest(path=path),self.assertRaises(Blocked):knowledge.load(self.root)
            (self.root/path).write_bytes(original)

    def test_incomplete_receipt_cannot_activate_subset(self):
        review=self.index['review'];path=review['receipt']['path'];receipt=json.loads((self.root/path).read_bytes());receipt['status']='incomplete'
        review['receipt']=self.write(path,receipt);self.write(knowledge.INDEX,self.index)
        with self.assertRaisesRegex(Blocked,'review_veto'):knowledge.load(self.root)

    def test_record_semantics_do_not_follow_quote_presence_alone(self):
        record=dict(self.record);record['remediation']={'status':'unavailable','text':'invented repair'}
        with self.assertRaisesRegex(Blocked,'remediation_text_mismatch'):knowledge.validate_record(self.root,record,{self.source['id']:self.source})
        record=dict(self.record);record['citations']=[dict(record['citations'][0],field='root_cause: plausible')]
        with self.assertRaisesRegex(Blocked,'invalid_citation'):knowledge.validate_record(self.root,record,{self.source['id']:self.source})

    def test_callback_terms_do_not_imply_reentrancy(self):
        self.assertEqual(knowledge.tokens('callback authorization'),['callback','authorization'])
        result=knowledge.search(self.root,'lending oracle account owner',environment='Ethereum')
        self.assertEqual(result['status'],'no_supported_source')

    def test_unknown_document_errors_are_controlled(self):
        self.write(knowledge.INDEX,{'schema':1,'decision':'accept_bounded','files':[{}]})
        with self.assertRaises(Blocked):knowledge.load(self.root)


if __name__=='__main__':unittest.main()
