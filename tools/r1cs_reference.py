"""Verify a tiny Circom R1CS and bind its explicit public witness cells."""
from collections import defaultdict
import struct


BN254_FR = 21888242871839275222246405745257275088548364400416034343698204186575808495617


def decode(data):
    offset = 0

    def take(size):
        nonlocal offset
        if size < 0 or offset + size > len(data):
            raise ValueError("truncated constraint file")
        result = data[offset:offset + size]
        offset += size
        return result

    def integer(size):
        return int.from_bytes(take(size), "little")

    if len(data) > 65536 or take(4) != b"r1cs" or integer(4) != 1:
        raise ValueError("unexpected R1CS header")
    sections = {}
    section_count = integer(4)
    if not 2 <= section_count <= 5:
        raise ValueError("too many R1CS sections")
    for _ in range(section_count):
        kind, length = integer(4), integer(8)
        if kind in sections:
            raise ValueError("duplicate constraint section")
        sections[kind] = take(length)
    if offset != len(data):
        raise ValueError("trailing R1CS bytes")
    header = sections[1]
    width = struct.unpack_from("<I", header)[0]
    if width != 32 or len(header) != 4 + width + 28:
        raise ValueError("unsupported field header")
    modulus = int.from_bytes(header[4:4 + width], "little")
    if modulus != 21888242871839275222246405745257275088548364400416034343698204186575808495617:
        raise ValueError("unexpected fixture field")
    wires, outputs, public, private, _, count = struct.unpack_from("<IIIIQI", header, 4 + width)
    if (wires, outputs, public, private) != (4, 0, 1, 2) or not 1 <= count <= 8:
        raise ValueError("unexpected witness dimensions")

    data, offset = sections[2], 0
    constraints = []
    for _ in range(count):
        terms = []
        for _ in range(3):
            count_terms = integer(4)
            if count_terms > wires:
                raise ValueError("unsupported linear combination")
            combination = {}
            for _ in range(count_terms):
                wire, coefficient = integer(4), integer(width)
                if wire >= wires or wire in combination or coefficient >= modulus:
                    raise ValueError("invalid wire or coefficient")
                combination[wire] = coefficient
            terms.append(combination)
        constraints.append(terms)
    if offset != len(data):
        raise ValueError("unused constraint bytes")
    return modulus, constraints


def check(field, constraints, witness, public_inputs):
    if (len(witness) != 4 or witness[0] != 1 or tuple(witness[1:2]) != tuple(public_inputs)
            or any(type(word) is not int or not 0 <= word < field for word in witness)):
        return False
    for constraints_row in constraints:
        left, right, expected = (sum(witness[wire] * value for wire, value in terms.items()) % field
                                 for terms in constraints_row)
        if left * right % field != expected:
            return False
    return True


def matches_conservation(field, constraints):
    """Check A*B-C = k*(left+right-total) as polynomials over BN254 Fr."""
    if field != BN254_FR or len(constraints) != 1:
        return False
    left, right, output = constraints[0]
    if any(type(wire) is not int or wire not in range(4) or type(coefficient) is not int
           or not 0 <= coefficient < field
           for form in (left, right, output) for wire, coefficient in form.items()):
        return False
    polynomial = defaultdict(int)
    for first, coefficient in left.items():
        for second, other in right.items():
            polynomial[min(first, second), max(first, second)] += coefficient * other
    for wire, coefficient in output.items():
        polynomial[min(0, wire), max(0, wire)] -= coefficient
    polynomial = {term: coefficient % field for term, coefficient in polynomial.items() if coefficient % field}
    scale = polynomial.get((0, 2), 0)
    return scale != 0 and polynomial == {
        (0, 1): -scale % field,
        (0, 2): scale,
        (0, 3): scale,
    }
