"""Bind real CPI artifacts to the reviewed register contract without changing its code."""
from base64 import b64decode
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from advanced_acceptances import binding, reviewed
import advanced_sbf_cpi as cpi
from foundation import Blocked
from milestone_packets import save
from package_preparation import encoded
from product_acceptance import put
import requirement_register as register

BASE = 'research/advanced-program/register-evidence/cpi-v4b/'
REVIEW = 'adv-register-cpi-evidence-v4b'
OBLIGATION = 'LOCAL-solana-local-accounting'
PUBLICATION = 'research/advanced-program/requirement-register-evidence-v4.json'


def read(reference):
    if binding(reference['path']) != reference:
        raise Blocked('register_provenance_changed ' + reference['path'])
    return json.loads((ROOT / reference['path']).read_bytes())


def document(name, value):
    path = BASE + name + '.json'
    put(ROOT / path, register._canonical(value))
    return binding(path)


def state(accounts):
    # Solana charges the fee payer even on instruction rejection. The separately
    # recorded payer is deliberately outside the instruction rollback projection.
    return {'tracked_nonpayer_accounts': deepcopy(accounts[1:])}


def obligation_row():
    coverage = json.loads((ROOT / 'research/advanced-program/current-coverage.json').read_bytes())
    rows = register.build(ROOT, coverage)['records']
    return next(row for row in rows if row['id'] == OBLIGATION)


def provenance():
    approval, pin = cpi.approval()
    latest = json.loads((cpi.BASE / 'latest.json').read_bytes())
    observation = read(latest['stdout'])
    grade = read(latest['grade'])
    request_path = str(Path(latest['stdout']['path']).with_name('request.json')).replace('\\', '/')
    request = json.loads((ROOT / request_path).read_bytes())
    if (request['approval'] != approval or request['approval_sha256'] != pin
            or observation['binding'] != approval or observation['status'] != 'observed'
            or observation['exit_code'] != 0 or observation['stderr']
            or not observation['containment'] or not all(v is True for v in observation['containment'].values())
            or grade['status'] != 'verified' or grade['differences']):
        raise Blocked('register_original_cpi_execution_incomplete')
    regraded = cpi.grade(observation['stdout'])
    if regraded['status'] != 'verified' or regraded['cases'] != 22 or regraded['same_vm_recoveries'] != 14:
        raise Blocked('register_original_cpi_regrade_failed')
    frozen = read(approval['frozen'])
    host = read(approval['host_build'])
    if binding(host['binary']['path']) != host['binary'] or host['binary'] != approval['bindings']['observer']:
        raise Blocked('register_cpi_observer_binary_changed')
    for path, reference in host['inputs'].items():
        if binding(path) != reference:
            raise Blocked('register_cpi_host_build_changed')
    builds = []
    for source, binary, receipt in (
        ('assessments/advanced-sbf-cpi/src/lib.rs', approval['bindings']['caller'], approval['bindings']['compiler']),
        ('assessments/advanced-sbf-ledger/src/lib.rs', approval['bindings']['callee'],
         binding('runs/advanced-sbf-build/46710c86821f4ca7933e21acaf9ed965/stdout.json'))):
        compiler = read(receipt)
        raw = (ROOT / binary['path']).read_bytes()
        if (binding(binary['path']) != binary or compiler['status'] != 'compiled'
                or type(compiler['exit_code']) is not int or compiler['exit_code'] != 0
                or compiler['source_sha256'] != binding(source)['sha256']
                or compiler['elf_sha256'] != binary['sha256']
                or b64decode(compiler['elf_b64'], validate=True) != raw
                or raw[:6] != b'\x7fELF\x02\x01' or raw[18:20] != b'\x07\x01'
                or compiler['target'] != 'sbpfv1-solana-solana'):
            raise Blocked('register_cpi_compiler_binary_source_mismatch')
        builds.append({'source': binding(source), 'binary': binary, 'compiler_receipt': receipt,
            'compiler': compiler['rustc'], 'target': compiler['target'], 'command': compiler['command']})
    paths = ['research/advanced-program/current-coverage.json', 'src/requirement_register.py',
        'research/advanced-program/requirement-register-v2.json',
        'research/advanced-program/register-acceptance-v2.json',
        'research/advanced-program/solana/cpi/approval.json', request_path,
        'research/advanced-program/solana/cpi/acceptance-batch4.json',
        'tools/locks/solana-native-linux.json', 'specifications/financial/advanced-solana-cpi.md',
        'tools/advanced_register_evidence.py']
    paths += [ref['path'] for ref in (*approval['bindings'].values(), *approval['inputs'].values(),
        approval['host_build'], approval['frozen'], latest['stdout'], latest['grade'], host['binary'],
        *host['inputs'].values())]
    paths += [row[key]['path'] for row in builds for key in ('source', 'binary', 'compiler_receipt')]
    return approval, latest, observation, frozen, regraded, builds, [binding(p) for p in sorted(set(paths))]


