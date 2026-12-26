"""Strict bounded settlement_gate ITF witness validation; not a model checker.

Accepted envelope: vars, states, and optional object-valued #meta. State
metadata is optional; if indices occur, every state must have its zero-based
contiguous index. Metadata is otherwise opaque. Duplicate keys, booleans,
floating-point JSON numbers, and nonstandard JSON constants are rejected.
The supported execution bound is the recorder's four steps.
"""
from hashlib import sha256
import json


VARIABLES = ("available", "pending", "settled")
CLAIMS = frozenset((0, 1))
CASH_DOMAIN = frozenset(range(4))
MAX_STEPS = 4
MAX_TRACE_BYTES = 65536


class TraceValidationError(ValueError):
    """An input is not an accepted bounded opposed witness."""


def _require(condition, code):
    if not condition:
        raise TraceValidationError(code)


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        _require(key not in result, "duplicate_json_key:" + key)
        result[key] = value
    return result


def _reject_number(text):
    raise TraceValidationError("non_integer_json_number")


def _json_integer(text):
    _require(len(text) <= 20, "oversized_json_integer")
    return int(text)


def _decode(raw):
    _require(type(raw) is bytes, "trace_must_be_bytes")
    _require(0 < len(raw) <= MAX_TRACE_BYTES, "trace_size_out_of_bounds")
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object,
                           parse_constant=_reject_number, parse_float=_reject_number,
                           parse_int=_json_integer)
    except TraceValidationError:
        raise
    except (UnicodeError, ValueError, RecursionError) as error:
        raise TraceValidationError("malformed_json") from error
    stack = [value]
    while stack:
        item = stack.pop()
        _require(type(item) is not bool, "boolean_not_allowed")
        if type(item) is dict:
            stack.extend(item.values())
        elif type(item) is list:
            stack.extend(item)
    return value


def _integer(value, domain):
    _require(type(value) is dict and set(value) == {"#bigint"}, "invalid_integer_tag")
    text = value["#bigint"]
    _require(type(text) is str and text in {str(number) for number in domain},
             "integer_outside_canonical_domain")
    return int(text)


def _claim_set(value):
    _require(type(value) is dict and set(value) == {"#set"}, "invalid_set_tag")
    members = value["#set"]
    _require(type(members) is list, "invalid_set_members")
    decoded = [_integer(member, CLAIMS) for member in members]
    _require(len(decoded) == len(set(decoded)), "duplicate_set_member")
    return frozenset(decoded)


def _state(value, index):
    _require(type(value) is dict, "state_not_object")
    keys = set(value)
    _require(keys - {"#meta"} == set(VARIABLES), "changed_state_variables")
    if "#meta" in value:
        _require(type(value["#meta"]) is dict, "invalid_state_metadata")
    available = _integer(value["available"], CASH_DOMAIN)
    pending = _claim_set(value["pending"])
    settled = _claim_set(value["settled"])
    _require(not (pending & settled) and pending | settled == CLAIMS,
             "lifecycle_partition:state_" + str(index))
    _require(available + sum(claim + 1 for claim in settled) == 3,
             "cash_conservation:state_" + str(index))
    return available, pending, settled


def _transition(before, after, index):
    available, pending, settled = before
    if before == after:
        eligible = sorted(CLAIMS - pending)
        _require(bool(eligible), "idle_guard_false:transition_" + str(index))
        return {"from": index, "to": index + 1, "action": "idle",
                "eligible_claims": eligible}
    for claim in sorted(pending):
        expected = (available - claim - 1, pending - {claim}, settled | {claim})
        if available >= claim + 1 and after == expected:
            return {"from": index, "to": index + 1, "action": "pay", "claim": claim}
    raise TraceValidationError("impossible_transition:" + str(index) + "->" + str(index + 1))


def _encoded_terminal(state):
    available, pending, settled = state
    return {"available": {"#bigint": str(available)},
            "pending": {"#set": [{"#bigint": str(claim)} for claim in sorted(pending)]},
            "settled": {"#set": [{"#bigint": str(claim)} for claim in sorted(settled)]}}


def validate_opposed_trace(raw):
    """Return JSON-compatible evidence, or raise TraceValidationError.

    This establishes only that these bytes encode a legal bounded witness for
    the supplied model. It does not establish simulator provenance, exhaustive
    exploration, or liveness.
    """
    document = _decode(raw)
    _require(type(document) is dict, "envelope_not_object")
    _require({"vars", "states"} <= set(document)
             and not (set(document) - {"#meta", "vars", "states"}), "invalid_envelope_keys")
    if "#meta" in document:
        _require(type(document["#meta"]) is dict, "invalid_envelope_metadata")
    variables = document["vars"]
    _require(type(variables) is list and len(variables) == len(VARIABLES)
             and all(type(name) is str for name in variables)
             and set(variables) == set(VARIABLES), "changed_declared_variables")
    encoded = document["states"]
    _require(type(encoded) is list and 3 <= len(encoded) <= MAX_STEPS + 1,
             "state_count_out_of_bounds")
    states = [_state(value, index) for index, value in enumerate(encoded)]
    indexed = ["index" in value.get("#meta", {}) for value in encoded]
    if any(indexed):
        _require(all(indexed), "partial_state_indices")
        for index, value in enumerate(encoded):
            actual = value["#meta"]["index"]
            _require(type(actual) is int and actual == index, "noncontiguous_state_indices")
    initial = (3, CLAIMS, frozenset())
    terminal = (0, frozenset(), CLAIMS)
    _require(states[0] == initial, "invalid_initial_state")
    transitions = [_transition(before, after, index)
                   for index, (before, after) in enumerate(zip(states, states[1:]))]
    _require(all(state[2] != CLAIMS for state in states[:-1]), "violation_before_terminal")
    _require(states[-1] == terminal, "invalid_terminal_witness")
    return {"validation": "full_bounded_itf_witness",
            "trace_sha256": sha256(raw).hexdigest(),
            "states": len(states), "steps": len(states) - 1,
            "initial_state_validated": True,
            "state_invariants": ["preservesCash", "separatesLifecycle"],
            "immutable_totals": {"cash": 3, "claims": sorted(CLAIMS)},
            "transitions": transitions,
            "first_opposed_violation_index": len(states) - 1,
            "terminal": _encoded_terminal(states[-1])}
