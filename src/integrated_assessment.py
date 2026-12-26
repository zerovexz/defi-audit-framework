"""Connect passive package preparation, approved execution and evidence reconciliation."""
from contextlib import closing
from hashlib import sha256
import json
import re
import time

import assessment_reconciliation
import complete_state
from foundation import Blocked, bounded_read, local_path
import ingestion
import package_preparation
from package_preparation import encoded
from package_gate import unique_fields
import spec_library
import defensive_catalog
import verification
import verification_sources


RUNTIME_PROFILES = {
    'vyper': ('Compile the pinned Vyper settlement closure and measure the fixed Forge recorder.',
              ('vyper0.4.3', 'forge1.7.1', 'fixed-settlement-recorder')),
    'native-go': ('Measure the Go processor on the approved accounting data through the pinned paired runtime.',
                  ('native-admitted', 'fixed-go-rust-processors')),
    'native-rust': ('Measure the Rust processor on the approved accounting data through the pinned paired runtime.',
                    ('native-admitted', 'fixed-go-rust-processors')),
    'solana-system': ('Measure the pinned LiteSVM native System Program transfer profile.',
                      ('litesvm0.15.2', 'system-program4.1.2')),
}


def typed_observation(alias, job, route, check, source_bound, export):
    identifier = alias + '-' + check['id']
    tool = verification_sources.ROUTES[route][0]
    dependencies = ([f'forge:{job}', 'solc0.8.30'] if route == 'solidity'
                    else [f'{tool}:{job}', *RUNTIME_PROFILES[route][1]])
    status = {'satisfied': 'pass', 'violated': 'violation', 'unsupported': 'unsupported'}
    return {'id': identifier, 'question': identifier,
            'method': 'typed_reference_comparison', 'kind': 'runtime',
            'status': status.get(check['status'], 'incomplete'), 'claim': check['assumptions'],
            'witness': str({key: check[key] for key in ('left', 'right', 'unit', 'reason') if key in check}),
            'evidence': [export], 'dependencies': dependencies,
            'source_bound': source_bound, 'spec_bound': True}


def assessment_records(alias, item, checks, export):
    observations, questions = [], []
    for check in checks:
        if (check['package'] != alias or check['purpose'] != 'assessment'
                or check['status'] == 'not_applicable'):
            continue
        observation = typed_observation(alias, item['job'], item['route'], check,
                                        item.get('artifact_verified') is True, export)
        observations.append(observation)
        questions.append({'id': observation['question'], 'requirement': check['requirement'],
                          'scope': check['limit'], 'assumptions': [check['assumptions']],
                          'unsupported': [check['reason']] if check['status'] == 'unsupported' else []})
    return observations, questions


def pin(root, path):
    return {'path':path,'sha256':sha256(bounded_read(local_path(root,path),4*1024*1024)).hexdigest()}


