"""Stage the four unmodified CurveSim StableSwap modules and approved gmpy2 closure."""
import argparse
from pathlib import Path
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vyper_runtime import unpack


SOURCES = ("curvesim/exceptions/__init__.py", "curvesim/pool/base.py", "curvesim/pool/snapshot.py",
           "curvesim/pool/stableswap/pool.py", "curvesim-0.5.0.dist-info/LICENSE.md")
LIBRARIES = ("gmpy2", "gmpy2.libs", "gmpy2-2.2.1.dist-info")


def stage(lock, wheels, output):
    output.mkdir()
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        full = Path(temp) / "wheels"
        unpack(lock, wheels, full)
        for name in SOURCES:
            target = output / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(full / name, target)
        for name in LIBRARIES:
            shutil.copytree(full / name, output / name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lock", type=Path)
    parser.add_argument("wheelhouse", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    stage(args.lock, args.wheelhouse, args.output)
