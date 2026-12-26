"""Versioned entry for exactly two reviewed model profiles; legacy worker bytes stay intact."""
import json
from pathlib import Path
import time

from defensive_models import verify


def execute(invoke, version):
    catalog = json.loads(Path('/models/catalog.json').read_bytes())
    plan = json.loads(Path('/models/selection.json').read_bytes())
    start = time.monotonic()
    checks = verify(catalog, plan['modules'])
    tools = [{'tool': 'fraction-models', 'status': 'completed' if checks else 'skipped',
              'checks': checks, 'wall_ms': round((time.monotonic() - start) * 1000, 3)}]
    if not checks:
        tools[0]['code'] = 'no_applicable_reference_checks'
    elif not all(item['expected'] for item in checks):
        tools[0]['status'] = 'failed'
    if plan == {'modules': ['R'], 'engines': ['quint']}:
        from advanced_quint_worker import simulate
        tools.append(simulate(invoke))
    elif plan == {'modules': ['Q'], 'engines': ['circuit', 'circom-proof']}:
        from deep_models import circuit
        from advanced_crypto_worker import execute as prove
        compiler = circuit(invoke, version)
        tools.extend((compiler, prove(invoke, compiler)))
    else:
        return {'status': 'blocked', 'code': 'advanced_model_profile_not_admitted', 'tools': tools,
                'model_selection': plan, 'solver_disagreements': []}
    good = all(row['status'] == 'completed' or row.get('code') == 'no_applicable_reference_checks'
               for row in tools)
    return {'status': 'completed' if good else 'failed',
            'code': 'model_suite_verified' if good else 'model_suite_incomplete',
            'tools': tools, 'model_selection': plan, 'solver_disagreements': []}
