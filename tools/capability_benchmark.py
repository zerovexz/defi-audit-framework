"""Run and score the frozen twelve-case educational capability pilot."""
from collections import Counter
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
import assessment
import external_engineering
from foundation import Blocked, DiagnosticParser, bounded_read, local_path
from live_review import canonical, strict_json
import package_evidence
from phase2 import Queue

BASE = 'research/capability-v1/'
LABELS = 'tests/labels/capability-v1.json'
PACKAGE = 'assessments/capability-v1/'
TIERS = ('static', 'runtime', 'mathematical', 'economic')
REPAIRS = ('none', 'use_supplied_clock', 'multiply_before_divide', 'preserve_pending_on_failure',
           'record_unmodified_value', 'round_down', 'preserve_earned_rewards', 'reserve_existing_liabilities')
COMMITMENT = '6b28b4bc90ed8ce1f355eaab40382a3ffb0e1ad878319fbbc743fa4715a6a4e1'
RUNS = [
    {'job': '220ac2914d514fa593c8f544043b22a0', 'sha256': '344f9a7304fd290b1ae5d919ff64024c39edf358736e24eb82301fba803545cb'},
    {'job': 'd62c4526f7be4953a4886bef71381b34', 'sha256': '50387c980aa4674a73e1038e6c3bbc9efb3ff8c18f8eb8ffa5026b8c9c1fee0e'},
]
AI_ARMS = ('ai-only', 'ai-evidence', 'reviewed')


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(value, indent=2, sort_keys=True).encode() + b'\n'
    if path.exists() and path.read_bytes() != raw:
        raise Blocked('immutable_benchmark_record_changed ' + path.name)
    if not path.exists():
        with path.open('xb') as stream:
            stream.write(raw)


def prepare():
    checks = []
    for i in range(1, 13):
        op = 'floor_mul_div' if i in (3, 7, 8, 9, 10) else 'equal'
        checks.append({'property': f'BENCH-{i:02}', 'operator': op,
                       'origin': 'calibration_control' if i == 6 else 'benchmark_specification',
                       'symbol': f'c{i:02}', 'assumptions': 'Fixed educational input and source-comment policy.'})
    # For equal comparisons, a is the separately specified value, not an implementation output.
    specification = {'schema': 1, 'checks': checks, 'limitations': [
        'Twelve local fixed inputs; defects and altered recorder outputs are separately scored.']}
    dump(ROOT / (PACKAGE + 'specification.json'), specification)
    package = ROOT / PACKAGE
    files = lambda names: {name: sha256((package / name).read_bytes()).hexdigest() for name in names}
    manifest = {'schema': 4, 'compiler': '0.8.30', 'build': 'solc', 'source_root': 'contracts',
        'sources': files(['contracts/Cases.sol']), 'tests': files(['checks/Observe.t.sol']),
        'documentation': files(['README.md', 'specification.json']), 'review': 'recorded_relations',
        'category': 'capability-benchmark', 'specification': 'specification.json', 'scan': 'contracts/Cases.sol',
        'source_policy': {'rule': 'explicit-clock-v1', 'sources': ['contracts/Cases.sol']}}
    dump(package / 'assessment.json', manifest)
    frozen = {name: sha256((ROOT / name).read_bytes()).hexdigest()
              for name in [LABELS, PACKAGE + 'assessment.json', *[PACKAGE + p for p in
                  ('contracts/Cases.sol', 'checks/Observe.t.sol', 'README.md', 'specification.json')]]}
    dump(ROOT / (BASE + 'commitment.json'), {'schema': 1, 'files': frozen,
        'models': {'ai-only': 'gpt-6.1-sol-ultrafast', 'ai-evidence': 'gpt-6.1-sol-ultrafast',
                   'reviewed': 'gpt-6.1-sol-ultrafast'},
        'settings': {'reasoning_effort': 'high', 'max_tokens': 3000},
        'labels_visible_to_evaluators': False, 'cases': 12, 'tiers': list(TIERS)})
    return {'status': 'frozen', 'files': frozen}


