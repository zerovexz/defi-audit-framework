"""Bounded, tool-free external workers for the authorized local capability study."""
from contextlib import closing
from hashlib import sha256
import http.client
import json
import os
from pathlib import Path
import sqlite3
import ssl
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from foundation import Blocked, DiagnosticParser, ROOT, bounded_read, local_path
import chat_stream
from live_review import canonical, http_error, strict_json
from providers import ProviderError


MODEL = 'gpt-6.1-sol-ultrafast'
HOST = 'boongle-ai.bond'
ENDPOINT = 'https://' + HOST + '/v1/chat/completions'
STUDY = 'capability-v1'
MAX_REQUESTS = 16
INPUT_BYTES = 60000
INPUT_TOKENS = 20000
OUTPUT_TOKENS = 3000


def ensure_route_enabled():
    raise Blocked('boongle_disabled_by_current_operator_authorization')


def credential():
    ensure_route_enabled()
    # Resolve only the explicitly authorized external provider, never native OpenAI auth.
    path = Path(os.environ['USERPROFILE']) / '.config/opencode/opencode.json'
    config = strict_json(bounded_read(path, 1 << 20))
    profile = config['providers']['boongle']
    settings = profile['settings']
    if (settings['baseURL'] != 'https://' + HOST + '/v1'
            or profile['package'] != '@opencode/ai/providers/openai-compatible'
            or MODEL not in profile['models']):
        raise Blocked('external_route_changed')
    key = settings['apiKey']
    if not isinstance(key, str) or not key or key.startswith('{'):
        raise Blocked('external_credential_unavailable')
    return key


def ledger(root):
    db = sqlite3.connect(local_path(root, 'runs/ai-spend.sqlite3'), isolation_level=None, timeout=5)
    db.execute('''CREATE TABLE IF NOT EXISTS external_engineering_job(
        id TEXT PRIMARY KEY, study TEXT, origin TEXT, model TEXT, request_sha256 TEXT,
        state TEXT, started REAL, finished REAL, input_tokens INTEGER, output_tokens INTEGER,
        returned_cost TEXT, response_sha256 TEXT)''')
    return db


def reserve(db, identity, digest):
    db.execute('BEGIN IMMEDIATE')
    try:
        if db.execute('SELECT 1 FROM external_engineering_job WHERE id=?', (identity,)).fetchone():
            raise Blocked('external_job_already_dispatched')
        rows = db.execute('SELECT state FROM external_engineering_job WHERE study=?', (STUDY,)).fetchall()
        if len(rows) >= MAX_REQUESTS or any(row[0] not in ('completed',) for row in rows):
            raise Blocked('external_study_limit_or_unreconciled_request')
        if db.execute("SELECT 1 FROM external_engineering_job WHERE state='active'").fetchone():
            raise Blocked('external_account_busy')
        db.execute('INSERT INTO external_engineering_job VALUES(?,?,?,?,?,?,?,NULL,NULL,NULL,NULL,NULL)',
                   (identity, STUDY, 'https://' + HOST, MODEL, digest, 'active', time.time()))
        db.commit()
    except BaseException:
        db.rollback()
        raise


def request(root, name):
    if not name.replace('-', '').isalnum() or not name.isascii():
        raise Blocked('invalid_external_job')
    path = local_path(root, f'research/{STUDY}/requests/{name}.json')
    assignment = strict_json(bounded_read(path, INPUT_BYTES))
    if set(assignment) != {'system', 'input', 'output_tokens'}:
        raise Blocked('external_assignment_shape')
    if type(assignment['output_tokens']) is not int or not 32 <= assignment['output_tokens'] <= OUTPUT_TOKENS:
        raise Blocked('external_output_limit')
    if not all(isinstance(assignment[k], str) for k in ('system', 'input')):
        raise Blocked('external_assignment_shape')
    body = canonical({'model': MODEL, 'messages': [
        {'role': 'system', 'content': assignment['system']}, {'role': 'user', 'content': assignment['input']}],
        'max_tokens': assignment['output_tokens'], 'reasoning_effort': 'high', 'stream': True,
        'stream_options': {'include_usage': True}})
    if len(body) > INPUT_BYTES:
        raise Blocked('external_input_limit')
    return body, assignment


def validate_receipt(root, name, receipt=None):
    """Verify retained output offline, without resolving a credential or reserving a call."""
    body, assignment = request(root, name)
    if receipt is None:
        receipt = strict_json(bounded_read(local_path(root, f'research/{STUDY}/receipts/{name}.json'), 512 << 10))
    expected = {'schema': 1, 'id': name, 'study': STUDY, 'endpoint': ENDPOINT, 'model': MODEL,
                'http_status': 200, 'status': 'completed', 'reported_models': [MODEL],
                'native_subscription_used': False, 'tools_available': [], 'retries': 0,
                'monetary_rates_verified': False, 'maximum_study_requests': MAX_REQUESTS,
                'maximum_output_tokens': assignment['output_tokens'], 'request_sha256': sha256(body).hexdigest()}
    if (any(canonical(receipt.get(key)) != canonical(value) for key, value in expected.items())
            or not isinstance(receipt.get('output'), str)
            or receipt.get('response_sha256') != sha256(canonical(receipt['output'])).hexdigest()):
        raise Blocked('external_receipt_binding_mismatch')
    inp, out = receipt.get('input_tokens'), receipt.get('output_tokens')
    usage = receipt.get('returned_usage', {})
    if (type(inp) is not int or type(out) is not int or not 0 <= inp <= INPUT_TOKENS
            or not 0 <= out <= assignment['output_tokens'] or type(receipt.get('wall_ms')) is not int
            or receipt['wall_ms'] < 0 or type(usage) is not dict
            or any(type(usage.get(key)) is not int or usage[key] != value for key, value in
                   [('prompt_tokens', inp), ('completion_tokens', out), ('total_tokens', inp + out)])):
        raise Blocked('external_receipt_usage_mismatch')
    path = local_path(root, 'runs/ai-spend.sqlite3')
    with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        row = db.execute('''SELECT study,origin,model,request_sha256,state,input_tokens,output_tokens,response_sha256
                            FROM external_engineering_job WHERE id=?''', (STUDY + '/' + name,)).fetchone()
    if row != (STUDY, 'https://' + HOST, MODEL, receipt['request_sha256'], 'completed',
               inp, out, receipt['response_sha256']):
        raise Blocked('external_receipt_ledger_mismatch')
    return receipt


