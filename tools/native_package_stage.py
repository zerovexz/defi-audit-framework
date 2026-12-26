"""Reuse the already pinned native linker/CRT closure without changing historical staging."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]


def stage(jail):
    path=ROOT/'tools/locks/litesvm-native.json'
    if sha256(path.read_bytes()).hexdigest()!='ba3855423c1a1e28e9cb6e102b22ad08336f1a25d8443ac70d394cd1fd8461f1':
        raise ValueError('native_linker_closure_changed')
    for row in json.loads(path.read_bytes()):
        raw=(ROOT/'tools/downloads/local-svm/native'/row['file']).read_bytes()
        if sha256(raw).hexdigest()!=row['sha256']:raise ValueError('native_linker_archive_changed')
        (jail/'archives'/row['file']).write_bytes(raw)


if __name__=='__main__':stage(Path(sys.argv[1]))
