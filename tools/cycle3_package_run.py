"""Measure the actual preparation CLI and execute only its exact approved educational pins."""
from contextlib import closing
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
import assessment
import assessment_workflow
from foundation import Blocked
from phase2 import Queue
from package_preparation import encoded
from product_acceptance import put


CORE = ('src/assessment.py', 'src/package_preparation.py', 'src/specification_authoring.py',
        'src/verification.py', 'src/workflow_plan.py', 'src/workflow_runtime.py',
        'src/assessment_workflow.py', 'src/workflow_evidence.py', 'src/package_gate.py',
        'src/vault.py', 'tools/package_worker.py', 'tools/vault_runner.sh')


def core_pins():
    return {path: sha256((ROOT / path).read_bytes()).hexdigest() for path in CORE}


def invoke(*arguments):
    start = time.perf_counter()
    command = [sys.executable, '-I', '-S', '-B', 'src/assessment.py', *arguments]
    result = subprocess.run(command, cwd=ROOT, capture_output=True, timeout=45)
    if len(result.stdout) > 2 << 20 or result.stderr or result.returncode != 0:
        raise Blocked('cycle3_preparation_command_failed ' + result.stdout[-400:].decode(errors='replace'))
    return json.loads(result.stdout), {'arguments': list(arguments), 'exit_code': result.returncode,
        'wall_ms': round((time.perf_counter() - start) * 1000, 3), 'stdout_sha256': sha256(result.stdout).hexdigest()}


def run():
    if sys.argv[1:] not in (['--execute-approved'], ['--execute-approved', '--additional']):
        raise Blocked('explicit_execution_flag_required')
    additional = '--additional' in sys.argv[1:]
    commitment_name = 'additional-input-commitment.json' if additional else 'input-commitment.json'
    commitment = json.loads((ROOT / 'research/product-cycle3' / commitment_name).read_bytes())
    results = []
    for name, input_record in commitment['inputs'].items():
        receipt_path = ROOT / f'research/product-cycle3/preparation/{name}.json'
        if receipt_path.exists():
            prepared = json.loads(receipt_path.read_bytes())
            if prepared['recipe'] != input_record['recipe']:
                raise Blocked('cycle3_recipe_approval_changed')
        else:
            before = core_pins()
            started = datetime.now(timezone.utc).isoformat()
            recipe = input_record['recipe']
            preview, first = invoke('prepare-package', '--file', recipe['path'], '--sha256', recipe['sha256'])
            if preview['status'] != 'ready_for_review':
                raise Blocked('cycle3_package_not_ready')
            draft, second = invoke('prepare-package', '--file', recipe['path'], '--sha256', recipe['sha256'],
                                   '--write-drafts', '--preview-sha256', preview['preparation_sha256'])
            if draft['jobs_submitted'] != 0:
                raise Blocked('preparation_started_unapproved_job')
            approved, third = invoke('workflow', '--file', draft['workflow']['path'], '--sha256', draft['workflow']['sha256'])
            # Exercise ordinary assertion authoring against one explicitly selected asset ledger.
            _, fourth = invoke('assertion-template', '--template', 'conservation', '--id', 'asset-a-total',
                '--requirement', 'stable-basket-recovery', '--unit', 'asset-a-unit', '--fact', 'reserve-a', '--fact', 'paid-a',
                '--total', '8' if input_record['scenario'] == 'surplus-recovery' else '20',
                '--assumptions', 'No A minting or burning after initialization.', '--limit', 'Selected local asset ledger only.')
            if before != core_pins():
                raise Blocked('package_preparation_changed_core_application')
            paths = [*input_record['source_sha256'], input_record['recipe']['path'], input_record['interface']['path']]
            authored = []
            for path in paths:
                relative = 'assessments/' + name + '/' + path if path in input_record['source_sha256'] else path
                raw = (ROOT / relative).read_bytes()
                authored.append({'path': relative, 'bytes': len(raw), 'lines': len(raw.splitlines()), 'sha256': sha256(raw).hexdigest()})
            prepared = {'schema': 1, 'name': name, 'recipe': recipe, 'started_utc': started,
                'workflow': draft['workflow'], 'preview_sha256': preview['preparation_sha256'],
                'commands': [first, second, third, fourth], 'core_sha256_before': before, 'core_sha256_after': core_pins(),
                'core_changes_for_package': 0, 'jobs_submitted_during_preparation': 0,
                'authored_inputs': authored, 'human_active_preparation_minutes': None,
                'effort_limit': 'Command times and authored artifacts are measured; elapsed development time is not a human usability study.',
                'fixture_specific_work': ['Implementation and operation recorder', 'Independent policy/reference and fact mapping',
                                          'Reviewed assumptions, unit conversion basis, applicability and source/file selection'],
                'generated_artifacts': ['recording-schema.json', 'assessment.json', 'typed assertion plan', 'workflow binding'],
                'compatibility': preview['compatibility'], 'workflow_preview_status': approved['status']}
            put(receipt_path, encoded(prepared))
        marker = ROOT / f'research/product-cycle3/acceptance/{name}-identity.json'
        queue = Queue(ROOT / 'runs/queue.sqlite3')
        with closing(queue.db):
            if marker.exists():
                saved = json.loads(marker.read_bytes())
                if saved['workflow'] != prepared['workflow']:
                    raise Blocked('cycle3_workflow_approval_changed')
                identity = saved['id']
            else:
                approval = prepared['workflow']
                identity = assessment_workflow.start(ROOT, queue, approval['path'], approval['sha256'], assessment.attach_scope)
                put(marker, encoded({'id': identity, 'workflow': approval}))
            assessment_workflow.execute(ROOT, queue, identity, assessment.execute, assessment.attach_scope)
            result = assessment_workflow.report(ROOT, queue, identity, lambda job: assessment.report(queue, job))
            for job in {row['job'] for row in result['packages'].values()}:
                assessment.publish_export(ROOT, job, assessment.report(queue, job))
            put(ROOT / f'research/product-cycle3/acceptance/{name}.json', encoded(result))
            summary = {'name': name, 'id': identity, 'workflow': prepared['workflow'], 'counts': result['analysis']['status_counts'],
                       'conclusion': result['conclusion'], 'jobs': {alias: row['job'] for alias, row in result['packages'].items()}}
            results.append(summary)
            print(json.dumps(summary), flush=True)
    index = 'additional-index.json' if additional else 'index.json'
    put(ROOT / 'research/product-cycle3/acceptance' / index, encoded({'schema': 1, 'workflows': results}))


if __name__ == '__main__':
    run()
