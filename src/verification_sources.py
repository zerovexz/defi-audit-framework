"""Read typed quantities from allowlisted, integrity-checked evidence formats."""
import json
import re


ROUTES = {
    "solidity": ("forge-package", "implementation"),
    "vyper": ("vyper-admitted", "implementation"),
    "native-go": ("native-admitted", "implementation"),
    "native-rust": ("native-admitted", "implementation"),
    "formal": ("spec-assurance", "formal_model"),
    "state-machine": ("tlc-settlement", "state_machine"),
    "cryptographic": ("reference-proof", "cryptographic_verification"),
    "mathematical": ("fraction-models", "mathematical_reference"),
    'solana-system': ('litesvm', 'implementation'),
    'circuit-proof': ('circom-proof', 'cryptographic_verification'),
}
CASE = re.compile(r"[a-z0-9][a-z0-9_-]{0,47}")
PIN = re.compile(r"[a-f0-9]{64}")


def describe():
    """Publish the existing extraction contract without admitting additional runtimes."""
    profiles = {
        'solidity': ('manifest-approved Solidity with a recorded_relations recorder', ['property row value']),
        'vyper': ('settlement-v1 only; reviewed Custody.vy and Settlement.vy ABIs', ['value']),
        'native-go': ('fixed native_package accounting protocol', ['account-0', 'account-1', 'account-2', 'committed']),
        'native-rust': ('fixed native_package accounting protocol', ['account-0', 'account-1', 'account-2', 'committed']),
        'formal': ('reviewed two-solver specification controls', ['domain_nonempty', 'identity', 'sample']),
        'state-machine': ('fixed settlement temporal model', ['verified', 'distinct', 'queued']),
        'cryptographic': ('fixed multiply and square proof-key bindings', ['accepted']),
        'mathematical': ('reviewed exact-reference controls', ['corrected', 'opposed']),
        'solana-system': ('qualified native System Program only; three synthetic accounts',
                          ['payer-before', 'payer-after', 'recipient-before', 'recipient-after', 'third-before', 'third-after',
                           'fee', 'committed', 'simulation-unchanged']),
        'circuit-proof': ('same-artifact BN254 equation; ephemeral setup with original proof and public replay', ['accepted']),
    }
    return {'schema': 1, 'entrypoint': 'verification.values(report, package_binding)',
            'result': ['status', 'measurements', 'reason'],
            'statuses': ['available', 'incomplete', 'unsupported'],
            'binding_fields': ['project', 'manifest_sha256', 'input_sha256', 'route', 'measurements'],
            'routes': {route: {'tool': tool, 'evidence_kind': kind, 'admitted_profile': profiles[route][0],
                               'metrics': profiles[route][1],
                               'measurement_fields': ['property', 'unit', 'origin'] + ([] if route == 'solidity' else ['case', 'metric'])}
                       for route, (tool, kind) in ROUTES.items()},
            'validation': 'Use verification.validate or read_plan before extraction; read reports through assessment.report to check artifact integrity.',
            'units': 'Bound to reviewed assertion units; native balances also require the admitted native_package unit.',
            'admission': 'Source approval and evidence extraction are separate. This registry describes existing bounded routes.'}


def check_measurement(route, record):
    case, metric = record["case"], record["metric"]
    if route == 'solana-system':
        return (case in ('success', 'rollback') and record['property'] == 'P28-SYSTEM-TRANSFER'
                and (metric in ('fee', 'payer-before', 'payer-after', 'recipient-before', 'recipient-after', 'third-before', 'third-after')
                     and record['unit'] == 'lamports' or metric in ('committed', 'simulation-unchanged') and record['unit'] == 'status'))
    if route == 'circuit-proof':
        return (record['property'] == 'Q28-CIRCOM-GROTH16' and case in
                ('valid', 'wrong_public', 'invalid_proof', 'wrong_equation', 'zero', 'field_wrap', 'above_byte')
                and metric == 'accepted' and record['unit'] == 'status')
    if route == "vyper":
        unit = "status" if case in (4, 8, 13, 17) else "settlement-unit"
        return type(case) is int and 1 <= case <= 19 and metric == "value" and record["unit"] == unit
    if route == "mathematical":
        return case is None and metric in ("corrected", "opposed") and record["unit"] == "status"
    if type(case) is not str or not CASE.fullmatch(case):
        return False
    if route in ("native-go", "native-rust"):
        return metric in ("account-0", "account-1", "account-2") or metric == "committed" and record["unit"] == "status"
    if route == "formal":
        return metric == "sample" or metric in ("domain_nonempty", "identity") and record["unit"] == "status"
    if route == "state-machine":
        return ((metric == "verified" and record["unit"] == "status")
                or (metric in ("distinct", "queued") and record["unit"] == "states"))
    return route == "cryptographic" and metric == "accepted" and record["unit"] == "status"


