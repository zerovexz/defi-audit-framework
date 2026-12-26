"""Finite independently specified token candidate states, separate from the Rust observer."""
from copy import deepcopy
import json

from foundation import Blocked
from solana_native_evidence import public_key, ALPHABET

PROGRAM_TEXT = 'TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA'
number = 0
for symbol in PROGRAM_TEXT:
    number = number * 58 + ALPHABET.index(symbol)
PROGRAM = number.to_bytes(32, 'big').hex()
PAYER, AUTHORITY, OTHER = [public_key(seed) for seed in (7, 11, 12)]
MINT, OTHER_MINT, SOURCE, DESTINATION, OTHER_ACCOUNT = [(bytes([n]) * 32).hex() for n in (51, 52, 53, 54, 55)]
LAMPORTS = 10_000_000


def packed_mint(supply):
    return ((1).to_bytes(4, 'little') + bytes.fromhex(AUTHORITY) + supply.to_bytes(8, 'little')
        + bytes([6, 1]) + bytes(36)).hex()


def packed_account(mint, owner, amount):
    return (bytes.fromhex(mint + owner) + amount.to_bytes(8, 'little')
        + bytes(36) + b'\x01' + bytes(12 + 8 + 36)).hex()


def reference():
    setup = [{'id': name, 'key': key, 'owner': owner, 'lamports': LAMPORTS, 'data_size': size}
        for name, key, owner, size in (
            ('authority', AUTHORITY, '00' * 32, 0), ('other', OTHER, '00' * 32, 0),
            ('mint', MINT, PROGRAM, 82), ('other-mint', OTHER_MINT, PROGRAM, 82),
            ('source', SOURCE, PROGRAM, 165), ('destination', DESTINATION, PROGRAM, 165),
            ('other-account', OTHER_ACCOUNT, PROGRAM, 165))]
    snapshots = [{'address': PAYER, 'exists': True, 'owner': '00' * 32,
        'lamports': 1_000_000_000, 'executable': False, 'data': ''}]
    snapshots += [{'address': row['key'], 'exists': True, 'owner': row['owner'],
        'lamports': row['lamports'], 'executable': False, 'data': bytes(row['data_size']).hex()} for row in setup]
    by_key = {row['address']: row for row in snapshots}
    transactions, expected = [], []

    def meta(key, writable=False, signer=False):
        return {'key': key, 'writable': writable, 'signer': signer}

    def instruction(data, *accounts):
        return {'data': data.hex(), 'accounts': list(accounts)}

    def amount(opcode, value):
        return bytes([opcode]) + value.to_bytes(8, 'little')

    def transfer(value, *, who=AUTHORITY, source=SOURCE, dest=DESTINATION, decimals=6, signer=True):
        return instruction(amount(12, value) + bytes([decimals]), meta(source, True),
            meta(MINT), meta(dest, True), meta(who, signer=signer))

    def add(ident, instructions, signers=(), *, kind=None, code=None, index=0, updates=None, close=None):
        before = deepcopy(snapshots)
        tx = {'id': ident, 'instructions': instructions, 'signers': list(signers)}
        transactions.append(tx)
        fee = 5000 * (1 + len(set(signers)))
        by_key[PAYER]['lamports'] -= fee
        if kind is None:
            for key, value in (updates or {}).items():
                by_key[key]['data'] = value
            if close is not None:
                source, destination = close
                by_key[destination]['lamports'] += by_key[source]['lamports']
                by_key[source].update(exists=False, owner=None, lamports=0, executable=False, data=None)
        outcome = {'status': 'committed' if kind is None else 'rejected', 'fee': fee}
        if kind is not None:
            outcome.update(kind=kind, code=code, index=index)
        expected.append({'scenario': 'base-token-lifecycle', 'id': ident, 'program': PROGRAM,
            'before': before, 'after_simulation': before, 'after': deepcopy(snapshots), 'result': outcome,
            'simulation': outcome, 'input': tx})

    init_mint = lambda key: instruction(bytes([20, 6]) + bytes.fromhex(AUTHORITY) + b'\0', meta(key, True))
    init_account = lambda key, mint, owner: instruction(b'\x12' + bytes.fromhex(owner), meta(key, True), meta(mint))
    add('initialize', [init_mint(MINT), init_mint(OTHER_MINT),
        init_account(SOURCE, MINT, AUTHORITY), init_account(DESTINATION, MINT, OTHER),
        init_account(OTHER_ACCOUNT, OTHER_MINT, OTHER)], updates={MINT: packed_mint(0), OTHER_MINT: packed_mint(0),
            SOURCE: packed_account(MINT, AUTHORITY, 0), DESTINATION: packed_account(MINT, OTHER, 0),
            OTHER_ACCOUNT: packed_account(OTHER_MINT, OTHER, 0)})
    mint = lambda who: instruction(amount(7, 1000 if who == AUTHORITY else 1),
        meta(MINT, True), meta(SOURCE, True), meta(who, signer=True))
    add('mint', [mint(AUTHORITY)], [11], updates={MINT: packed_mint(1000), SOURCE: packed_account(MINT, AUTHORITY, 1000)})
    add('wrong-authority', [mint(OTHER)], [12], kind='custom', code=4)
    add('wrong-decimals', [transfer(17, decimals=5)], [11], kind='custom', code=18)
    add('wrong-mint', [transfer(17, dest=OTHER_ACCOUNT)], [11], kind='custom', code=3)
    add('missing-signature', [transfer(17, signer=False)], kind='MissingRequiredSignature')
    add('insufficient', [transfer(1001)], [11], kind='custom', code=1)
    add('transfer', [transfer(250)], [11], updates={SOURCE: packed_account(MINT, AUTHORITY, 750),
        DESTINATION: packed_account(MINT, OTHER, 250)})
    add('second-instruction-rollback', [transfer(100), transfer(1000)], [11], kind='custom', code=1, index=1)
    burn = lambda key, who, value: instruction(amount(8, value), meta(key, True), meta(MINT, True), meta(who, signer=True))
    add('burn-destination', [burn(DESTINATION, OTHER, 50)], [12], updates={MINT: packed_mint(950),
        DESTINATION: packed_account(MINT, OTHER, 200)})
    close = lambda key, who: instruction(b'\x09', meta(key, True), meta(who, True, True), meta(who, signer=True))
    add('close-funded-rejected', [close(DESTINATION, OTHER)], [12], kind='custom', code=11)
    add('drain-destination', [transfer(200, who=OTHER, source=DESTINATION, dest=SOURCE)], [12],
        updates={SOURCE: packed_account(MINT, AUTHORITY, 950), DESTINATION: packed_account(MINT, OTHER, 0)})
    add('close-destination', [close(DESTINATION, OTHER)], [12], close=(DESTINATION, OTHER))
    add('burn-remaining', [burn(SOURCE, AUTHORITY, 950)], [11], updates={MINT: packed_mint(0),
        SOURCE: packed_account(MINT, AUTHORITY, 0)})
    add('close-source', [close(SOURCE, AUTHORITY)], [11], close=(SOURCE, AUTHORITY))
    add('reinitialize-mint-rejected', [init_mint(MINT)], kind='custom', code=6)
    return {'schema': 1, 'scenarios': [{'id': 'base-token-lifecycle', 'accounts': setup, 'transactions': transactions}]}, expected


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def grade(text, expected):
    rows = [json.loads(line) for line in text.splitlines()]
    if [(row['scenario'], row['id']) for row in rows] != [(row['scenario'], row['id']) for row in expected]:
        raise Blocked('token_complete_transaction_set_required')
    differences = []
    comparisons = 0
    for row, target in zip(rows, expected, strict=True):
        def compare(field, actual, wanted):
            nonlocal comparisons
            comparisons += 1
            if canonical(actual) != canonical(wanted):
                differences.append({'id': target['id'], 'field': field, 'actual': actual, 'expected': wanted})
        for key in ('scenario', 'id', 'program', 'before', 'after_simulation', 'after'):
            compare(key, row.get(key), target[key])
        for phase in ('simulation', 'result'):
            actual = row[phase]
            for key, value in target[phase].items():
                compare(phase + '.' + key, actual.get(key), value)
            compute = actual.get('compute_units')
            if type(compute) is not int or not 0 < compute <= 1_400_000:
                differences.append({'id': row['id'], 'field': phase + '.compute_units'})
            if not any('Program ' + PROGRAM_TEXT + ' invoke [1]' in line for line in actual.get('logs', [])):
                differences.append({'id': row['id'], 'field': phase + '.loaded_program_log'})
        compare('simulation.compute_units', row['simulation']['compute_units'], row['result']['compute_units'])
        if row['id'] == 'second-instruction-rollback':
            compare('first_instruction_succeeded', any('Program ' + PROGRAM_TEXT + ' success' in line
                for line in row['result'].get('logs', [])), True)
    return {'schema': 1, 'status': 'matched_candidate' if not differences else 'mismatch',
        'transactions': len(rows), 'accepted': sum(row['result']['status'] == 'committed' for row in expected),
        'rejected': sum(row['result']['status'] == 'rejected' for row in expected),
        'snapshots': 3 * len(rows), 'comparisons': comparisons, 'differences': differences,
        'source_equivalence': False, 'token_compatibility_qualified': False,
        'limits': ['Only this explicit retained ELF, loader and finite instruction sequence.',
            'No Token-2022, extensions, Anchor, delegate/multisig, freeze authority, wrong program owner or arbitrary token interoperability claim.',
            'Full tracked pre/post/simulation persistence snapshots compared; successful simulation post_accounts are retained but not separately regraded.',
            'ELF-to-source/build mapping and binary-specific notices remain unresolved.']}
