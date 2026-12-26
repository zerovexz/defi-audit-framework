"""Expand explicit human-selected accounting relations into the existing typed grammar."""
from foundation import Blocked
import defensive_catalog
import spec_library
import verification


def create(root, template, identifier, requirement, unit, facts, total, assumptions, limit, *, conversion=None):
    if (template not in ('conservation', 'partition', 'rollback', 'conversion')
            or not verification.matches(verification.NAME, unit)
            or type(facts) is not list or not 2 <= len(facts) <= 16
            or any(not verification.matches(verification.NAME, name) or name in verification.RESERVED for name in facts)
            or len(set(facts)) != len(facts)):
        raise Blocked('invalid_accounting_template_inputs')
    if template == 'conservation':
        if not verification.number(total, 2**256):
            raise Blocked('explicit_conservation_total_required')
    elif total is not None or template in ('rollback', 'conversion') and len(facts) != 2:
        raise Blocked('template_argument_mismatch')
    if (template == 'conversion') != (conversion is not None):
        raise Blocked('explicit_conversion_parameters_required')

    def sum_of(names):
        if len(names) == 1:
            return {'fact': names[0]}
        middle = len(names) // 2
        return {'op': 'sum', 'left': sum_of(names[:middle]), 'right': sum_of(names[middle:])}

    left = sum_of(facts) if template == 'conservation' else {'fact': facts[0]}
    right = ({'value': total, 'unit': unit} if template == 'conservation'
             else sum_of(facts[1:]))
    if conversion is not None:
        verification.fields(conversion, ('from_unit', 'numerator', 'denominator', 'rounding', 'basis'))
        left = {'op': 'convert', 'operand': {'fact': facts[0]}, 'unit': unit, **conversion}
    check = {'id': identifier, 'requirement': requirement, 'purpose': 'assessment',
             'assumptions': assumptions, 'limit': limit, 'when': None,
             'assert': {'relation': 'equal', 'left': left, 'right': right}}
    measurements = {name: {'property': f'DRAFT-{index:02}', 'unit': unit, 'origin': 'independent_reference'}
                    for index, name in enumerate(facts, 1)}
    if conversion is not None:
        measurements[facts[0]]['unit'] = conversion['from_unit']
    requirements = {row['id'] for row in spec_library.latest(root)['requirements']}
    requirements.update(row['id'] for row in defensive_catalog.gaps(root)['gaps'])
    verification.validate({'schema': 2, 'description': 'Human-selected accounting relation authoring.',
        'packages': {'draft': {'project': 'draft', 'route': 'solidity', 'manifest_sha256': '0' * 64,
                               'input_sha256': '0' * 64, 'measurements': measurements}},
        'checks': [dict(check, package='draft')]}, requirements)
    return {'schema': 1, 'check': check, 'required_measurements': {name: {'unit': row['unit']} for name, row in measurements.items()},
            'specification_review': 'human_review_required',
            'instructions': 'Bind each fact to its reviewed property/case/metric in the separate interface; review units, applicability and assumptions.',
            'expected_value_origin': 'explicit_operator_input' if template == 'conservation' else 'explicit_operator_relation',
            'jobs_submitted': 0, 'provider_calls': 0, 'network': False}