def flag(value):
    if type(value) is not bool:
        raise ValueError
    return int(value)


def extract(route, record, tool):
    case, metric, property_id = record["case"], record["metric"], record["property"]
    if route == 'solana-system':
        row, = [item for item in tool['checks'] if item['property'] == property_id and item['control'] == case]
        if metric == 'simulation-unchanged':
            return flag(row['simulation_unchanged'])
        if metric == 'fee':
            return row['result']['fee']
        if metric == 'committed':
            return flag(row['result']['outcome'] == 'ok')
        role, phase = metric.split('-')
        import litesvm_evidence
        account, = [item for item in row[phase] if item['address'] == litesvm_evidence.ACCOUNTS[role]
                     and item['owner'] == litesvm_evidence.OWNER]
        return account['lamports']
    if route == 'circuit-proof':
        row, = [item for item in tool['checks'] if item['property'] == property_id and item['control'] == case]
        if row['outcome'] not in ('verified', 'pairing_rejected', 'unsatisfied_constraint_0'):
            return None
        return flag(row['outcome'] == 'verified')
    if route == "vyper":
        if property_id != "P25-VYPER-SETTLEMENT":
            return None
        row, = (item for item in tool["observations"] if item["row"] == case)
        return row["value"]
    rows = (item for item in tool["checks"] if item["property"] == property_id)
    if route.startswith("native"):
        row, = (item for item in rows if item.get("case") == case and "observed" in item)
        value = row["observed"][route.removeprefix("native-")]
        if isinstance(value, dict):
            status, balances = value["status"], value["balances"]
        else:
            status, balances = value
        if status not in ("committed", "cancelled", "rejected") or type(balances) is not list or len(balances) != 3:
            return None
        if not all(type(n) is int and 0 <= n < 2**64 for n in balances):
            return None
        return flag(status == "committed") if metric == "committed" else balances[int(metric[-1])]
    if route == "mathematical":
        row, = rows
        return flag(row["corrected" if metric == "corrected" else "incorrect"])
    row, = (item for item in rows if item["control"] == case)
    if route == "formal":
        def solver_verdicts(key):
            entries = row[key]
            if ({entry["solver"] for entry in entries} != {"z3", "cvc5"} or len(entries) != 2
                    or any(entry["status"] != "completed" for entry in entries)):
                raise ValueError
            verdicts = {entry["verdict"] for entry in entries}
            if len(verdicts) != 1 or not verdicts <= {"sat", "unsat"}:
                raise ValueError
            return verdicts.pop()

        domain = solver_verdicts("domain")
        if metric == "domain_nonempty":
            return flag(domain == "sat")
        if domain != "sat":
            return None
        if metric == "identity":
            return flag(solver_verdicts("identity") == "unsat")
        sample = row["sample_result"]
        if row["unit"].replace("_", "-") != record["unit"]:
            return None
        return int(sample) if isinstance(sample, str) and re.fullmatch(r"[0-9]{1,78}", sample) else None
    if route == "state-machine":
        if row["status"] != "completed" or row["verdict"] not in ("verified", "incorrect_invariant_rejected"):
            return None
        if metric == "verified":
            return flag(row["verdict"] == "verified")
        return row["state_counts"][metric]
    return flag(row["accepted"])


