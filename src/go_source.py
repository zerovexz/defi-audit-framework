"""Approve a bounded offline Go source module for local static analysis."""
import hashlib
import json
import re

from foundation import Blocked, bounded_read, local_path
from ingestion import repository_path
from package_gate import unique_fields


MANIFEST = "go-assessment.json"
PROFILE = "unused-assignment-v1"
TOOLCHAIN = "1.27.5"
SOURCE_NAME = re.compile(r"(?:[a-z][a-z0-9-]*/){0,4}[a-z][a-z0-9]*\.go")
MODULE = re.compile(r"module ([a-z0-9][a-z0-9.-]*(?:/[a-z0-9][a-z0-9.-]*)+)\s+go 1\.27\.5\s*")
DIRECTIVE = re.compile(rb"(?m)^[ \t]*//[ \t]*(?:go:(?:build|embed)\b|\+build\b)")
VENDOR_MODULE = "golang.org/x/exp"
VENDOR_PACKAGE = VENDOR_MODULE + "/constraints"
VENDOR_VERSION = "v0.0.0-20231110203233-9a3e6036ecaa"
VENDOR_FILES = {
    "vendor/golang.org/x/exp/constraints/constraints.go": "df47f0b0b0a132deb00b6aebe0a5d752a7c8214827494bc910e576d445bbd5d4",
    "vendor/golang.org/x/exp/LICENSE": "2d36597f7117c38b006835ae7f537487207d8ec407aa9d9980794b2030cbc067",
}
VENDOR_INDEX = (f"# {VENDOR_MODULE} {VENDOR_VERSION}\n## explicit; go 1.20\n{VENDOR_PACKAGE}\n").encode()
VENDOR_PINS = dict(VENDOR_FILES, **{"vendor/modules.txt": hashlib.sha256(VENDOR_INDEX).hexdigest()})


def approve(root, source, pin):
    if not isinstance(source, str) or not isinstance(pin, str) or not re.fullmatch(r"[a-f0-9]{64}", pin):
        raise Blocked
    directory = repository_path(root, source)
    raw = bounded_read(local_path(directory, MANIFEST), 16384)
    if hashlib.sha256(raw).hexdigest() != pin:
        raise Blocked
    manifest = json.loads(raw, object_pairs_hook=unique_fields)
    if (type(manifest) is not dict or set(manifest) != {"schema", "toolchain", "files", "profile"}
            or type(manifest["schema"]) is not int or manifest["schema"] not in (1, 2)
            or manifest["toolchain"] != TOOLCHAIN or manifest["profile"] != PROFILE):
        raise Blocked
    files = manifest["files"]
    pinned = VENDOR_PINS if manifest["schema"] == 2 else {}
    if (type(files) is not dict or "go.mod" not in files or not 2 <= len(files) - len(pinned) <= 17
            or any(files.get(name) != value for name, value in pinned.items())):
        raise Blocked
    entries = {}
    total = 0
    for name, digest in files.items():
        if name != "go.mod" and name not in pinned and (not SOURCE_NAME.fullmatch(name)
                                  or {"vendor", "testdata"}.intersection(name.split("/")[:-1])):
            raise Blocked
        if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
            raise Blocked
        data = bounded_read(local_path(directory, name), 16384)
        total += len(data)
        if total > 65536 or hashlib.sha256(data).hexdigest() != digest or (name != "go.mod" and DIRECTIVE.search(data)):
            raise Blocked
        entries[name] = data
    config = entries["go.mod"].decode("utf-8")
    if pinned:
        declaration = f"\nrequire {VENDOR_MODULE} {VENDOR_VERSION}\n"
        if not config.endswith(declaration):
            raise Blocked
        config = config[:-len(declaration)]
    mod = MODULE.fullmatch(config)
    if not mod or (pinned and (mod.group(1) == VENDOR_MODULE or mod.group(1).startswith(VENDOR_MODULE + "/"))):
        raise Blocked
    approval = {"source": source, "sha256": pin, "module": mod.group(1), **manifest}
    if pinned:
        approval["vendored_dependency"] = {"package": VENDOR_PACKAGE, "version": VENDOR_VERSION}
    return entries, approval