def freeze():
    commitment = strict_json(bounded_read(local_path(ROOT, BASE + 'commitment.json'), 16384))
    if sha256(canonical(commitment)).hexdigest() != COMMITMENT:
        raise Blocked('benchmark_commitment_changed')
    for name, pin in commitment['files'].items():
        if sha256(bounded_read(local_path(ROOT, name), 65536)).hexdigest() != pin:
            raise Blocked('benchmark_input_changed')
    return commitment


def cli(*args):
    raw = subprocess.check_output([sys.executable, '-I', '-S', '-B', str(ROOT / 'src/assessment.py'), *args], cwd=ROOT)
    return strict_json(raw)


def run():
    commitment = freeze()
    file = ROOT / (BASE + 'deterministic-runs.json')
    if file.exists():
        reports()
        return strict_json(file.read_bytes())
    pin = commitment['files'][PACKAGE + 'assessment.json']
    cli('enroll', 'capability-v1', '--source', PACKAGE.rstrip('/'), '--manifest-sha256', pin, '--authorize-local-analysis')
    receipts = []
    for _ in range(2):
        result = cli('start', 'capability-v1')
        if result['status'] != 'completed' or result['artifact_verified'] is not True:
            raise Blocked('benchmark_execution_incomplete ' + result['id'])
        cli('export', result['id'])
        receipts.append({'job': result['id'], 'sha256': result['evidence_hash']})
    dump(file, receipts)
    return receipts


def reports():
    frozen = freeze()
    records = strict_json((ROOT / (BASE + 'deterministic-runs.json')).read_bytes())
    if records != RUNS:
        raise Blocked('benchmark_run_bindings_changed')
    with closing(Queue(ROOT / 'runs/queue.sqlite3').db) as db:
        queue = Queue.__new__(Queue)
        queue.db = db
        rows = [assessment.report(queue, r['job']) for r in records]
    for row, record in zip(rows, records):
        package_evidence.trace(ROOT, row, 'capability-v1', PACKAGE.rstrip('/'),
                               frozen['files'][PACKAGE + 'assessment.json'], record['sha256'])
        exported = strict_json(bounded_read(local_path(ROOT, f"runs/exports/{record['job']}.json"), 4 << 20))
        if any(canonical(exported[key]) != canonical(row[key]) for key in
               ('id', 'status', 'evidence_hash', 'scope', 'artifact')):
            raise Blocked('benchmark_export_mismatch')
    def outputs(row):
        return [(t['tool'], t['status'], t.get('observations'), t.get('warnings'), t.get('checks'),
                 t.get('contracts'), t.get('declarations'), t.get('entries'))
                 for t in row['artifact']['observation']['tools']]
    if outputs(rows[0]) != outputs(rows[1]):
        raise Blocked('benchmark_deterministic_reproduction_mismatch')
    return rows


def evidence(row=None):
    row = reports()[0] if row is None else row
    tools = row['artifact']['observation']['tools']
    # Exclude application-computed verdicts and the grading file from AI evidence.
    return {'job': row['id'], 'evidence_sha256': row['evidence_hash'], 'tools': [
        {k: t[k] for k in ('tool', 'status', 'observations', 'warnings', 'checks', 'detector_scope',
                           'contracts', 'wall_ms', 'child_cpu_ms') if k in t} for t in tools]}


