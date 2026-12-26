"""Run the reusable reader against nine previously qualified package bindings, offline."""
from contextlib import closing
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import assessment
from foundation import Blocked, DiagnosticParser, ROOT, local_path
from phase2 import Queue
import verification
import verification_phase25
import verification_sources
import verification_suite


def examples(root, read_job):
    labels = verification_suite.read_labels(root, verification_phase25.LABEL_PIN, verification_phase25.LABEL_FILE)
    plan = verification.read_plan(root, labels['plan'], labels['plan_sha256'])
    rows = []
    for alias, package in plan['packages'].items():
        binding = labels['bindings'][alias]
        report = read_job(binding['job'])
        if report['evidence_hash'] != binding['evidence_sha256']:
            raise Blocked('example_evidence_pin_mismatch')
        state, measurements, reason = verification.values(report, package)
        if state != 'available' or measurements.keys() != package['measurements'].keys():
            raise Blocked('example_measurements_incomplete')
        name, measurement = next(iter(measurements.items()))
        rows.append({'alias': alias, 'project': package['project'], 'route': package['route'],
                     'status': state, 'measurements': len(measurements), 'example': {name: measurement},
                     'job': report['id'], 'sha256': report['evidence_hash']})
    if not {row['route'] for row in rows} <= verification_sources.ROUTES.keys():
        raise Blocked('example_route_set_mismatch')
    return {'schema': 1, 'status': 'verified', 'packages': len(rows), 'routes': len({row['route'] for row in rows}),
            'measurements': sum(row['measurements'] for row in rows), 'examples': rows,
            'scope': 'Extraction compatibility of existing immutable evidence; no new compilation, execution or coverage claim.'}


if __name__ == '__main__':
    DiagnosticParser(description=__doc__).parse_args()
    try:
        queue = Queue(local_path(ROOT, 'runs/queue.sqlite3'))
        with closing(queue.db):
            result = examples(ROOT, lambda job: assessment.report(queue, job))
        print(json.dumps(result, sort_keys=True))
    except (Blocked, OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({'status': 'blocked', 'code': str(exc) if isinstance(exc, Blocked) else 'route_examples_unavailable'}))
        sys.exit(2)