def run(root, name):
    ensure_route_enabled()
    body, assignment = request(root, name)
    secret = credential()
    receipt = {'schema': 1, 'id': name, 'study': STUDY, 'endpoint': ENDPOINT, 'model': MODEL,
               'credential_source': 'OpenCode boongle settings; injected into HTTPS header only',
               'native_subscription_used': False, 'tools_available': [], 'retries': 0,
               'request_sha256': sha256(body).hexdigest(), 'maximum_output_tokens': assignment['output_tokens'],
               'monetary_rates_verified': False, 'maximum_study_requests': MAX_REQUESTS}
    output = local_path(root, f'research/{STUDY}/receipts/{name}.json')
    if output.exists():
        raise Blocked('external_receipt_exists')
    output.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    connection = http.client.HTTPSConnection(HOST, timeout=90, context=ssl.create_default_context())
    with closing(ledger(root)) as db:
        reserve(db, STUDY + '/' + name, receipt['request_sha256'])
        try:
            connection.request('POST', '/v1/chat/completions', body, {
                'Authorization': 'Bearer ' + secret, 'Content-Type': 'application/json',
                'Accept': 'text/event-stream'})
            response = connection.getresponse()
            receipt['http_status'] = response.status
            raw = bytearray()
            while len(raw) <= 512 * 1024:
                if time.monotonic() - started > 240:
                    raise ProviderError('provider_timeout')
                chunk = response.read1(4096)
                if not chunk:
                    break
                raw.extend(chunk)
            if len(raw) > 512 * 1024:
                raise ProviderError('response_limit')
            if response.status != 200:
                raise ProviderError(http_error(response.status, raw))
            if response.getheader('Content-Type', '').split(';')[0] != 'text/event-stream':
                raise ProviderError('provider_stream_expected')
            models = {frame['model'] for record in chat_stream.event_data(raw) if record != b'[DONE]'
                      and 'model' in (frame := strict_json(record))}
            envelope = strict_json(chat_stream.envelope(raw, strict_json, canonical))
            usage = envelope['usage']
            inp, out = usage['prompt_tokens'], usage['completion_tokens']
            receipt.update(input_tokens=inp, output_tokens=out, reported_models=sorted(models),
                           returned_usage=usage)
            if models != {MODEL}:
                raise ProviderError('provider_model_mismatch')
            if (type(inp) is not int or type(out) is not int or not 0 <= inp <= INPUT_TOKENS
                    or not 0 <= out <= assignment['output_tokens']):
                raise ProviderError('usage_exceeds_reservation')
            if type(usage.get('total_tokens')) is not int or usage['total_tokens'] != inp + out:
                raise ProviderError('provider_usage_inconsistent')
            choice, = envelope['choices']
            if choice['finish_reason'] != 'stop':
                raise ProviderError('provider_incomplete')
            receipt.update(status='completed', output=choice['message']['content'])
        except (ProviderError, OSError, ValueError, TypeError, KeyError, http.client.HTTPException) as exc:
            receipt.update(status='unreconciled', code=str(exc) if isinstance(exc, ProviderError) else 'external_transport_failure')
        finally:
            connection.close()
            receipt['wall_ms'] = round((time.monotonic() - started) * 1000)
            receipt['response_sha256'] = sha256(canonical(receipt.get('output'))).hexdigest()
            with output.open('xb') as stream:
                stream.write(json.dumps(receipt, sort_keys=True, indent=2).encode('utf-8') + b'\n')
            db.execute('''UPDATE external_engineering_job SET state=?,finished=?,input_tokens=?,output_tokens=?,
                returned_cost=?,response_sha256=? WHERE id=?''',
                (receipt['status'], time.time(), receipt.get('input_tokens'), receipt.get('output_tokens'),
                 str(receipt.get('returned_usage', {}).get('cost', 'unreported')), receipt['response_sha256'], STUDY + '/' + name))
    return {key: value for key, value in receipt.items() if key != 'output'}


if __name__ == '__main__':
    parser = DiagnosticParser(description=__doc__)
    parser.add_argument('name')
    parser.add_argument('--execute-authorized-job', action='store_true')
    args = parser.parse_args()
    try:
        if not args.execute_authorized_job:
            body, _ = request(ROOT, args.name)
            result = {'status': 'planned', 'model': MODEL, 'endpoint': ENDPOINT, 'request_sha256': sha256(body).hexdigest()}
        else:
            result = run(ROOT, args.name)
        print(json.dumps(result, sort_keys=True))
    except (Blocked, ValueError, KeyError, OSError) as exc:
        print(json.dumps({'status': 'blocked', 'code': str(exc) if isinstance(exc, Blocked) else 'external_job_unavailable'}))
        sys.exit(2)
