"""Explicit, dependency-free native source admission; no compilation here."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys

MANIFEST = 'native-package.json'
HEX = r'[0-9a-f]{64}'
DERIVES = {'Debug', 'Clone', 'Copy', 'Default', 'PartialEq', 'Eq', 'PartialOrd', 'Ord', 'Hash'}
MACROS = {'print', 'println', 'eprint', 'eprintln', 'format', 'format_args', 'vec', 'write', 'writeln', 'panic', 'assert', 'assert_eq', 'assert_ne', 'matches'}

class Denied(ValueError):
    pass

def need(condition, code):
    if not condition:
        raise Denied(code)

def unique(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, 'duplicate_json_key')
        result[key] = value
    return result

def bad_constant(value):
    raise Denied('nonfinite_json')

def load(data):
    return json.loads(data.decode('utf-8'), object_pairs_hook=unique, parse_constant=bad_constant)

def rel(value):
    need(isinstance(value, str) and 0 < len(value) <= 240, 'invalid_path')
    parts = value.split('/')
    need(len(parts) <= 12 and all(re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}', p) and not p.endswith('.') for p in parts), 'invalid_path')
    need(all(p.split('.')[0].upper() not in {'CON', 'PRN', 'AUX', 'NUL', *('COM' + str(i) for i in range(10)), *('LPT' + str(i) for i in range(10))} for p in parts), 'reserved_path')
    return PurePosixPath(value)

def safe(path):
    path = Path(path)
    need(path.is_absolute() and '..' not in path.parts, 'absolute_path_required')
    for component in reversed((path, *path.parents)):
        info = component.lstat()
        need(not stat.S_ISLNK(info.st_mode) and not (getattr(info, 'st_file_attributes', 0) & 1024), 'linked_input')
    return path

def read(path):
    path = safe(path)
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= 262144, 'invalid_input_file')
    with path.open('rb') as stream:
        data = stream.read(262145)
        after = os.fstat(stream.fileno())
    need(len(data) <= 262144 and (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), 'changing_input')
    return data

def shape(m):
    need(isinstance(m, dict) and set(m) == {'schema', 'language', 'toolchain', 'files', 'entry', 'compiler_args'}, 'manifest_fields')
    need(type(m['schema']) is int and m['schema'] == 1, 'manifest_schema')
    need(m['language'] in ('rust', 'go') and isinstance(m['toolchain'], str) and re.fullmatch(r'1\.[0-9]+\.[0-9]+', m['toolchain']), 'toolchain_policy')
    need(m['compiler_args'] == [], 'compiler_arguments_denied')
    files = m['files']
    need(isinstance(files, dict) and 2 <= len(files) <= 128, 'file_count')
    for name, pin in files.items():
        rel(name)
        need(isinstance(pin, str) and re.fullmatch(HEX, pin), 'invalid_digest')
    need(len({name.casefold() for name in files}) == len(files), 'case_collision')
    need(MANIFEST.casefold() not in {name.casefold() for name in files}, 'recursive_manifest')
    rel(m['entry'])
    need(m['entry'] in files and 'cases.json' in files, 'required_input_missing')

def cases(data):
    need(len(data) <= 65536, 'cases_size')
    obj = load(data)
    need(isinstance(obj, dict) and set(obj) == {'schema', 'cases'} and type(obj['schema']) is int and obj['schema'] == 1, 'cases_schema')
    items = obj['cases']
    need(isinstance(items, list) and 1 <= len(items) <= 32, 'cases_count')
    seen = set()
    for case in items:
        need(isinstance(case, dict) and set(case) == {'id', 'stdin', 'stdout', 'stderr', 'exit'}, 'case_fields')
        name = case['id']
        need(isinstance(name, str) and re.fullmatch(r'[A-Za-z0-9_-]{1,64}', name) and name not in seen, 'case_id')
        seen.add(name)
        for key in ('stdin', 'stdout', 'stderr'):
            need(isinstance(case[key], str) and len(case[key].encode('utf-8')) <= (4096 if key == 'stdin' else 16384), 'case_stream')
        need(type(case['exit']) is int and 0 <= case['exit'] <= 255, 'case_exit')
    return items

def rust_policy(data):
    text = data.decode('utf-8')
    tokens, i = [], 0
    while i < len(text):
        c = text[i]
        if c.isspace():
            i += 1
            continue
        if text.startswith('//', i):
            end = text.find('\n', i)
            i = len(text) if end < 0 else end + 1
            continue
        if text.startswith('/*', i):
            depth, i = 1, i + 2
            while depth and i < len(text):
                if text.startswith('/*', i): depth, i = depth + 1, i + 2
                elif text.startswith('*/', i): depth, i = depth - 1, i + 2
                else: i += 1
                need(depth <= 32, 'comment_depth')
            need(depth == 0, 'unterminated_comment')
            continue
        raw = re.match(r'(?:br|cr|r)(#{0,16})"', text[i:])
        if raw:
            end = text.find('"' + raw[1], i + len(raw[0]))
            need(end >= 0, 'unterminated_raw_string')
            i = end + 1 + len(raw[1]); tokens.append('@literal'); continue
        quoted = re.match(r'(?:b|c)?"', text[i:])
        if quoted:
            i += len(quoted[0])
            while i < len(text) and text[i] != '"':
                i += 2 if text[i] == '\\' else 1
            need(i < len(text), 'unterminated_string')
            i += 1; tokens.append('@literal'); continue
        char = re.match(r"(?:b)?'(?:\\(?:u\{[0-9a-fA-F_]+\}|x[0-9a-fA-F]{2}|[^\r\n])|[^'\\\r\n])'", text[i:])
        if char:
            i += len(char[0]); tokens.append('@literal'); continue
        word = re.match(r'[A-Za-z_][A-Za-z0-9_]*', text[i:])
        if word:
            tokens.append(word[0]); i += len(word[0]); continue
        need(ord(c) < 128, 'unsupported_rust_token')
        tokens.append(c); i += 1
    i = 0
    while i < len(tokens):
        token = tokens[i]
        need(token not in {'extern', 'macro_rules', 'macro'}, 'rust_extension_denied')
        if token == '#':
            need(tokens[i:i + 4] == ['#', '[', 'derive', '('], 'rust_attribute_denied')
            end = i + 4
            while end < len(tokens) and tokens[end] != ')': end += 1
            body = tokens[i + 4:end]
            need(body and all(t in DERIVES or t == ',' for t in body) and tokens[end:end + 2] == [')', ']'], 'rust_derive_denied')
            i = end + 2; continue
        if token == 'use':
            end = i + 1
            while end < len(tokens) and tokens[end] != ';': end += 1
            need('as' not in tokens[i:end], 'rust_import_alias_denied')
        if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', token) and tokens[i + 1:i + 2] == ['!'] and tokens[i + 2:i + 3] != ['=']:
            need(token in MACROS and tokens[i + 2:i + 3] in (['('], ['['], ['{']), 'rust_macro_denied')
        i += 1

def inspect(m, blobs):
    result = {'cases': cases(blobs['cases.json']), 'modules': {}}
    for name, data in blobs.items():
        if name == 'cases.json': continue
        if m['language'] == 'rust':
            need(name.endswith('.rs') and PurePosixPath(name).name.casefold() != 'build.rs', 'rust_file_denied')
            rust_policy(data)
        elif PurePosixPath(name).name == 'go.mod':
            match = re.fullmatch(r'module ([A-Za-z0-9][A-Za-z0-9._/-]{0,159})\ngo (1\.[0-9]+\.[0-9]+)\n?', data.decode('utf-8').replace('\r\n', '\n'))
            need(match is not None and match[2] == m['toolchain'], 'go_module_policy')
            module = match[1]
            need('.' in module.split('/')[0] and all(p not in {'', '.', '..'} for p in module.split('/')), 'go_module_path')
            need(module not in result['modules'].values(), 'duplicate_go_module')
            result['modules'][name] = module
        else:
            need(name.endswith('.go') and not name.endswith('_test.go'), 'go_file_denied')
            need(b'//go:' not in data and not re.search(rb'(?m)^[ \t]*//[ \t]*\+build', data), 'go_directive_denied')
            data.decode('utf-8')
    suffix = '.rs' if m['language'] == 'rust' else '.go'
    need(m['entry'].endswith(suffix), 'entry_language')
    if m['language'] == 'go': need(result['modules'], 'go_module_missing')
    return result

def read_package(base, pin):
    need(isinstance(pin, str) and re.fullmatch(HEX, pin), 'manifest_digest')
    base = safe(Path(base).absolute())
    raw = read(base / MANIFEST)
    need(hashlib.sha256(raw).hexdigest() == pin, 'manifest_digest_mismatch')
    m = load(raw); shape(m)
    expected = set(m['files']) | {MANIFEST}
    directories = {'.'}
    for name in expected:
        directories.update(p.as_posix() for p in PurePosixPath(name).parents)
    stack, found, count = [base], {}, 0
    while stack:
        directory = stack.pop()
        with os.scandir(safe(directory)) as entries:
            for entry in entries:
                count += 1
                need(count <= 2048, 'tree_limit')
                path = safe(Path(entry.path)); name = path.relative_to(base).as_posix()
                info = path.lstat()
                if stat.S_ISDIR(info.st_mode):
                    need(name in directories, 'undeclared_directory'); stack.append(path)
                else:
                    need(name in expected, 'undeclared_file'); found[name] = read(path)
    need(set(found) == expected and found.pop(MANIFEST) == raw, 'input_set_changed')
    need(sum(map(len, found.values())) <= 4194304, 'input_total')
    for name, data in found.items():
        need(hashlib.sha256(data).hexdigest() == m['files'][name], 'source_digest_mismatch')
    return m, found, inspect(m, found), raw

def stage(root, relative, pin, target):
    scoped = rel(relative)
    need(len(scoped.parts) >= 2 and scoped.parts[0] == 'assessments', 'assessment_scope')
    root = safe(Path(root).absolute())
    m, blobs, _, raw = read_package(root.joinpath(*scoped.parts), pin)
    target = Path(target).absolute(); safe(target.parent)
    need('..' not in target.parts, 'target_path')
    target.mkdir(mode=0o700, exist_ok=False)
    directories = {target}
    for name, data in {**blobs, MANIFEST: raw}.items():
        path = target.joinpath(*PurePosixPath(name).parts)
        path.parent.mkdir(parents=True, exist_ok=True)
        directories.update(p for p in path.parents if p == target or target in p.parents)
        with path.open('xb') as stream: stream.write(data)
        path.chmod(0o444)
    for path in sorted(directories, key=lambda p: len(p.parts), reverse=True): path.chmod(0o555)
    return {'status': 'staged', 'language': m['language'], 'manifest_sha256': pin}

if __name__ == '__main__':
    try:
        need(len(sys.argv) == 6 and sys.argv[1] == 'stage', 'arguments')
        print(json.dumps(stage(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5])))
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        print(json.dumps({'status': 'rejected', 'code': 'admission_failed'})); sys.exit(2)
