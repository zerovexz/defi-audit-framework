"""Verify the locked Vyper wheels and stage their contents for the Linux jail."""
import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path, PurePosixPath
import re
import stat
from zipfile import ZipFile


def unpack(lock, wheelhouse, target, max_expanded_mib=32):
    entries = json.loads(lock.read_text(encoding="utf-8"))
    if not 1 <= max_expanded_mib <= 192:
        raise ValueError("unsupported wheel staging budget")
    budget = max_expanded_mib * 1024 * 1024
    target.mkdir()
    for entry in entries:
        name = entry["filename"]
        if not re.fullmatch(r"[a-zA-Z0-9._-]+\.whl", name):
            raise ValueError("invalid wheel name")
        path = wheelhouse / name
        if path.stat().st_size > min(max_expanded_mib, 64) * 1024 * 1024:
            raise ValueError("wheel too large")
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != entry["sha256"]:
            raise ValueError("wheel digest mismatch")
        with ZipFile(BytesIO(raw)) as file:
            for info in file.infolist():
                relative = PurePosixPath(info.filename)
                mode = info.external_attr >> 16
                if (relative.is_absolute() or ".." in relative.parts or "\\" in info.filename or ":" in info.filename
                        or stat.S_ISLNK(mode)):
                    raise ValueError("unsafe wheel member")
                budget -= info.file_size
                if budget < 0:
                    raise ValueError("wheel closure too large")
                if info.is_dir():
                    continue
                output = target.joinpath(*relative.parts)
                output.parent.mkdir(parents=True, exist_ok=True)
                with output.open("xb") as writer:
                    writer.write(file.read(info))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lock", type=Path)
    parser.add_argument("wheelhouse", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--max-expanded-mib", type=int, default=32)
    args = parser.parse_args()
    unpack(args.lock, args.wheelhouse, args.target, args.max_expanded_mib)
