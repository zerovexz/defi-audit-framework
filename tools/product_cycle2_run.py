"""Execute only the prepared cycle-2 workflow pins and preserve original job identities."""
from contextlib import closing
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
import assessment
import assessment_workflow as workflow
from foundation import Blocked
from phase2 import Queue
from product_acceptance import put
from package_preparation import encoded


def run():
    if sys.argv[1:] != ['--execute-approved']:
        raise Blocked('explicit_execution_flag_required')
    inputs = json.loads((ROOT / 'research/product-cycle2/inputs.json').read_bytes())['inputs']
    results = []
    for name in ('cycle2-reserve', 'cycle2-vyper', 'cycle2-vyper-opposed', 'cycle2-native-pair', 'cycle2-solana'):
        approval = inputs[name]['workflow']
        marker = ROOT / f'research/product-cycle2/acceptance/{name}-identity.json'
        queue = Queue(ROOT / 'runs/queue.sqlite3')
        with closing(queue.db):
            if marker.exists():
                saved = json.loads(marker.read_bytes())
                if saved['approval'] != approval:
                    raise Blocked('saved_approval_changed')
                identity = saved['workflow_id']
            else:
                identity = workflow.start(ROOT, queue, approval['path'], approval['sha256'], assessment.attach_scope)
                put(marker, encoded({'approval': approval, 'workflow_id': identity}))
            workflow.execute(ROOT, queue, identity, assessment.execute, assessment.attach_scope)
            result = workflow.report(ROOT, queue, identity, lambda job: assessment.report(queue, job))
            for job in {row['job'] for row in result['packages'].values()}:
                assessment.publish_export(ROOT, job, assessment.report(queue, job))
            put(ROOT / f'research/product-cycle2/acceptance/{name}.json', encoded(result))
            summary = {'name': name, 'workflow_id': identity, 'counts': result['analysis']['status_counts'],
                       'conclusion': result['conclusion'], 'packages': result['packages']}
            results.append(summary)
            print(json.dumps({'name': name, 'id': identity, 'counts': summary['counts'],
                              'jobs': {key: value['job'] for key, value in result['packages'].items()}}), flush=True)
    put(ROOT / 'research/product-cycle2/acceptance/index.json', encoded({'schema': 1, 'workflows': results}))


if __name__ == '__main__':
    run()
