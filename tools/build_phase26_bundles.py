"""Reproduce the isolated Linux bundles from already downloaded, pinned release archives."""
from gzip import GzipFile
from hashlib import file_digest
import json
from pathlib import Path, PurePosixPath
import stat
import sys
import tarfile
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
GRAPH_FILES = {
    "ortools/__init__.py",
    "ortools/graph/__init__.py",
    "ortools/graph/python/__init__.py",
    "ortools/graph/python/min_cost_flow.cpython-312-x86_64-linux-gnu.so",
    "ortools-9.15.6755.dist-info/licenses/LICENSE",
}


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def allowed(source, name):
    if source == "dafny.zip":
        return name.startswith("dafny/")
    return source == "ortools.whl" and (name in GRAPH_FILES or name.startswith(("ortools/.libs/", "ortools.libs/")))


def pack(source, target):
    seen = set()
    with (ZipFile(source) as archive, target.open("xb") as output,
          GzipFile(filename="", mode="wb", fileobj=output, mtime=0, compresslevel=3) as compressed,
          tarfile.open(fileobj=compressed, mode="w") as tar):
        for item in sorted(archive.infolist(), key=lambda entry: entry.filename):
            if item.is_dir() or not allowed(source.name, item.filename):
                continue
            path = PurePosixPath(item.filename)
            mode = item.external_attr >> 16
            if (path.is_absolute() or ".." in path.parts or path.as_posix() != item.filename
                    or not stat.S_ISREG(mode) or item.filename in seen):
                raise ValueError(f"unapproved archive member: {item.filename}")
            seen.add(item.filename)
            member = tarfile.TarInfo(item.filename)
            member.mode = 0o555 if mode & 0o111 else 0o444
            member.size = item.file_size
            with archive.open(item) as stream:
                tar.addfile(member, stream)
    if not seen or source.name == "ortools.whl" and not GRAPH_FILES <= seen:
        raise ValueError("archive_incomplete")


def pack_tree(source, target, files, executable=()):
    with (target.open("xb") as output,
          GzipFile(filename="", mode="wb", fileobj=output, mtime=0, compresslevel=3) as compressed,
          tarfile.open(fileobj=compressed, mode="w") as archive):
        for path in sorted(files):
            if path.is_symlink():
                raise ValueError("unapproved_tree_link")
            if not path.is_file():
                continue
            name = path.relative_to(source).as_posix()
            member = tarfile.TarInfo(name)
            member.mode = 0o555 if name in executable else 0o444
            member.size = path.stat().st_size
            with path.open("rb") as stream:
                archive.addfile(member, stream)


def why3(source, target):
    root = source / "why3-unpack"
    commands = root / "usr/lib/ocaml/why3/commands/why3prove.cmxs"
    files = [root / "usr/bin/why3", root / "usr/share/doc/why3/copyright", commands]
    files.extend((root / "usr/share/why3").rglob("*"))
    pack_tree(root, target, files, ("usr/bin/why3",))


def quint(source, target):
    root = source / "quint-npm"
    lock = ROOT / "tools/locks/quint-node-0.35.0.json"
    if digest(root / "package-lock.json") != digest(lock):
        raise ValueError("quint_lock_mismatch")
    packages = root / "node_modules"
    files = (path for path in packages.rglob("*")
             if not path.relative_to(packages).parts[0].startswith("."))
    pack_tree(root, target, files)


def geth(source, target):
    with tarfile.open(source, "r:gz") as archive:
        member = archive.getmember("geth-alltools-linux-amd64-1.17.11-8f1cb155/evm")
        if not member.isfile():
            raise ValueError("unexpected_geth_archive_member")
        with archive.extractfile(member) as binary, target.open("xb") as output:
            while chunk := binary.read(1 << 20):
                output.write(chunk)


def build(source_root, target_root, requested):
    assets = json.loads((ROOT / "tools/locks/phase26-engines.json").read_bytes())["releases"]
    assets = {asset["local_runtime"]: asset for asset in assets}
    for name in requested:
        asset = assets[name]
        source = source_root / asset["filename"]
        target = target_root / name
        if asset.get("sha256") and digest(source) != asset["sha256"]:
            raise ValueError("upstream_digest_mismatch")
        if name == "why3-1.6.0.tar.gz":
            why3(source_root, target)
        elif name == "quint-node-0.35.0.tar.gz":
            quint(source_root, target)
        elif name == "geth-evm-1.17.11":
            geth(source, target)
        elif asset["filename"] in {"dafny.zip", "ortools.whl"}:
            pack(source, target)
        else:
            raise ValueError("copy_verified_release_directly")
        if digest(target) != asset["runtime_sha256"]:
            raise ValueError("runtime_digest_mismatch")
        print(target.name, asset["runtime_sha256"])


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:])