def prepare():
    row = obligation_row()
    obligation = row['obligation_sha256']
    approval, latest, observation, frozen, grade, builds, pins = provenance()
    bindings = {'source': builds[0]['source'], 'specification': frozen['policy']}
    shared = {'obligation_sha256': obligation}
    bindings['build'] = document('build', {**shared, 'source_sha256': bindings['source']['sha256'],
        'binary': builds[0]['binary'], 'programs': builds, 'host_build': approval['host_build'],
        'note': 'Both actual retained SBF ELFs match the compiler receipt bytes; not a reproducible-build proof.'})
    bindings['runtime'] = document('runtime', {**shared, 'identity': 'LiteSVM', 'version': '0.15.2',
        'environment': 'isolated Ubuntu-24.04, two explicitly loaded SBF ELFs',
        'admitted_profile': 'owned-two-account-ledger-cpi-pda-v1', 'approval': binding('research/advanced-program/solana/cpi/approval.json'),
        'host_binary': approval['bindings']['observer'], 'dependency_graph': binding('tools/locks/solana-native-linux.json'),
        'containment': observation['containment'], 'original_observation': latest['stdout']})
    bindings['recorder'] = document('recorder', {**shared, 'identity': 'input-only CPI LiteSVM observer',
        'source': binding('fixtures/advanced-sbf-cpi/harness.rs'), 'runtime_sha256': bindings['runtime']['sha256'],
        'host_binary': approval['bindings']['observer'], 'expectations_read_by_recorder': False})
    rows = [json.loads(line) for line in observation['stdout'].splitlines()]
    accepted, rejected, expected = [], [], []
    fee_records = []
    for actual, target in zip(rows, frozen['expected'], strict=True):
        status = 'accepted' if actual['result']['status'] == 'committed' else 'rejected'
        case = actual['id']
        record = {'case': case, 'status': status, 'pre_state': state(actual['before']),
            'post_state': state(actual['after'])}
        (accepted if status == 'accepted' else rejected).append(record)
        expected.append({'case': case, 'status': 'accepted' if target['result']['status'] == 'committed' else 'rejected',
            'post_state': state(target['after'])})
        fee_records.append({'case': case, 'payer_before': actual['before'][0], 'payer_after': actual['after'][0],
            'fee': actual['result']['fee'], 'simulation_persisted': actual['after_simulation'] != actual['before']})
        if target['recovery'] is not None:
            case += '/recovery'
            accepted.append({'case': case, 'status': 'accepted', 'pre_state': state(actual['after']),
                'post_state': state(actual['recovery']['after'])})
            expected.append({'case': case, 'status': 'accepted', 'post_state': state(target['recovery']['after'])})
            fee_records.append({'case': case, 'payer_before': actual['after'][0],
                'payer_after': actual['recovery']['after'][0], 'fee': actual['recovery']['result']['fee']})
    bindings['observations'] = document('observations', {**shared,
        **{key + '_sha256': bindings[key]['sha256'] for key in ('source', 'build', 'runtime', 'recorder')},
        'original_observation': latest['stdout'], 'accepted': accepted, 'rejected': rejected,
        'fee_records': fee_records,
        'projection': 'Every tracked nonpayer account address, owner, native balance, executable flag and data byte. Fee payer charged on rejected execution is separately recorded above; simulation nonpersistence is independently regraded.'})
    bindings['expected'] = document('expected', {**shared, 'origin': 'independent_specification',
        'author': frozen['reference_author'], 'specification_sha256': bindings['specification']['sha256'],
        'original_freeze': approval['frozen'], 'results': expected})
    bindings['grader'] = document('grader', {**shared, 'identity': 'full-account CPI reference comparator',
        'author': 'Local lead, separate from external caller implementation author',
        'source': binding('tools/advanced_sbf_cpi.py'), 'status': 'completed', 'passed': True,
        **{key + '_sha256': bindings[key]['sha256'] for key in ('expected', 'observations', 'specification')},
        'original_grade': latest['grade'], 'regrade': grade})
    bindings['controls'] = document('controls', {**shared,
        **{key + '_sha256': bindings[key]['sha256'] for key in ('expected', 'observations', 'grader')},
        'cases': [{'label': label, 'case': case, 'expected_status': status, 'observed_status': status, 'rationale': reason}
            for label, case, status, reason in (
                ('positive', 'forward', 'accepted', 'Funded transfer through loaded caller and callee.'),
                ('opposed', 'outer-rollback', 'rejected', 'Callee success followed by caller error44 restores all tracked instruction state.'),
                ('opposed', 'signer-boundary', 'rejected', 'Runtime rejects signer privilege escalation.'),
                ('positive', 'pda-signed', 'accepted', 'Caller-derived PDA signs only through invoke_signed.'))]})
    quantities = {'quantity_dimensions': {'ledger_amount': 'internal ledger units', 'lamports': 'native smallest units'},
        'denomination': 'educational ledger units; native lamports recorded separately', 'integer_width': 64,
        'signedness': 'unsigned', 'scale': 1, 'rounding_direction': 'exact', 'tolerance_value': 0,
        'tolerance_units': 'raw integer/account bytes', 'input_domain': {'cases': len(rows),
            'loaded_programs': 2, 'ledger_accounts': 2, 'case_inputs': approval['bindings']['cases'],
            'same_vm_recoveries': grade['same_vm_recoveries']}, 'assumption_satisfiability': 'nonempty'}
    independence = {key: {'status': status, 'basis': basis} for key, status, basis in (
        ('specification', 'independent', 'Policy/reference authored separately from external caller author; expectations frozen before candidate execution.'),
        ('implementation', 'independent', 'External caller implementation author received policy, upstream ABI and callee source, without frozen expected states.'),
        ('solver', 'not_applicable', 'Concrete single LiteSVM execution; no solver or second-runtime proof.'),
        ('recorder', 'shared', 'Local lead authors recorder, expected-state projection and grader; this is not three independent authors.'),
        ('cryptographic_library', 'shared', 'PDA reference uses Python SHA256 and manual decompression predicate; same primitives, no independent cryptographic security proof.'),
        ('grader', 'independent', 'Local reference/grader is separate from external caller source author; shared local specification and recorder authorship disclosed.'))}
    envelope = {**shared, 'schema': 2, 'obligation_id': OBLIGATION, 'verdict': 'verified',
        'evidence_kind': 'runtime_observation', 'bindings': bindings,
        'quantitative_requirements': {key: {'status': 'confirmed', 'value': value,
            'basis': 'Explicit frozen CPI policy and independently regraded complete account observations.'} for key, value in quantities.items()},
        'independence': independence, 'provenance_bindings': pins,
        'limits': ['Finite approved CPI ledger accounting only; no general Solana, Anchor, SPL, lifecycle, cluster or compute-exhaustion claim.',
            'Original local catalog limitations describe its older System Program evidence. This is separate additional evidence of the same unchanged acceptance/assumptions; neither historical publication nor its former profile is rewritten.',
            'Instruction rejection preserves all nonpayer accounts. Native transaction fees are charged on rejection and explicitly retained separately.',
            'Local-lead approval plus digest checks are an integrity boundary, not execution attestation or source equivalence.']}
    reference = document('envelope', envelope)
    checked = register._validate_envelope(ROOT, reference, row)
    if checked['stage'] != 5 or checked['missing']:
        raise Blocked('register_real_envelope_not_stage5')
    paths = ['tools/advanced_register_evidence.py', 'src/requirement_register.py',
        'specifications/financial/advanced-solana-cpi.md', 'tools/advanced_sbf_cpi.py',
        'fixtures/advanced-sbf-cpi/harness.rs', 'assessments/advanced-sbf-cpi/src/lib.rs',
        'assessments/advanced-sbf-ledger/src/lib.rs', latest['stdout']['path'], latest['grade']['path'],
        'research/advanced-program/solana/cpi/acceptance-batch4.json']
    paths += [reference['path'], *[ref['path'] for key, ref in bindings.items() if key not in ('source', 'specification')]]
    return save(REVIEW, 'omni2',
        'ROLE: independent typed-evidence and scope adjudicator.\nSCOPE: first real evidence envelope for '
        'LOCAL-solana-local-accounting using persisted caller/callee ELFs, compiler receipts, original observations '
        'and separately frozen expectations. Reviewed register implementation and v2 publication remain unchanged.\n'
        'OUTPUT: JSON {decisions:{acceptance:accept_bounded|reject|incomplete,typed_evidence:same},blockers:[],'
        'findings:[],limits:[]}. Review actual envelope chain, compiler/source/binary binding checks, original '
        'runtime rather than generated constants, rejected-state projection, explicit native fees, controls, '
        'quantities and independence. Check the exact unchanged obligation in evidence.obligation. Its historical '
        'limitation describes original System Program-only evidence; this new envelope explicitly adds only '
        'the finite approved loaded-CPI profile to the same acceptance and assumptions, with original limitation '
        'and publication retained. Reject misleading scope or grading promotion. No broader taxonomy promotion. '
        'The local lead must separately approve this exact envelope only after this review; shape validation '
        'is not self-approval. Program ELFs are actual local bytes checked against base64 compiler receipts; '
        'raw binary bytes are not included in this text packet, so do not claim you inspected them. '
        '36 observed outcomes include22 primary cases and14 recovery transactions; simulation is not counted '
        'as another transaction. All tracked nonpayer accounts must be identical on rejected execution; fee '
        'payer native fees are recorded independently and still compared by original full grader. '
        'Register reader only checks its declared schema, so the new evidence loader must also reject changed '
        'provenance inputs. Shared local spec/recorder/grader authorship and one runtime are explicit limits.\n'
        'RULES: Do not guess or claim execution. Quote exact supplied source for blockers.\n'
        'BLOCKED: preserve unapproved envelope; no automatic promotion.\nBUDGET:<=950 words.',
        sorted(set(paths)), {'obligation': {key: row[key] for key in
            ('id', 'security_guarantee', 'assumptions', 'limitations', 'obligation_sha256')},
            'local_contract_validation': {'stage': checked['stage'], 'accepted': len(accepted), 'rejected': len(rejected)},
            'actual_compiler_records': builds})


