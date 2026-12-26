"""Approve source-only Vyper packages for the reviewed share and settlement profiles."""
import hashlib
from io import BytesIO
import json
import re
import tokenize

from foundation import Blocked, bounded_read, local_path
from ingestion import repository_path
from package_gate import relative_path, unique_fields


MANIFEST = "vyper-assessment.json"
PROFILE = "share-preview-v1"
SETTLEMENT = "settlement-v1"
SETTLEMENT_ENTRIES = ("Custody.vy", "Settlement.vy")
LIMIT = 16384
BUNDLE_LIMIT = 65536


def approve(root, source, pin):
    if not isinstance(pin, str) or not re.fullmatch(r"[a-f0-9]{64}", pin) or not isinstance(source, str):
        raise Blocked
    directory = repository_path(root, source)
    raw = bounded_read(local_path(directory, MANIFEST), LIMIT)
    if hashlib.sha256(raw).hexdigest() != pin:
        raise Blocked
    data = json.loads(raw, object_pairs_hook=unique_fields)
    if (type(data) is not dict or type(data.get("schema")) is not int
            or data.get("compiler") != "0.4.3"):
        raise Blocked
    if data["schema"] == 3 and data.get("profile") == SETTLEMENT:
        if (set(data) != {"schema", "compiler", "profile", "files"} or type(data["files"]) is not dict
                or set(data["files"]) != {*SETTLEMENT_ENTRIES, "CustodyABI.vyi"}):
            raise Blocked
        return standard_sources(directory, data["files"], SETTLEMENT_ENTRIES), {"source": source, "sha256": pin, **data}
    if data.get("profile") != PROFILE:
        raise Blocked
    if data["schema"] == 2:
        return standard_bundle(directory, data), {"source": source, "sha256": pin, **data}
    if data["schema"] != 1 or set(data) != {"schema", "compiler", "profile", "file", "file_sha256"}:
        raise Blocked
    name = relative_path(data["file"])
    if not name.endswith(".vy"):
        raise Blocked
    verifiable = bounded_read(local_path(directory, name), LIMIT)
    if hashlib.sha256(verifiable).hexdigest() != data["file_sha256"]:
        raise Blocked
    # The admitted profile has a one-file dependency closure, including dead source paths.
    try:
        words = tokenize.tokenize(BytesIO(verifiable).readline)
        if any(word.type == tokenize.NAME and word.string in {"import", "from"} for word in words):
            raise Blocked
    except (tokenize.TokenError, SyntaxError) as error:
        raise Blocked from error
    return verifiable, {"source": source, "sha256": pin, **data}


def standard_bundle(directory, data):
    if (set(data) != {"schema", "compiler", "profile", "entry", "files"} or type(data["files"]) is not dict
            or not 1 <= len(data["files"]) <= 16):
        raise Blocked
    entry = relative_path(data["entry"])
    files = data["files"]
    if entry not in files or len({name.casefold() for name in files}) != len(files):
        raise Blocked
    if not entry.endswith(".vy"):
        raise Blocked
    return standard_sources(directory, files, (entry,))


def standard_sources(directory, files, entries):
    content = {}
    total = 0
    for name, pin in files.items():
        relative_path(name)
        if not name.endswith((".vy", ".vyi")) or type(pin) is not str or not re.fullmatch(r"[a-f0-9]{64}", pin):
            raise Blocked
        raw = bounded_read(local_path(directory, name), LIMIT)
        total += len(raw)
        if total > BUNDLE_LIMIT or hashlib.sha256(raw).hexdigest() != pin:
            raise Blocked
        content[name] = {"content": raw.decode("utf-8")}
    # Vyper's JSON input bundle resolves imports from this source map without a filesystem search.
    request = {"language": "Vyper", "sources": content,
               "settings": {"evmVersion": "cancun", "outputSelection": {
                   entry: ["abi", "evm.bytecode.object"] for entry in entries}}}
    encoded = json.dumps(request, ensure_ascii=False).encode("utf-8")
    if len(encoded) > BUNDLE_LIMIT:
        raise Blocked
    return encoded
