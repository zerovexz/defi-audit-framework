"""Bind the retained Token-2022 ELF to its upstream distribution as data."""
from io import BytesIO
from hashlib import sha256
import json
from pathlib import Path
import sys
import tarfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import integrated_token2022 as token
from litesvm_preflight import ROOT, RELEASES, pinned as lite_pin, verified

NAME = "spl_token_2022-11.0.0.so"
CANDIDATE = f"research/advanced-program/solana/token-candidates/{NAME}"
ELF_SHA256 = "495e9d7680dd555cb126a6a8e5464af5be9b01f02f2cd70634352722d22e3cad"


def report():
    version, archive_sha, revision, path_in_repo, _ = RELEASES["litesvm"]
    stem = f"litesvm-{version}"
    candidate = verified(ROOT, CANDIDATE, ELF_SHA256, 1 << 20)
    distribution = lite_pin(ROOT, stem + ".crate", archive_sha, 1 << 20)
    with tarfile.open(fileobj=BytesIO(distribution), mode="r:gz") as archive:
        def entry(name, limit):
            member = archive.getmember(f"{stem}/{name}")
            if not member.isfile() or member.size > limit:
                raise ValueError(f"unexpected LiteSVM release entry: {name}")
            with archive.extractfile(member) as source:
                return source.read()
        embedded = entry(f"src/programs/elf/{NAME}", 1 << 20)
        wiring = entry("src/programs/mod.rs", 8192).decode()
        vcs = json.loads(entry(".cargo_vcs_info.json", 1024))
    if (embedded != candidate or vcs != {"git": {"sha1": revision}, "path_in_vcs": path_in_repo}
            or f'include_bytes!("elf/{NAME}"),\n        &bpf_loader_upgradeable::id(),' not in wiring):
        raise ValueError("Token-2022 distribution identity changed")
    approved, _ = token.approval()
    if approved["bindings"]["program"]["sha256"] != ELF_SHA256:
        raise ValueError("Token-2022 accepted program differs from distribution")
    source_crate = "research/integrated-assessment-v1/solana/spl-token-2022/spl-token-2022-11.0.0.crate"
    source_sha = "2f0e045d23300c8c9f57e52fa7a1103a20a707cc02080db929c2ff09044aa06a"
    raw = verified(ROOT, source_crate, source_sha, 8 << 20)
    with tarfile.open(fileobj=BytesIO(raw), mode="r:gz") as archive:
        member = archive.getmember("spl-token-2022-11.0.0/.cargo_vcs_info.json")
        if not member.isfile() or member.size > 1024:
            raise ValueError("unexpected source revision entry")
        with archive.extractfile(member) as stream:
            source_vcs = json.load(stream)
    return {
        "schema": 1, "candidate": CANDIDATE, "bytes": len(candidate), "elf_sha256": sha256(candidate).hexdigest(),
        "distribution_match": True, "distribution": stem, "distribution_sha256": archive_sha,
        "distribution_source_revision": revision, "distribution_loader": "BPFLoaderUpgradeable",
        "approved_experiment_loader": approved["loader"],
        "token_source_crate": source_crate, "token_source_sha256": source_sha,
        "token_source_crate_revision": source_vcs["git"]["sha1"],
        "binary_source_equivalence": False, "runtime_performed": False,
    }


if __name__ == "__main__":
    print(json.dumps(report(), indent=2, sort_keys=True))
