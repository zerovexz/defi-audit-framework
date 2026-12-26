"""Load the immutable review backlog alongside the original requirement library."""
import hashlib
import json

from foundation import Blocked, bounded_read, local_path
from package_gate import unique_fields


PATH = "specifications/assurance/phase24-scope-gaps.json"
PIN = "25a01610ac8849cffebe4e218b3cab0cce762a5c21e94cefdff81c08d9ec8eef"


def gaps(root):
    raw = bounded_read(local_path(root, PATH), 32768)
    if hashlib.sha256(raw).hexdigest() != PIN:
        raise Blocked("defensive_scope_digest_mismatch")
    document = json.loads(raw, object_pairs_hook=unique_fields)
    if document["schema"] != 1 or len({row["id"] for row in document["gaps"]}) != len(document["gaps"]):
        raise Blocked("invalid_defensive_scope")
    return document
