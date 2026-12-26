"""Owned local settlement; policy: specifications/financial/advanced-durable-settlement.md.
Inferred wire convention: operation.kind selects the operation; pause uses value.
Policy L26: "`pause(value)` sets a Boolean pause flag. Reject unknown fields, kinds and types;"
For malformed envelopes lacking request_id, canonical request bytes supply identity.
This extends retry protection to malformed envelopes: L35, "This includes rejected requests."
Integrity/transport failures raise SettlementError, rather than returning untrusted state.
"""
import argparse
import contextlib
import hashlib
import json
import os
import re
import sqlite3
import sys

class SettlementError(RuntimeError): pass
class _Reject(Exception): pass
_ID = re.compile(r'[A-Za-z0-9-]{1,40}\Z', re.ASCII)
_FIELDS = {
    'lock': {'kind', 'id', 'account', 'amount', 'domain'},
    'attest': {'kind', 'id', 'canonical'}, 'advance': {'kind', 'ticks'},
    'activate': {'kind', 'id'}, 'refund': {'kind', 'id'},
    'redeem': {'kind', 'id'}, 'pause': {'kind', 'value'},
}

def canonical(value):
    def check(v):
        if v is None or type(v) in (bool, int, float, str): return
        if type(v) is list:
            for item in v: check(item)
        elif type(v) is dict and all(type(k) is str for k in v):
            for item in v.values(): check(item)
        else: raise ValueError('not a JSON value')
    try:
        check(value)
        return json.dumps(value, sort_keys=True, separators=(',', ':'),
                          ensure_ascii=True, allow_nan=False).encode('ascii')
    except (ValueError, TypeError, RecursionError, OverflowError) as exc:
        raise SettlementError('value cannot be represented as canonical JSON') from exc

def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result: raise SettlementError('duplicate JSON field')
        result[key] = value
    return result

def _invalid_number(value):
    raise SettlementError('non-finite JSON number')

def _loads(text):
    try:
        return json.loads(text, object_pairs_hook=_pairs, parse_constant=_invalid_number)
    except (ValueError, TypeError, RecursionError) as exc:
        raise SettlementError('malformed JSON') from exc

def _text(value): return canonical(value).decode('ascii')
def _hash(data): return hashlib.sha256(data).hexdigest()
def _identifier(value): return type(value) is str and _ID.fullmatch(value) is not None

def _stored(text):
    if type(text) is not str: raise SettlementError('persisted JSON is not text')
    value = _loads(text)
    if _text(value) != text: raise SettlementError('persisted JSON is not canonical')
    return value

def _initial():
    return {'wallets': [100, 100], 'escrow': 0, 'active': [0, 0],
            'released': [0, 0], 'receipts': {}, 'clock': 0, 'paused': False}

def _result(accepted, reason, state):
    return {'accepted': accepted, 'reason': reason, 'state': state}

def _key(request, text):
    if type(request) is dict and 'request_id' in request:
        return 'id:' + _text(request['request_id'])
    return 'invalid:' + _hash(text.encode('ascii'))

def _need(condition, reason):
    if not condition: raise _Reject(reason)

