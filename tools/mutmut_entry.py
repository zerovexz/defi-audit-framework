"""Inside the queue jail only. Generate two reviewed changes, then run isolated pytest sessions."""
from contextlib import redirect_stdout
from hashlib import sha256
import importlib
from importlib.metadata import distributions
from io import StringIO
import json
import os
from pathlib import Path
import sys

PACKAGES = Path('/packages/mutmut')
MODELS = Path('/models')
PINS = {'original': 'ef31b48cae3749f91622f3b5e9c85e6f30d5ec03abf06349bc1f0c34de73dd6d',
        'debit': 'c9800686d65bf17653040c96bff5ed0c33a1a74224c7345d60e7e7f66fd30cab',
        'credit': '2b4c215617cb5700465ff5fee5eceb04dcba1839c082e7dcdb91afd8e144b224'}
TESTS = ('test_debit', 'test_zero_credit', 'test_positive_credit')


def generate():
    from packaging.requirements import Requirement
    from packaging.utils import canonicalize_name
    from mutmut.mutation.file_mutation import create_mutations, deep_replace

    lock = json.loads(Path('/runtime.json').read_bytes())
    installed = list(distributions(path=[str(PACKAGES)]))
    versions = {canonicalize_name(dist.name): dist.version for dist in installed}
    if len(installed) != 19 or versions != {canonicalize_name(w['name']): w['version'] for w in lock['packages']}:
        raise ValueError('unexpected_install')
    for dist in installed:
        for raw in dist.requires or ():
            dep = Requirement(raw)
            extra = 'linkify' if dist.name == 'markdown-it-py' else ''
            if dep.marker is None or dep.marker.evaluate({'extra': extra}):
                if versions.get(canonicalize_name(dep.name), '') not in dep.specifier:
                    raise ValueError('runtime_dependency_mismatch')
    for path in lock['native']:
        module = importlib.import_module(path.split('.')[0].replace('/', '.'))
        if Path(module.__file__) != PACKAGES / path:
            raise ValueError('native_import_origin')
    Path('pyproject.toml').write_text('[tool.mutmut]\nsource_paths = ["arithmetic.py"]\n', encoding='ascii')
    raw = (MODELS / 'arithmetic.py').read_bytes()
    module, mutations, _, _ = create_mutations('arithmetic.py', raw.decode('ascii'))
    variants = {'original': raw}
    for change in mutations:
        name = change.contained_by_top_level_function.name.value
        if name in variants:
            raise ValueError('duplicate_mutation')
        variants[name] = deep_replace(module, change.original_node, change.mutated_node).code.encode('ascii')
    hashes = {name: sha256(data).hexdigest() for name, data in variants.items()}
    if hashes != PINS:
        raise ValueError('unexpected_mutation_source')
    for name, data in variants.items():
        Path(name).mkdir()
        (Path(name) / 'arithmetic.py').write_bytes(data)
    return dict(version=versions['mutmut'], pytest=versions['pytest'], runtime_sha256=lock['runtime_sha256'],
                sources=hashes, native=lock['native'], distributions=len(installed))


def replay(case, suite):
    import pytest

    path = Path('/scratch') / case / 'arithmetic.py'
    if case not in PINS or sha256(path.read_bytes()).hexdigest() != PINS[case]:
        raise ValueError('changed_mutation')
    os.environ['PYTEST_DISABLE_PLUGIN_AUTOLOAD'] = '1'
    sys.path.insert(0, str(path.parent))
    import arithmetic
    if Path(arithmetic.__file__) != path:
        raise ValueError('fixture_origin')
    calls, reports, phases = [], [], []
    active_test = {'name': None}
    functions = {'debit': arithmetic.debit.__code__, 'credit': arithmetic.credit.__code__}

    def record(frame, event, value):
        if event == 'return' and any(frame.f_code is code for code in functions.values()):
            name = next(name for name, code in functions.items() if frame.f_code is code)
            if active_test['name'] is not None:
                calls.append([active_test['name'], name, value])

    class Observer:
        @pytest.hookimpl(wrapper=True)
        def pytest_runtest_call(self, item):
            active_test['name'] = item.name
            try:
                result = yield
            finally:
                active_test['name'] = None
            return result

        @pytest.hookimpl(wrapper=True)
        def pytest_runtest_makereport(self, item, call):
            report = yield
            phases.append((item.name, call.when, report.outcome))
            if call.when == 'call':
                outcome = 'pass' if call.excinfo is None else 'assertion' if call.excinfo.type is AssertionError else 'error'
                details = None if call.excinfo is None else {
                    'exception': call.excinfo.type.__name__,
                    'message': str(call.excinfo.value),
                    'function': call.excinfo.traceback[-1].name,
                    'file': call.excinfo.traceback[-1].path.name,
                }
                reports.append([item.name, outcome] if details is None else [item.name, outcome, details])
            return report

    tests = TESTS[:2] if suite == 'weak' else TESTS
    items = ['/models/arithmetic_suite.py::' + test for test in tests]
    sys.setprofile(record)
    try:
        with redirect_stdout(StringIO()):
            code = pytest.main(['--assert=plain', '-p', 'no:cacheprovider', '-q', *items], plugins=[Observer()])
    finally:
        sys.setprofile(None)
    expected = [(name, phase, 'failed' if phase == 'call' and outcome == 'assertion' else 'passed')
                for name, outcome, *_ in reports for phase in ('setup', 'call', 'teardown')]
    if (phases != expected or any(type(value) is not int for _, _, value in calls)
            or [report[0] for report in reports] != list(tests)
            or any(report[1] == 'error' for report in reports)
            or code != int(any(report[1] == 'assertion' for report in reports))):
        raise ValueError('incomplete_test_session')
    return dict(case=case, suite=suite, module_origin=str(Path(arithmetic.__file__).resolve()),
                module_sha256=sha256(Path(arithmetic.__file__).read_bytes()).hexdigest(),
                function_files={name: code.co_filename for name, code in functions.items()},
                reports=reports, calls=calls, pytest_exit=int(code))


if __name__ == '__main__':
    sys.path.insert(0, str(PACKAGES))
    if sys.argv[1:] == ['generate']:
        result = generate()
    elif len(sys.argv) == 3 and sys.argv[1] in PINS and sys.argv[2] in ('weak', 'strong'):
        result = replay(*sys.argv[1:])
    else:
        raise SystemExit(2)
    print(json.dumps(result, sort_keys=True))