def model_values(report, pack):
    scope = report.get("scope", {})
    route = pack["route"]
    tool_name, _ = ROUTES[route]
    nested = {"vyper": "vyper_package", "native-go": "native_package", "native-rust": "native_package"}.get(route)
    source_pin = scope.get(nested, {}).get("sha256") if nested else scope.get("manifest_sha256")
    if (scope.get("type") != "model_suite" or scope.get("network") is not False
            or scope.get("project") != pack["project"] or source_pin != pack["manifest_sha256"]):
        return "unsupported", {}, "package_binding_mismatch"
    artifact = report.get("artifact", {})
    if report.get("status") != "completed" or report.get("artifact_verified") is not True:
        return "incomplete", {}, "verified_completed_artifact_required"
    evidence = artifact.get("observation")
    if artifact.get("input_sha256") != pack["input_sha256"] or not isinstance(evidence, dict):
        return "unsupported", {}, "input_pin_mismatch"
    tools = [item for item in evidence.get("tools", []) if item["tool"] == tool_name and item["status"] == "completed"]
    if len(tools) != 1:
        return "incomplete", {}, "verified_evidence_route_required"
    tool = tools[0]
    if route in ('solana-system', 'circuit-proof'):
        try:
            validate_qualified_tool(route, tool, evidence)
        except (ValueError, KeyError, TypeError):
            return 'incomplete', {}, 'qualified_raw_evidence_mismatch'
    if route == "vyper":
        if (scope["vyper_package"]["profile"] != "settlement-v1"
                or tool.get("manifest_sha256") != source_pin
                or tool.get("verified_component_abis") != ["Custody.vy", "Settlement.vy"]
                or set(tool.get("component_bytecode_sha256", {})) != {"Custody.vy", "Settlement.vy"}
                or any(not PIN.fullmatch(pin) for pin in tool["component_bytecode_sha256"].values())):
            return "incomplete", {}, "component_abi_or_digest_unverified"
    if route.startswith("native") and tool.get("specification_sha256") != source_pin:
        return "incomplete", {}, "native_manifest_mismatch"
    if route == "cryptographic":
        keys = tool.get("proof", {}).get("key_sha256", {})
        if set(keys) != {"multiply", "square"} or any(not PIN.fullmatch(pin) for pin in keys.values()):
            return "incomplete", {}, "proof_key_provenance_unavailable"
    output = {}
    for label, record in pack["measurements"].items():
        if (route.startswith("native") and record["metric"] != "committed"
                and record["unit"] != scope["native_package"]["unit"]):
            continue
        try:
            value = extract(route, record, tool)
        except (ValueError, KeyError, TypeError, IndexError):
            continue
        if type(value) is int and 0 <= value < 2**256:
            output[label] = {"value": value, **record}
    return "available", output, None


def validate_qualified_tool(route, tool, evidence):
    if route == 'solana-system':
        import litesvm_evidence
        records, checks = litesvm_evidence.reference()
        if (tool['source'] != {'binary_sha256': litesvm_evidence.BINARY, 'system_program': '4.1.2'}
                or tool['version'] != '0.15.2' or type(tool['exit_code']) is not int or tool['exit_code'] != 0
                or tool['stderr'] or not tool['stdout'].endswith('\n')
                or sorted(tool['stdout'][:-1].split('\n')) != sorted(records.values())
                or json.dumps(tool['checks'], sort_keys=True) != json.dumps(checks, sort_keys=True)):
            raise ValueError('qualified_raw_evidence_mismatch')
    else:
        import circom_proof_evidence as circuit
        compiler, = [row for row in evidence['tools'] if row['tool'] == 'circom-r1cs' and row['status'] == 'completed']
        if (tool['source'] != circuit.BINARIES or [row['tool'] for row in tool['outcomes']] != ['circom-groth16', 'circom-replay']
                or any(row['status'] != 'completed' or type(row['exit_code']) is not int or row['exit_code'] != 0 or row['stderr']
                       for row in [compiler, *tool['outcomes']])):
            raise ValueError('qualified_raw_evidence_mismatch')
        data, replay = [json.loads(row['stdout'], object_pairs_hook=circuit.unique) for row in tool['outcomes']]
        circuit.grade_compiler(compiler, tool, data)
        circuit.grade_controls(tool, data, replay)