def _apply(state, request):
    try:
        _need(type(request) is dict and set(request) == {'request_id', 'caller', 'operation'},
              'invalid request fields')
        _need(_identifier(request['request_id']), 'invalid request_id')
        _need(type(request['caller']) is str and request['caller'] == 'owner', 'unauthorized')
        op = request['operation']
        _need(type(op) is dict, 'operation must be an object')
        kind = op.get('kind')
        _need(type(kind) is str and kind in _FIELDS, 'unknown operation kind')
        _need(set(op) == _FIELDS[kind], 'invalid operation fields')
        if 'id' in op: _need(_identifier(op['id']), 'invalid receipt id')
        if kind == 'lock':
            _need(type(op['account']) is int and op['account'] in (0, 1), 'invalid account')
            _need(type(op['amount']) is int and 1 <= op['amount'] <= 100, 'invalid amount')
            _need(type(op['domain']) is str and op['domain'] == 'local-v1', 'invalid domain')
        if kind == 'attest': _need(type(op['canonical']) is bool, 'canonical must be Boolean')
        if kind == 'advance':
            _need(type(op['ticks']) is int and 1 <= op['ticks'] <= 100, 'invalid ticks')
        if kind == 'pause': _need(type(op['value']) is bool, 'value must be Boolean')
        s = _loads(_text(state))
        r = s['receipts'].get(op['id']) if 'id' in op else None
        if kind in ('attest', 'activate', 'refund', 'redeem'):
            _need(r is not None, 'unknown receipt')
            _need(r['status'] == ('active' if kind == 'redeem' else 'locked'),
                  'wrong receipt status')
        if kind == 'lock':
            _need(not s['paused'], 'paused')
            _need(r is None, 'receipt id already exists')
            account, amount = op['account'], op['amount']
            _need(s['wallets'][account] >= amount, 'insufficient wallet balance')
            s['wallets'][account] -= amount
            s['escrow'] += amount
            s['receipts'][op['id']] = {'account': account, 'amount': amount,
                'created': s['clock'], 'canonical': False, 'status': 'locked'}
        elif kind == 'attest': r['canonical'] = op['canonical']
        elif kind == 'advance': s['clock'] += op['ticks']
        elif kind == 'pause': s['paused'] = op['value']
        elif kind == 'activate':
            _need(not s['paused'], 'paused')
            _need(r['canonical'], 'receipt is not canonical')
            _need(s['clock'] >= r['created'] + 2, 'activation delay not elapsed')
            r['status'] = 'active'
            s['active'][r['account']] += r['amount']
        elif kind == 'refund':
            _need(not r['canonical'], 'canonical receipt cannot be refunded')
            r['status'] = 'refunded'
            s['escrow'] -= r['amount']
            s['wallets'][r['account']] += r['amount']
        elif kind == 'redeem':
            r['status'] = 'redeemed'
            s['active'][r['account']] -= r['amount']
            s['escrow'] -= r['amount']
            s['released'][r['account']] += r['amount']
        return _result(True, 'ok', s)
    except _Reject as exc:
        return _result(False, str(exc), state)

_SCHEMA = {
    'financial': 'CREATE TABLE financial (singleton INTEGER PRIMARY KEY CHECK(singleton=1), state TEXT NOT NULL)',
    'journal': 'CREATE TABLE journal (sequence INTEGER PRIMARY KEY, request_key TEXT NOT NULL UNIQUE, request_json TEXT NOT NULL, request_hash TEXT NOT NULL, outcome_json TEXT NOT NULL, previous_hash TEXT NOT NULL, entry_hash TEXT NOT NULL)',
}
_OBJECTS = "SELECT type,name,sql FROM sqlite_master WHERE substr(name,1,7) <> 'sqlite_' ORDER BY name"

@contextlib.contextmanager
def _database(path):
    connection = None
    try:
        connection = sqlite3.connect(path, timeout=5, isolation_level=None)
        connection.execute('PRAGMA busy_timeout=5000')
        mode = connection.execute('PRAGMA journal_mode=WAL').fetchone()[0]
        if mode.lower() != 'wal': raise SettlementError('database does not support WAL')
        connection.execute('PRAGMA synchronous=FULL')
        if connection.execute('PRAGMA synchronous').fetchone()[0] != 2:
            raise SettlementError('FULL synchronous mode unavailable')
        connection.execute('BEGIN IMMEDIATE')
        version = connection.execute('PRAGMA user_version').fetchone()[0]
        objects = connection.execute(_OBJECTS).fetchall()
        if version == 0 and not objects:
            for statement in _SCHEMA.values(): connection.execute(statement)
            connection.execute('INSERT INTO financial(singleton,state) VALUES(1,?)', (_text(_initial()),))
            connection.execute('PRAGMA user_version=1')
        elif version != 1:
            raise SettlementError('unknown or uninitialized schema version')
        expected = sorted(('table', name, sql) for name, sql in _SCHEMA.items())
        if connection.execute(_OBJECTS).fetchall() != expected:
            raise SettlementError('unexpected database schema')
        if connection.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
            raise SettlementError('SQLite integrity check failed')
        yield connection
    except sqlite3.Error as exc:
        raise SettlementError('SQLite failure: ' + str(exc)) from exc
    finally:
        if connection is not None: connection.close()

