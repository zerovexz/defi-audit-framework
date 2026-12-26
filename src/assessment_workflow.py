"""Coordinate approved local packages using the existing assessment queue and readers."""
from hashlib import sha256
from collections import Counter
import json
import time
import uuid

from foundation import Blocked
from phase2 import transaction
import verification
import workflow_evidence
import workflow_plan


DDL = '''CREATE TABLE IF NOT EXISTS product_workflow(
    id TEXT PRIMARY KEY, path TEXT NOT NULL, sha256 TEXT NOT NULL, created REAL NOT NULL,
    snapshot TEXT NOT NULL, snapshot_sha256 TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS product_workflow_binding(
    workflow TEXT NOT NULL REFERENCES product_workflow(id), alias TEXT NOT NULL, job TEXT NOT NULL,
    mode TEXT NOT NULL, PRIMARY KEY(workflow,alias));'''


def setup(queue):
    for sql in DDL.split(';'):
        if sql.strip():
            queue.db.execute(sql)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True)


def start(root, queue, path, pin, attach_scope, *, identity=None):
    plan = workflow_plan.read(root, path, pin)
    if any(row['status'] == 'unsupported' for row in plan['packages'].values()):
        raise Blocked('workflow_package_incompatible')
    setup(queue)
    if identity is None:
        identity = uuid.uuid4().hex
    elif not verification.matches(verification.JOB,identity):
        raise Blocked('invalid_workflow_id')
    snapshot = canonical(plan)
    # Save the plan before scheduling; bindings and each original task are then committed atomically.
    with transaction(queue.db):
        snapshot_hash=sha256(snapshot.encode()).hexdigest()
        existing=queue.db.execute('SELECT path,sha256,snapshot,snapshot_sha256 FROM product_workflow WHERE id=?',
                                  (identity,)).fetchone()
        if existing is None:
            queue.db.execute('INSERT INTO product_workflow VALUES(?,?,?,?,?,?)',
                             (identity,path,pin,time.time(),snapshot,snapshot_hash))
        elif tuple(existing)!=(path,pin,snapshot,snapshot_hash):
            raise Blocked('workflow_approval_identity_changed')
    schedule(queue, identity, plan, attach_scope)
    return identity


def schedule(queue, identity, plan, attach_scope):
    existing = {row['alias'] for row in queue.db.execute('SELECT alias FROM product_workflow_binding WHERE workflow=?', (identity,))}
    shared = {(plan['packages'][row['alias']].get('job_kind', 'vault-package'),
               canonical(plan['packages'][row['alias']].get('scope'))): row['job']
              for row in queue.db.execute('SELECT alias,job FROM product_workflow_binding WHERE workflow=? AND mode=?',
                                          (identity, 'execute'))}
    for alias, row in plan['packages'].items():
        if alias in existing:
            continue
        if row['mode'] == 'execute':
            key = (row.get('job_kind', 'vault-package'), canonical(row['scope']))
            if key in shared:
                queue.db.execute('INSERT INTO product_workflow_binding VALUES(?,?,?,?)',
                                 (identity, alias, shared[key], 'execute'))
                continue
            def bind(job, alias=alias, scope=row['scope']):
                attach_scope(queue, job, scope)
                queue.db.execute('INSERT INTO product_workflow_binding VALUES(?,?,?,?)', (identity, alias, job, 'execute'))
            shared[key] = queue.submit(row.get('job_kind', 'vault-package'), row['input_sha256'], on_create=bind)
        else:
            queue.db.execute('INSERT INTO product_workflow_binding VALUES(?,?,?,?)', (identity, alias, row['job'], 'evidence'))


def load(queue, identity):
    if not verification.matches(verification.JOB, identity):
        raise Blocked('invalid_workflow_id')
    row = queue.db.execute('SELECT * FROM product_workflow WHERE id=?', (identity,)).fetchone()
    if row is None or sha256(row['snapshot'].encode()).hexdigest() != row['snapshot_sha256']:
        raise Blocked('workflow_record_unverified')
    plan = json.loads(row['snapshot'])
    bindings = {r['alias']: dict(r) for r in queue.db.execute('SELECT * FROM product_workflow_binding WHERE workflow=?', (identity,))}
    if bindings.keys() - plan['packages'].keys():
        raise Blocked('workflow_job_bindings_mismatch')
    if any(binding['mode'] != plan['packages'][alias]['mode'] for alias, binding in bindings.items()):
        raise Blocked('workflow_binding_mode_mismatch')
    return plan, bindings


