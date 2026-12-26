"""Explicit admission for a bounded native-builtin educational Rust SVM processor."""
from hashlib import sha256
import json
import re

from foundation import Blocked, bounded_read, local_path
from ingestion import repository_path
from package_gate import unique_fields

MANIFEST = 'solana-native.json'
PROFILE_PATH = 'tools/locks/solana-native-profile.json'
PROFILE_PIN = 'd5c9091774df90a5114fc0b144ace9944eae52ae6f9df4928a91b7b14eab3305'
REVIEWED_PATH = 'tools/locks/solana-native-reviewed.json'
REVIEWED_PIN = '239c40363542f604f11063c1d1d14fcbd7589489aeef5220f2dc212321ff2564'
MODES = {'normal', 'missing-signer', 'wrong-authority', 'readonly', 'destination-readonly', 'alias',
    'missing-account', 'extra-account', 'wrong-owner', 'destination-owner', 'wrong-type', 'destination-type',
    'short-data', 'destination-short', 'long-data', 'executable', 'destination-executable', 'bad-framing',
    'short-framing', 'wrong-version', 'different-destination-authority'}


def invalid_constant(value):
    raise Blocked('invalid_solana_json_constant')


def parse_json(raw):
    try:
        return json.loads(raw, object_pairs_hook=unique_fields, parse_constant=invalid_constant)
    except Blocked:
        raise
    except (ValueError, TypeError, UnicodeError, RecursionError) as error:
        raise Blocked('invalid_solana_json') from error


def read_cases(raw):
    if type(raw) not in (str,bytes) or len(raw) > 65536:
        raise Blocked('invalid_solana_cases')
    data = parse_json(raw)
    if (type(data) is not dict or set(data) != {'schema','cases'} or type(data['schema']) is not int
            or data['schema'] != 1 or type(data['cases']) is not list or not 1 <= len(data['cases']) <= 32):
        raise Blocked('invalid_solana_cases')
    ids = set()
    for case in data['cases']:
        if (type(case) is not dict or set(case) != {'id','mode','balances','amounts'}
                or type(case['id']) is not str or not re.fullmatch(r'[a-z][a-z0-9-]{0,47}',case['id'])
                or case['id'] in ids or type(case['mode']) is not str or case['mode'] not in MODES
                or type(case['balances']) is not list or len(case['balances']) != 2
                or type(case['amounts']) is not list or not 1 <= len(case['amounts']) <= 4
                or any(type(value) is not int or not 0 <= value < 2**64 for value in case['balances'] + case['amounts'])):
            raise Blocked('invalid_solana_case')
        ids.add(case['id'])
    return data


def pinned_profile(root):
    raw = bounded_read(local_path(root, PROFILE_PATH), 4096)
    if sha256(raw).hexdigest() != PROFILE_PIN:
        raise Blocked('solana_native_profile_changed')
    pins = parse_json(raw)
    contents = {}
    for name, digest in pins.items():
        contents[name] = bounded_read(local_path(root, name), 256 << 10)
        if sha256(contents[name]).hexdigest() != digest:
            raise Blocked('solana_native_build_input_changed')
    return pins, contents


def approve(root, source, pin):
    if type(pin) is not str or not re.fullmatch(r'[a-f0-9]{64}', pin):
        raise Blocked('invalid_solana_manifest_pin')
    directory = repository_path(root, source)
    raw = bounded_read(local_path(directory, MANIFEST), 4096)
    if sha256(raw).hexdigest() != pin:
        raise Blocked('solana_manifest_pin_mismatch')
    request = parse_json(raw)
    if (type(request) is not dict or set(request) != {'schema','profile','toolchain','files','profile_sha256'}
            or type(request['schema']) is not int or request['schema'] != 1
            or request['profile'] != 'native-ledger-v1' or request['toolchain'] != '1.92.0'
            or request['profile_sha256'] != PROFILE_PIN or type(request['files']) is not dict
            or set(request['files']) != {'processor.rs','cases.json'}):
        raise Blocked('unsupported_solana_native_profile')
    reviewed_raw = bounded_read(local_path(root, REVIEWED_PATH), 8192)
    if sha256(reviewed_raw).hexdigest() != REVIEWED_PIN:
        raise Blocked('solana_native_review_registry_changed')
    reviewed = parse_json(reviewed_raw)['sources'].get(pin)
    if (reviewed is None or reviewed['source'] != source
            or request['files']['processor.rs'] != reviewed['processor_sha256']
            or request['files']['cases.json'] != reviewed['cases_sha256']):
        raise Blocked('solana_native_source_not_reviewed')
    pinned_profile(root)
    entries = {}
    for name,digest in request['files'].items():
        entries[name] = bounded_read(local_path(directory, name), 65536)
        if type(digest) is not str or sha256(entries[name]).hexdigest() != digest:
            raise Blocked('solana_source_pin_mismatch')
    cases = read_cases(entries['cases.json'])
    return entries, dict(request, source=source, sha256=pin, case_count=len(cases['cases']),
        admission_kind=reviewed['kind'], review_registry_sha256=REVIEWED_PIN)