def _chain(sequence, key, request_json, request_hash, outcome_json, previous):
    return _hash(canonical([sequence, key, request_json, request_hash, outcome_json, previous]))

def _audit(connection):
    rows = connection.execute('SELECT singleton,state FROM financial').fetchall()
    if len(rows) != 1 or rows[0][0] != 1:
        raise SettlementError('invalid financial singleton')
    state = _stored(rows[0][1])
    replay, count, previous = _initial(), 0, '0' * 64
    query = 'SELECT sequence,request_key,request_json,request_hash,outcome_json,previous_hash,entry_hash FROM journal ORDER BY sequence'
    for sequence, key, rj, rh, oj, prior, digest in connection.execute(query):
        request = _stored(rj)
        _stored(oj)
        if (sequence != count + 1 or key != _key(request, rj)
                or rh != _hash(rj.encode('ascii')) or prior != previous):
            raise SettlementError('journal identity, order, or request hash mismatch')
        expected = _apply(replay, request)
        if oj != _text(expected):
            raise SettlementError('journal outcome disagrees with policy replay')
        if digest != _chain(sequence, key, rj, rh, oj, previous):
            raise SettlementError('journal SHA256 chain mismatch')
        replay, count, previous = expected['state'], sequence, digest
    if canonical(state) != canonical(replay):
        raise SettlementError('financial state disagrees with journal replay')
    return state, count, previous

def process(database, request, crash_at=None):
    if crash_at not in (None, 'before-commit', 'after-commit'):
        raise SettlementError('invalid crash boundary')
    rj = _text(request)
    request = _loads(rj)
    key = _key(request, rj)
    with _database(database) as connection:
        state, count, previous = _audit(connection)
        prior = connection.execute('SELECT request_json,outcome_json FROM journal WHERE request_key=?', (key,)).fetchone()
        if prior is not None:
            outcome = (_loads(prior[1]) if prior[0] == rj
                       else _result(False, 'request_id conflict', state))
        else:
            outcome = _apply(state, request)
            oj, rh = _text(outcome), _hash(rj.encode('ascii'))
            digest = _chain(count + 1, key, rj, rh, oj, previous)
            connection.execute('INSERT INTO journal(sequence,request_key,request_json,request_hash,outcome_json,previous_hash,entry_hash) VALUES(?,?,?,?,?,?,?)',
                               (count + 1, key, rj, rh, oj, previous, digest))
            if outcome['accepted']:
                connection.execute('UPDATE financial SET state=? WHERE singleton=1', (_text(outcome['state']),))
        if crash_at == 'before-commit': os._exit(71)
        connection.commit()
        if crash_at == 'after-commit': os._exit(72)
        return outcome

def inspect(database):
    with _database(database) as connection:
        state, count, _ = _audit(connection)
        result = _result(True, 'ok', state)
        result.update(journal_entries=count, audit_valid=True, state_sha256=_hash(canonical(state)))
        connection.commit()
        return result

def main():
    parser = argparse.ArgumentParser(description='Owned durable local settlement')
    parser.add_argument('--database', required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--request')
    mode.add_argument('--inspect', action='store_true')
    parser.add_argument('--crash-at', choices=('before-commit', 'after-commit'))
    args = parser.parse_args()
    if args.inspect and args.crash_at: parser.error('--crash-at requires --request')
    try:
        result = (inspect(args.database) if args.inspect else
                  process(args.database, _loads(args.request), args.crash_at))
        sys.stdout.write(_text(result) + '\n')
        return 0
    except SettlementError as exc:
        sys.stderr.write(_text({'error': str(exc)}) + '\n')
        return 2

if __name__ == '__main__':
    sys.exit(main())