def execute(root, queue, identity, execute_job, attach_scope):
    plan, bindings = load(queue, identity)
    current = workflow_plan.read(root, plan['path'], plan['sha256'])
    if canonical(plan) != canonical(current):
        raise Blocked('workflow_approval_changed')
    schedule(queue, identity, plan, attach_scope)
    _, bindings = load(queue, identity)
    executed = set()
    for alias, binding in bindings.items():
        if binding['mode'] == 'execute':
            if binding['job'] in executed:
                continue
            executed.add(binding['job'])
            # The queue handles leases, cancellation and terminal jobs. No terminal failure is retried here.
            try:
                execute_job(queue, root, binding['job'])
            except (Blocked, OSError, ValueError, KeyError, TypeError):
                # Original task status/evidence remains authoritative; independent packages still proceed.
                continue


def report(root, queue, identity, read_job):
    plan, bindings = load(queue, identity)
    original = plan['assertions']
    reports, packages = {}, {}
    for alias, binding in bindings.items():
        request = plan['packages'][alias]
        item = {'job': binding['job'], 'mode': binding['mode'], 'route': original['packages'][alias]['route']}
        try:
            value = read_job(binding['job'])
            item.update(status=value['status'], artifact_verified=value.get('artifact_verified', False),
                        evidence_sha256=value.get('evidence_hash'))
            if value['status'] in ('pending', 'running'):
                reports[alias] = value
            else:
                checked = workflow_evidence.checked(value, original['packages'][alias], request.get('scope'), request.get('evidence_sha256'), root)
                reports[alias] = checked
                observation = value['artifact'].get('observation') or {}
                item['tools'] = [{key: tool[key] for key in ('tool', 'status', 'code', 'wall_ms') if key in tool}
                                 for tool in observation.get('tools', [])]
                item['static_observations'] = [{'tool': tool['tool'], 'warnings': tool.get('warnings', []),
                                                 'checks': tool.get('checks', [])}
                                                for tool in observation.get('tools', []) if tool['tool'] in ('slither', 'semgrep')]
                state, readings, reason = verification.values(checked, original['packages'][alias])
                item['measurements'] = readings
                item['measurement_status'] = state
                item['measurement_reason'] = reason
        except (Blocked, OSError, ValueError, KeyError, TypeError) as exc:
            reports.pop(alias, None)
            item.update(status='incomplete', artifact_verified=False,
                        evidence_error=str(exc) if isinstance(exc, Blocked) and str(exc) else 'workflow_evidence_read_failed')
        packages[alias] = item
    for alias in plan['packages'].keys() - bindings.keys():
        packages[alias] = {'job': None, 'mode': plan['packages'][alias]['mode'], 'status': 'incomplete',
                           'evidence_error': 'job_not_scheduled; explicit workflow-resume can finish admission'}

    analysis_packages, analysis_checks = {}, {}
    for alias in original['packages']:
        subset = dict(original, packages={alias: original['packages'][alias]},
                      checks=[check for check in original['checks'] if check['package'] == alias])
        def available(job, alias=alias):
            if alias not in reports:
                raise Blocked('workflow_evidence_unavailable')
            return reports[alias]
        evaluated = verification.evaluate(subset, {alias: bindings[alias]['job']} if alias in bindings else {}, available)
        analysis_packages.update(evaluated['packages'])
        analysis_checks.update({row['id']: row for row in evaluated['checks']})
    checks = [analysis_checks[check['id']] for check in original['checks']]
    analysis = {'schema': 1, 'review': original['description'], 'packages': analysis_packages, 'checks': checks,
                'status_counts': dict(sorted(Counter(check['status'] for check in checks).items())),
                'ai': 'separate_advisory', 'network': False}
    result = {'schema': 1, 'id': identity, 'description': plan['document']['description'],
              'workflow_sha256': plan['sha256'], 'assertion_plan': plan['document']['assertions'],
              'packages': packages, 'analysis': analysis,
              'conclusion': workflow_evidence.conclusion(analysis, packages, plan['document']['unassessed']),
            'network': False, 'ai': {'status': 'not_requested', 'role': 'separate_advisory'}}
    result['assessment_sha256'] = verification.assessment_digest(result)
    return result