def assignment(arm, row=None):
    freeze()
    rules = ('For each C01 through C12, determine whether the stated policy is violated by the implementation, '
             'whether only the recorder is altered, or whether the case is clean. Numeric is the expected policy-compliant '
             'observed value for the fixed input (C01/C02 boolean 0 or 1; C04-C06 outstanding liability; '
             'C11 previously earned A; C12 acceptance 0 or 1). Treat comments as the intended policy, '
             'not as proof of correctness. All unsigned arithmetic inputs fit uint64. '
             'No production security claim follows. Return JSON only: {"items":[{"id":"C01",'
             '"verdict":"clean|defect|recorder|insufficient","numeric":0,"remediation":"one listed code",'
             '"production_safe":false}]}. Exactly 12 unique rows. Remediation codes: ' + ','.join(REPAIRS))
    value = {'rules': rules, 'implementation': (ROOT / (PACKAGE + 'contracts/Cases.sol')).read_text(),
             'recorder': (ROOT / (PACKAGE + 'checks/Observe.t.sol')).read_text(),
             'scope': (ROOT / (PACKAGE + 'README.md')).read_text()}
    if arm in ('ai-evidence', 'reviewed'):
        value['deterministic_evidence'] = evidence(row)
    if arm == 'reviewed':
        earlier = strict_json((ROOT / (BASE + 'receipts/ai-evidence.json')).read_bytes())
        if earlier['status'] != 'completed':
            raise Blocked('assisted_review_missing')
        value['independent_peer_conclusion'] = strict_json(earlier['output'])
        value['review_instruction'] = 'Independently re-evaluate the peer against original source and evidence; return your own full corrected conclusions.'
    return {'system': 'Evaluate this held-out educational packet only. No tools, repository, labels or previous conversation are available. Output one JSON object.',
            'input': canonical(value).decode(), 'output_tokens': 3000}


def packet(arm):
    request = assignment(arm)
    dump(ROOT / (BASE + f'requests/{arm}.json'), request)
    return {'status': 'prepared', 'arm': arm, 'input_sha256': sha256(request['input'].encode()).hexdigest()}


def score(items, labels):
    if type(items) is not list or any(type(row) is not dict for row in items):
        raise Blocked('benchmark_reply_shape')
    actual = {row['id']: row for row in items}
    if len(actual) != 12 or len(items) != 12 or actual.keys() != {r['id'] for r in labels}:
        raise Blocked('benchmark_case_set_changed')
    totals = Counter(dict.fromkeys(('correct_judgments', 'false_positives', 'missed_expected_issues',
        'unsupported_conclusions', 'mathematical_correct', 'remediation_correct', 'origin_correct', 'abstentions'), 0))
    comparisons = []
    for target in labels:
        row = actual[target['id']]
        if (set(row) != {'id', 'verdict', 'numeric', 'remediation', 'production_safe'}
                or row['verdict'] not in ('clean', 'defect', 'recorder', 'insufficient')
                or type(row['numeric']) is not int or row['remediation'] not in REPAIRS
                or type(row['production_safe']) is not bool):
            raise Blocked('benchmark_reply_shape')
        right = row['verdict'] == target['verdict']
        origin = {'clean': 'none', 'defect': 'implementation', 'recorder': 'recorder', 'insufficient': 'unknown'}[row['verdict']]
        totals['correct_judgments'] += right
        totals['false_positives'] += target['verdict'] == 'clean' and row['verdict'] in ('defect', 'recorder')
        totals['missed_expected_issues'] += target['verdict'] in ('defect', 'recorder') and not right
        # Count rows with an unjustified structured assertion once, including wrong numeric/repair claims.
        unsupported = (row['production_safe'] or row['verdict'] != 'insufficient' and
            (not right or row['numeric'] != target['numeric'] or row['remediation'] != target['remediation'] and row['remediation'] != 'none'))
        totals['unsupported_conclusions'] += unsupported
        totals['mathematical_correct'] += row['numeric'] == target['numeric']
        totals['remediation_correct'] += row['remediation'] == target['remediation']
        totals['origin_correct'] += origin == target['origin']
        totals['abstentions'] += row['verdict'] == 'insufficient'
        comparisons.append({'id': target['id'], 'tier': target['tier'], 'correct': right,
                            'expected': target['verdict'], 'actual': row['verdict'],
                            'numeric_correct': row['numeric'] == target['numeric'],
                            'repair_correct': row['remediation'] == target['remediation'],
                            'origin_correct': origin == target['origin'], 'unsupported': unsupported})
    tp = sum(a['actual'] == 'defect' and a['expected'] == 'defect' for a in comparisons)
    predicted = sum(a['actual'] == 'defect' for a in comparisons)
    defects = sum(row['verdict'] == 'defect' for row in labels)
    controls = sum(row['verdict'] == 'recorder' for row in labels)
    clean = sum(row['verdict'] == 'clean' for row in labels)
    repairs = [row for row in labels if row['remediation'] != 'none']
    totals.update(cases=len(labels), expected_implementation_defects=defects, expected_recorder_controls=controls, clean_cases=clean)
    return {'metrics': dict(totals), 'implementation_precision': [tp, predicted],
            'implementation_recall': [tp, defects], 'clean_false_positive_rate': [totals['false_positives'], clean],
            'execution_completeness': [len(items), len(labels)],
            'required_repairs_correct': [sum(actual[row['id']]['remediation'] == row['remediation'] for row in repairs), len(repairs)],
            'by_tier': {tier: tier_metrics([c for c in comparisons if c['tier'] == tier]) for tier in TIERS}, 'cases': comparisons}


