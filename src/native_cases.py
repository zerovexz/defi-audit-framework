"""Validate and independently calculate a data-only native accounting package."""
import json
import re


LIMIT = 2**64 - 1
FORMAT = "three-account-u64"
MANIFEST = "native-assessment.json"
MAX_BYTES = 16384
PROPERTY = "P17-NATIVE-SCHEMA"


def unique_fields(pairs):
    values = {}
    for key, value in pairs:
        if key in values:
            raise ValueError("duplicate native field")
        values[key] = value
    return values


def name(value):
    return type(value) is str and bool(re.fullmatch(r"[a-z][a-z0-9-]{0,39}", value))


def triple(values):
    return type(values) is list and len(values) == 3 and all(
        type(item) is int and 0 <= item <= LIMIT for item in values)


def read(data):
    if not 1 <= len(data) <= MAX_BYTES:
        raise ValueError("native package size")
    package = json.loads(data, object_pairs_hook=unique_fields)
    if (type(package) is not dict or type(package.get("schema")) is not int or package["schema"] not in (1, 2)
            or package.get("wire_format") != FORMAT or not name(package.get("unit"))):
        raise ValueError("unsupported native package schema")
    journal = package["schema"] == 2
    field = "transactions" if journal else "cases"
    envelope_fields = {"schema", "wire_format", "unit", field}
    if journal:
        envelope_fields.add("opening")
    if (set(package) != envelope_fields or type(package[field]) is not list
            or not 1 <= len(package[field]) <= (6 if journal else 12)
            or (journal and not triple(package["opening"]))):
        raise ValueError("invalid native package envelope")
    expected = {"id", "commit", "postings"} if journal else {"id", "opening", "commit", "postings"}
    seen = set()
    for case in package[field]:
        if (type(case) is not dict or set(case) != expected or not name(case["id"]) or case["id"] in seen
                or (not journal and not triple(case["opening"])) or type(case["commit"]) is not bool
                or type(case["postings"]) is not list or not 1 <= len(case["postings"]) <= 8
                or not all(triple(posting) for posting in case["postings"])):
            raise ValueError("invalid native package case")
        seen.add(case["id"])
    return package


def expected(opening, commit, postings):
    """Use exact signed prefix changes. Reject any inadmissible intermediate balance."""
    initial = tuple(opening)
    if not commit:
        return "cancelled", initial
    prefixes = [0, 0, 0]
    for debit, credit, units in postings:
        if debit >= len(initial) or credit >= len(initial) or debit == credit or units == 0:
            return "rejected", initial
        prefixes[debit] -= units
        prefixes[credit] += units
        balances = tuple(start + change for start, change in zip(initial, prefixes))
        if min(balances) < 0 or max(balances) > LIMIT:
            return "rejected", initial
    return "committed", balances


def controls(package):
    return tuple(
        (tuple(case["opening"]), case["commit"], case["postings"],
         *expected(case["opening"], case["commit"], case["postings"]))
        for case in package["cases"]
    )