def preview(root, path, digest, state_reference=None, state_pin=None):
    prepared, recipe, policy = package_preparation.preview(root,path,digest)
    if bool(state_reference) != bool(state_pin):
        raise Blocked('integrated_complete_state_pin_required')
    route = recipe['route']
    if state_reference and route != 'solidity':
        raise Blocked('integrated_complete_state_requires_solidity')
    if state_reference and any(check['id'] == 'full-state' for check in policy['checks']):
        raise Blocked('integrated_complete_state_check_id_conflict')
    full = complete_state.read(root,state_reference,state_pin) if state_reference else None
    inventory = ingestion.inventory(root,recipe['source']) if recipe['source'] else None
    catalog = {r['id']:r for r in spec_library.latest(root)['requirements']}
    catalog.update({r['id']:r for r in defensive_catalog.gaps(root)['gaps']})
    requirements = []
    for rid in sorted({r['requirement'] for r in policy['checks']}):
        entry = catalog[rid]
        requirements.append({'id':rid,'basis':'explicit_supplied_assertion_interface',
            'catalog_scope':entry.get('limitations',entry.get('acceptance')),
            'applicability':'requires_review_of_these_package_assumptions',
            'checks':[r['id'] for r in policy['checks'] if r['requirement'] == rid]})
    methods = [
        {'method':'source_inventory','status':'selected','contribution':'Declarations and import closure, without semantic architecture claims.',
         'dependencies':['approved-source-map']},
        {'method':'concrete_execution','status':'selected','contribution':'Original source calls, outcomes and state observations under the approved recorder.',
         'dependencies':['solc0.8.30','forge1.7.1','approved-recorder']},
        {'method':'typed_reference_comparison','status':'selected','contribution':'Independent supplied mathematical expectations and unit checks against original measurements.',
         'dependencies':['same-forge-execution','explicit-interface']},
        {'method':'complete_state_comparison','status':'selected' if full else 'specification_required',
         'contribution':'All16 fields before/after every supplied action, including individual claims and liabilities.',
         'dependencies':['same-forge-execution','explicit-full-state-reference']},
    ]
    if route != 'solidity':
        contribution, dependencies = RUNTIME_PROFILES[route]
        methods[0] = dict(method='source_inventory', status='selected' if inventory else 'not_selected',
                          contribution='Passive supplied package and dependency metadata.',
                          dependencies=['approved-package-inputs'] if inventory else [])
        methods[1] = dict(method='concrete_execution', status='selected',
                          contribution=contribution, dependencies=list(dependencies))
        methods[2] = dict(method='typed_reference_comparison', status='selected',
                          contribution='Compare the checked runtime readings with the explicit typed interface.',
                          dependencies=[verification_sources.ROUTES[route][0], 'explicit-interface'])
        methods[3] = dict(method='complete_state_comparison', status='not_selected',
                          contribution='The complete-state recorder applies to the approved Solidity profile.',
                          dependencies=[])
    for name,reason in (
        ('static_security','Source inventory is available; detector policy/source entry must be separately approved.'),
        ('stateful_fuzzing','This route replays explicitly approved seeded sequences; no adaptive on-runtime fuzzer is admitted.'),
        ('symbolic_verification','Requires a source-compatible harness and stated solver domain; existing pilot is not generic.'),
        ('mutation_testing','Requires explicitly approved source mutations and observable expected behavior.'),
        ('financial_simulation','Only the supplied scenarios are selected; existing simulation models do not establish source equivalence.'),
        ('temporal_verification','Requires a separately bound temporal model and implementation relation.'),
        ('independent_ai_review','Optional separate advisory with pinned packet; no provider request in automatic execution.')):
        methods.append({'method':name,'status':'not_selected','contribution':reason,'dependencies':[]})
    if prepared['status'] == 'unsupported':
        for method in methods:
            if method['method'] != 'source_inventory' and method['status'] == 'selected':
                method['status'] = 'unsupported'
    source_files = recipe['files']['sources']
    architecture = {'basis':'passive_text_and_import_inventory','imports':prepared['compatibility'].get('imports',[]),
                    'files':source_files,'declarations':[],'semantic_call_graph':'not_established'}
    if route != 'solidity':
        architecture['basis'] = 'passive_package_and_profile_inventory'
    for name in source_files if route == 'solidity' else ():
        text = bounded_read(local_path(local_path(root,recipe['source']),name),256*1024).decode('utf-8')
        for i,line in enumerate(text.splitlines(),1):
            for kind,symbol in re.findall(r'\b(contract|interface|library|function)\s+([A-Za-z_][A-Za-z_0-9]*)',line):
                architecture['declarations'].append({'path':name,'line':i,'kind':kind,'symbol':symbol})
    result = {'schema':1,'status':prepared['status'],'recipe':prepared['recipe'],
        'preparation':prepared,'inventory':inventory,'architecture':architecture,
        'requirements':requirements,'methods':methods,
        'complete_state_reference':{'path':state_reference,'sha256':state_pin} if full else None,
        'manual_decisions_required':['Review explicit policy and assumptions','Review recorder/source closure and independent expectations',
                                     'Approve this exact preview digest for isolated execution'],
        'unassessed':recipe['unassessed'],'execution_performed':False,'provider_calls':0,'network':False}
    result['approval_sha256'] = verification.assessment_digest(result)
    return result


def immutable(root, path, value):
    target = local_path(root,path)
    raw = encoded(value)
    target.parent.mkdir(parents=True,exist_ok=True)
    if target.exists():
        if bounded_read(target,4*1024*1024) != raw:
            raise Blocked('integrated_existing_publication_differs')
    else:
        with target.open('xb') as stream:
            stream.write(raw)
    return pin(root,path)