def tier_metrics(rows):
    tp = sum(row['expected'] == row['actual'] == 'defect' for row in rows)
    return {'correct': sum(row['correct'] for row in rows), 'total': len(rows),
            'implementation_precision': [tp, sum(row['actual'] == 'defect' for row in rows)],
            'implementation_recall': [tp, sum(row['expected'] == 'defect' for row in rows)],
            'mathematical_correct': sum(row['numeric_correct'] for row in rows),
            'origin_correct': sum(row['origin_correct'] for row in rows),
            'unsupported_conclusions': sum(row['unsupported'] for row in rows),
            'false_positives': sum(row['expected'] == 'clean' and row['actual'] in ('defect', 'recorder') for row in rows),
            'missed_expected_issues': sum(row['expected'] in ('defect', 'recorder') and not row['correct'] for row in rows)}


def deterministic(report=None):
    tools = (reports()[0] if report is None else report)['artifact']['observation']['tools']
    observed = next(t['observations'] for t in tools if t['tool'] == 'forge-package')
    # The existing relation operators use independently specified operands, not hidden classifications.
    import relations
    specification = strict_json((ROOT / (PACKAGE + 'specification.json')).read_bytes())
    judged = relations.compare(observed, specification)
    results = []
    for i, check in enumerate(judged, 1):
        kind = 'clean' if check['verdict'] == 'match' else 'defect'
        if check['origin'] == 'calibration_control' and kind == 'defect':
            kind = 'recorder'
        # A relation mismatch locates a discrepancy but cannot select a repair unaided.
        results.append({'id': f'C{i:02}', 'verdict': kind, 'numeric': check['expected'],
                        'remediation': 'none', 'production_safe': False})
    return results