def load():
    _, response, _ = reviewed(REVIEW)
    if response['decisions'].get('typed_evidence') != 'accept_bounded' or response.get('blockers'):
        raise Blocked('register_independent_evidence_veto')
    reference = binding(BASE + 'envelope.json')
    envelope = read(reference)
    for pin in envelope['provenance_bindings']:
        if binding(pin['path']) != pin:
            raise Blocked('register_provenance_changed ' + pin['path'])
    # Regrade from the retained original observation on each explicit live load.
    provenance()
    coverage = json.loads((ROOT / 'research/advanced-program/current-coverage.json').read_bytes())
    value = register.build(ROOT, coverage)
    row, = [row for row in value['records'] if row['id'] == OBLIGATION]
    if row['stage'] != 5 or row['review_missing']:
        raise Blocked('register_approved_evidence_unconfirmed')
    return value


def publish():
    packet, response, review = reviewed(REVIEW)
    if response['decisions'].get('typed_evidence') != 'accept_bounded' or response.get('blockers'):
        raise Blocked('register_independent_evidence_veto')
    reference = binding(BASE + 'envelope.json')
    if packet['files'][reference['path']]['sha256'] != reference['sha256']:
        raise Blocked('register_unreviewed_envelope')
    envelope = read(reference)
    approval = {'schema': 2, 'authority': 'local_lead', 'decision': 'approved',
        'reviewer': 'Local lead after completed independent ' + REVIEW,
        'obligations': {OBLIGATION: {'obligation_sha256': envelope['obligation_sha256'], 'artifacts': [reference]}},
        'independent_review': {'id': REVIEW, **review}, 'limits': envelope['limits']}
    path = ROOT / register.REVIEW_PATH
    if path.exists() and path.read_bytes() != encoded(approval):
        raise Blocked('register_existing_approval_manifest_preserved')
    put(path, encoded(approval))
    value = load()
    value.update(publication_inputs={'coverage': binding('research/advanced-program/current-coverage.json'),
        'implementation': binding('src/requirement_register.py'), 'approval': binding(register.REVIEW_PATH)},
        prior_publication=binding(register.PUBLICATION_PATH), evidence_review={'id': REVIEW, **review},
        evidence_limits=envelope['limits'])
    put(ROOT / PUBLICATION, encoded(value))
    return {'publication': PUBLICATION, 'stage5_local_obligations': 1, 'wider_taxonomy_promotions': 0,
        'accepted_outcomes': len(read(envelope['bindings']['observations'])['accepted']),
        'rejected_outcomes': len(read(envelope['bindings']['observations'])['rejected'])}


if __name__ == '__main__':
    value = {'prepare': prepare, 'publish': publish, 'load': load}[sys.argv[1]]()
    if sys.argv[1] == 'load':
        value = {'stage_counts': value['stage_counts'], 'obligation': OBLIGATION,
            'row': next(row for row in value['records'] if row['id'] == OBLIGATION)}
    print(json.dumps(value))