def execute(root, path, digest, approval_pin, state_reference=None, state_pin=None, *, queue_only=False):
    import assessment
    import assessment_workflow
    from phase2 import Queue
    import workflow_evidence
    started = time.perf_counter()
    candidate = preview(root,path,digest,state_reference,state_pin)
    if candidate['approval_sha256'] != approval_pin:
        raise Blocked('integrated_exact_preview_approval_required')
    if candidate['status'] != 'ready_for_review':
        raise Blocked('integrated_package_incompatible')
    directory = 'runs/integrated-assessments/'+approval_pin
    immutable(root,directory+'/approval.json',candidate)
    result_path = local_path(root,directory+'/result.json')
    if result_path.exists():
        result = json.loads(bounded_read(result_path,4*1024*1024),object_pairs_hook=unique_fields)
        # Re-read original persisted exports on resume; copied summaries do not become evidence.
        for item in result['exports']:
            if pin(root,item['path']) != item:
                raise Blocked('integrated_original_export_changed')
        return result
    prep = candidate['preparation']
    drafts = package_preparation.prepare(root,path,digest,write=True,preview_pin=prep['preparation_sha256'])
    prepared_at = time.perf_counter()
    queue = Queue(local_path(root,'runs/queue.sqlite3'))
    with closing(queue.db):
        marker = local_path(root,directory+'/workflow.json')
        if marker.exists():
            identity = json.loads(marker.read_bytes())['id']
        else:
            identity = assessment_workflow.start(
                root,queue,drafts['workflow']['path'],drafts['workflow']['sha256'],assessment.attach_scope,
                identity=approval_pin[:32])
            immutable(root,directory+'/workflow.json',{'id':identity,'draft':drafts['workflow']})
        if not queue_only:
            assessment_workflow.execute(root,queue,identity,assessment.execute,assessment.attach_scope)
        _, bindings = assessment_workflow.load(queue,identity)
        jobs = {alias:{key:queue.get(binding['job'])[key] for key in ('id','status','code','attempt')}
                for alias,binding in bindings.items()}
        if queue_only or any(job['status'] in ('pending','running') for job in jobs.values()):
            return {'schema':1,'status':'queued' if queue_only else 'execution_pending',
                    'approval_sha256':approval_pin,'workflow_id':identity,'jobs':jobs,
                    'network':False,'provider_calls':0}
        report = assessment_workflow.report(root,queue,identity,lambda job:assessment.report(queue,job))
        exports, observations, full_grades, questions = [], [], [], []
        for alias,item in report['packages'].items():
            original = assessment.report(queue,item['job'])
            assessment.publish_export(root,item['job'],original)
            export = pin(root,'runs/exports/'+item['job']+'.json')
            exports.append(export)
            package_observations, package_questions = assessment_records(
                alias, item, report['analysis']['checks'], export)
            observations.extend(package_observations)
            questions.extend(package_questions)
            if state_reference:
                try:
                    package = candidate['preparation']['assertion_draft']['packages'][alias]
                    package = dict(package,input_sha256=original['artifact']['input_sha256'])
                    workflow_evidence.checked(original,package,original['scope'],root=root)
                    tool, = [r for r in original['artifact']['observation']['tools'] if r['tool'] == 'forge-package']
                    grade = complete_state.grade(tool,complete_state.read(root,state_reference,state_pin))
                except (Blocked,ValueError,KeyError,TypeError) as error:
                    grade = {'status':'incomplete','reason':str(error),'differences':[]}
                full_grades.append({'package':alias,**grade})
                observations.append({'id':alias+'-full-state','question':alias+'-full-state','method':'complete_state_comparison',
                    'kind':'runtime','status':{'matched':'pass','source_discrepancy':'violation'}.get(grade['status'],'incomplete'),
                    'claim':'Complete independently specified financial state and call outcomes.',
                    'witness':str(grade['differences'][0])[:4000] if grade['differences'] else grade.get('reason','All supplied frames and outcomes match.'),
                    'evidence':[export,{'path':state_reference,'sha256':state_pin}],
                    'dependencies':['forge:'+item['job'],'solc0.8.30','approved-recorder'],
                    'source_bound':item.get('artifact_verified') is True,'spec_bound':True})
                questions.append({'id': alias+'-full-state', 'requirement': 'composition-accounting',
                                  'scope': 'Complete independently specified financial state and call outcomes.',
                                  'assumptions': ['Explicit reviewed state reference and finite domain.'],
                                  'unsupported': []})
    reconciled = assessment_reconciliation.reconcile(observations,questions)
    elapsed = time.perf_counter()-started
    result = {'schema':1,'approval_sha256':approval_pin,'workflow':report,'exports':exports,
        'full_state_grades':full_grades,'reconciled':reconciled,'unassessed':candidate['unassessed'],
        'completion':{'selected_methods':len([m for m in candidate['methods'] if m['status'] == 'selected']),
            'questions':len(questions),'incomplete_questions':sum(q['status'] == 'incomplete' for q in reconciled['questions']),
            'unsupported_methods':[m['method'] for m in candidate['methods'] if m['status'] == 'not_selected']},
        'timing':{'preparation_seconds':round(prepared_at-started,6),'execution_and_grading_seconds':round(time.perf_counter()-prepared_at,6),
                  'total_seconds':round(elapsed,6),'human_active_seconds':None},
        'ai_observations':[],'historical_findings':[],'production_assurance':'not_established'}
    immutable(root,directory+'/result.json',result)
    return result