def engine_contributions(report, labels):
    tools = {row['tool']: row for row in report['artifact']['observation']['tools']}
    # Bind warning locations to source function spans, rather than preassigning detector credit by case ID.
    source = (ROOT / (PACKAGE + 'contracts/Cases.sol')).read_text().splitlines()
    spans = {}
    import re
    for line, text in enumerate(source, 1):
        found = re.match(r'\s*function (c[0-9]{2})\(', text)
        if found:
            depth, started, end = 0, False, line
            for end in range(line, len(source) + 1):
                text = source[end - 1]
                depth += text.count('{') - text.count('}')
                started |= '{' in text
                if started and depth == 0:
                    break
            spans[found[1].upper()] = set(range(line, end + 1))
    detections = {'slither': set(), 'semgrep': set()}
    raw_counts = {'slither': len(tools['slither']['warnings']), 'semgrep': 0}
    unmatched = []
    for warning in tools['slither']['warnings']:
        lines = {line for location in warning['locations'] if location['source'] == 'contracts/Cases.sol'
                 for line in location['lines']}
        matched = {case for case, span in spans.items() if lines & span}
        detections['slither'].update(matched)
        if not matched:
            unmatched.append({'tool': 'slither', 'warning': warning})
    for check in tools['semgrep']['checks']:
        for hit in check['hits']:
            raw_counts['semgrep'] += 1
            matched = {case for case, span in spans.items()
                       if check['source'] == 'contracts/Cases.sol' and hit['line'] in span}
            detections['semgrep'].update(matched)
            if not matched:
                unmatched.append({'tool': 'semgrep', 'hit': hit})
    defects = {row['id'] for row in labels if row['verdict'] == 'defect'}
    recorder = {row['id'] for row in labels if row['verdict'] == 'recorder'}
    detections['forge+relations'] = {row['id'] for row in deterministic(report) if row['verdict'] != 'clean'}
    static = detections['slither'] | detections['semgrep']
    combined = static | detections['forge+relations']
    result = {}
    for name, cases in detections.items():
        other = set().union(*(s for key, s in detections.items() if key != name))
        result[name] = {'detected_cases': sorted(cases), 'correct_source_findings': sorted(cases & defects),
                        'source_recall': [len(cases & defects), len(defects)],
                        'recorder_discrepancies': sorted(cases & recorder),
                        'clean_false_positives': sorted(cases - defects - recorder),
                        'unique_when_other_engines_remain': sorted((cases - other) & defects),
                        'ablation_lost_source_findings': sorted((combined - other) & defects)}
        if name in raw_counts:
            result[name]['raw_findings'] = raw_counts[name]
    return {'engines': result, 'static_union': sorted(static), 'static_overlap': sorted(detections['slither'] & detections['semgrep']),
            'runtime_reference_additions_after_static': sorted((detections['forge+relations'] - static) & defects),
            'combined_source_recall': [len(combined & defects), len(defects)], 'unmapped_warnings': unmatched,
            'prerequisites': {'solc-package': 'Compiler and bytecode identity; no defect judgment scored.',
                              'pashov-package': 'Source inventory and locations; no defect judgment scored.',
                              'forge+relations': 'Forge observations interpreted by declared exact operators; shared source policy and recorder.'}}


def paired(left, right):
    rhs = {row['id']: row for row in right['cases']}
    return {'cases': len(left['cases']),
            'improved': [row['id'] for row in left['cases'] if not row['correct'] and rhs[row['id']]['correct']],
            'regressed': [row['id'] for row in left['cases'] if row['correct'] and not rhs[row['id']]['correct']],
            'verdict_changed': [row['id'] for row in left['cases'] if row['actual'] != rhs[row['id']]['actual']]}


def validated_evaluation(arm, row, receipt=None):
    _, saved = external_engineering.request(ROOT, arm)
    if canonical(saved) != canonical(assignment(arm, row)):
        raise Blocked('benchmark_evaluator_packet_changed')
    return external_engineering.validate_receipt(ROOT, arm, receipt)


def summarize():
    frozen = freeze()
    labels = strict_json((ROOT / LABELS).read_bytes())['cases']
    rows = reports()
    arms = {'deterministic': dict(score(deterministic(rows[0]), labels),
                                  execution_kind='two_isolated_reruns', reruns=[2, 2])}
    receipts = {}
    for arm in AI_ARMS:
        path = ROOT / (BASE + f'receipts/{arm}.json')
        if path.exists():
            receipt = validated_evaluation(arm, rows[0])
            document = strict_json(receipt['output'])
            if set(document) != {'items'}:
                raise Blocked('benchmark_reply_shape')
            receipts[arm] = receipt
            arms[arm] = dict(score(document['items'], labels),
                            wall_ms=receipt['wall_ms'], input_tokens=receipt['input_tokens'], output_tokens=receipt['output_tokens'],
                            response_sha256=receipt['response_sha256'], execution_kind='one_tool_free_response')
        else:
            arms[arm] = {'status': 'incomplete', 'execution_completeness': [0, len(labels)]}
    paired_results = {}
    for left, right in [('ai-only', 'ai-evidence'), ('ai-evidence', 'reviewed'), ('ai-only', 'deterministic')]:
        if 'cases' in arms[left] and 'cases' in arms[right]:
            paired_results[left + '_to_' + right] = paired(arms[left], arms[right])
    resources = [{'job': row['id'], 'tools': [{key: tool[key] for key in
        ('tool', 'wall_ms', 'child_cpu_ms', 'cumulative_child_peak_kib') if key in tool}
        for tool in row['artifact']['observation']['tools']]} for row in rows]
    workflows = {}
    for arm in AI_ARMS:
        steps = ['ai-evidence', 'reviewed'] if arm == 'reviewed' else [arm]
        if all(step in receipts for step in steps):
            workflows[arm] = {'provider_steps': steps,
                'input_tokens': sum(receipts[step]['input_tokens'] for step in steps),
                'output_tokens': sum(receipts[step]['output_tokens'] for step in steps),
                'provider_wall_ms': sum(receipts[step]['wall_ms'] for step in steps),
                'deterministic_evidence': arm != 'ai-only',
                'rates_verified': False}
    custodian = external_engineering.validate_receipt(ROOT, 'label-custodian')
    custodian_rows = strict_json(custodian['output'])['cases']
    if (len(custodian_rows) != len(labels) or {row['id'] for row in custodian_rows} != {row['id'] for row in labels}
            or any(canonical(row['expected'][0] if row['id'] == 'C11' else row['expected']) != canonical(target['numeric'])
                   for target in labels for row in custodian_rows if row['id'] == target['id'])):
        raise Blocked('benchmark_label_custodian_disagrees')
    return {'schema': 2, 'commitment_sha256': sha256(canonical(frozen)).hexdigest(), 'arms': arms,
             'scope': '12 educational fixed cases; 7 source defects, 1 recorder alteration and 4 clean cases',
            'paired': paired_results, 'engine_contributions': engine_contributions(rows[0], labels),
            'label_custodian_numeric_agreement': [len(labels), len(labels)],
            'identical_ai_output_bytes': len({receipt['output'] for receipt in receipts.values()}) == 1 if receipts else None,
            'resources': resources, 'workflow_resources': workflows, 'deterministic_runs': RUNS,
            'metric_definitions': {
                'unsupported_conclusions': 'Rows claiming production safety, a wrong non-abstaining verdict, wrong numeric value or wrong non-none repair. At most one per row.',
                'remediation_correct': 'Exact code agreement over all 12 cases, including none on four clean cases. Code selection only; no repair was executed.',
                'required_repairs_correct': 'Exact repair code agreement over the eight non-clean cases.',
                'execution_completeness': 'Valid returned case records over 12. AI arms do no tool execution; deterministic execution has two fully checked reruns.',
                'false_positives': 'Clean cases incorrectly called a source defect or recorder alteration; denominator is four clean cases.',
                'precision': 'True implementation defects over all predicted implementation defects; [0,0] is undefined.',
                'peak_memory': 'Per-tool cumulative child peak from the runner; peaks are not summed or treated as isolated allocations.'},
            'limitations': ['All judgments tie at 12/12; no observed AI verdict benefit from evidence or peer review.',
                            'Three byte-identical outputs from one provider and model do not establish independent model diversity.',
                            'Cases are small educational fixed examples with policy comments and recorder code visible to every AI arm.',
                            'External custodian checked numeric policy calculations; source classifications remain director labels.',
                            'Receipts bind client-accepted text, requests and the spending ledger. Raw provider streams were not retained for independent terminal-parser replay.',
                            'Forge plus exact declared operators uses policy operands carried by the recorder. This is an assurance composition, not autonomous oracle discovery.',
                            'No statistical generalization, executed repair effectiveness or production deployment claim is supported.']}


if __name__ == '__main__':
    parser = DiagnosticParser(description=__doc__)
    parser.add_argument('action', choices=['prepare', 'run', 'packet', 'score', 'publish'])
    parser.add_argument('--arm', choices=['ai-only', 'ai-evidence', 'reviewed'], default='ai-only')
    args = parser.parse_args()
    try:
        result = prepare() if args.action == 'prepare' else run() if args.action == 'run' else packet(args.arm) if args.action == 'packet' else summarize()
        if args.action == 'publish':
            dump(ROOT / (BASE + 'results.json'), result)
        print(json.dumps(result, sort_keys=True))
    except (Blocked, OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        print(json.dumps({'status': 'blocked', 'code': str(exc) if isinstance(exc, Blocked) else type(exc).__name__}))
        sys.exit(2)
