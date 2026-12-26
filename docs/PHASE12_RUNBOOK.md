# Phase 12 local verification

Run from the existing project root in PowerShell. All commands below run offline. The four named projects are enrolled.

```powershell
# Run from the repository root.
$python = '.\.venv\Scripts\python.exe'
& $python -I -S -B src/assessment.py inventory
& $python -I -S -B src/assessment.py specifications
& $python -I -S -B src/assessment.py research-status
& $python -I -S -B src/assessment.py knowledge 'circom r1cs public witness'
& $python -I -S -B src/assessment.py dashboard p12-deep-models --debug
$job = & $python -I -S -B src/assessment.py start p12-deep-models --queue-only | ConvertFrom-Json
& $python -I -S -B src/assessment.py resume $job.id
& $python -I -S -B src/assessment.py report $job.id
& $python -I -S -B src/assessment.py export $job.id
```

Use `status $job.id` and `cancel $job.id` with the same CLI. The report retains individual engine evidence and the dashboard omits raw process output. Start separate jobs for each manifest package with `start p12-market`, `start p12-bridge`, and `start p12-authorization`. `report` checks the stored artifact hash. A repeated export requires a new job because exports are written once.

To select individual models, enroll an unused scope name. Omit optional engines by naming the wanted subset. A selected missing runtime yields an unavailable engine row. Live providers are unnecessary.

```powershell
& $python -I -S -B src/assessment.py models p12-circuit-example --module Q --engine circuit
& $python -I -S -B src/assessment.py start p12-circuit-example
& $python -I -S -B src/assessment.py models p12-settlement-only --module O --engine z3 --engine cvc5 --engine state-space
& $python -I -S -B src/assessment.py start p12-settlement-only
```

To reenroll the checked-in fixtures under new names, use the reviewed manifest digests below and explicit authorization. A changed package requires individual source and specification review before repinning.

|Source|Manifest SHA-256|
|---|---|
|assessments/p12-market|`38ec9433773d9268de0cad13ccb223a1b8ff53da007253f3e5799cfbdb3aa0e3`|
|assessments/p12-bridge|`40a0e850ebe5c7e1c0c971ce8474d5609dd09b8cc2d55f5ed1f326aa3d1ef822`|
|assessments/p12-authorization|`055063677b5dc0a4442c5a05cadac8c4cb813401f507caddf5660c3e667ac50a`|

```powershell
& $python -I -S -B src/assessment.py enroll p12-market-repeat --source assessments/p12-market --manifest-sha256 38ec9433773d9268de0cad13ccb223a1b8ff53da007253f3e5799cfbdb3aa0e3 --authorize-local-analysis
& $python -I -S -B src/assessment.py start p12-market-repeat
& $python -I -S -B -m unittest discover -s tests -q
& $python -I -S -B tests/test_vault.py --wsl
```

## Rebuild or restore dependencies

Existing tools and the Ubuntu 24.04 job environment use the prior project setup. The project already contains the pinned optional Phase 12 runtimes. Circom is the official x86-64 Linux artifact. A PowerShell recovery inside the project uses its exact release and SHA-256 before copying it into the runner path.

```powershell
$circomArtifact = 'runs/circom-2.2.3.review'
Invoke-WebRequest -Uri 'https://github.com/iden3/circom/releases/download/v2.2.3/circom-linux-amd64' -OutFile $circomArtifact
if ((Get-FileHash -LiteralPath $circomArtifact).Hash -ne '85342c7ff332d948df7c0c50ecf201e6129349aef550ce873f3c811b79fe53a3') { throw 'Circom digest mismatch' }
Copy-Item -LiteralPath $circomArtifact -Destination 'tools/vault-runtime/circom-2.2.3'
```

Rust is built from checked-in project source using the official 1.92.0 Linux x86-64 compiler and musl target standard library. The archives come from `https://static.rust-lang.org/dist/` and were checked against its published SHA-256 files. Extract each reviewed archive to a project-local build directory. The checked `rustc` binary remains in its upstream archive layout. Point the compiler at the musl standard library in the separate upstream archive as shown below.

|Archive|SHA-256|
|---|---|
|rustc-1.92.0-x86_64-unknown-linux-gnu.tar.xz|`78b2dd9c6b1fcd2621fa81c611cf5e2d6950690775038b585c64f364422886e0`|
|rust-std-1.92.0-x86_64-unknown-linux-musl.tar.xz|`11f0b7efccdb5e7972e3c0fc23693a487abc28b624675c08161d055a016d527e`|

Run in WSL from the project root after placing the two verified archives in `runs/rust-build/`.

```sh
set -eu
review="$PWD/runs/rust-build"
compiler=rustc-1.92.0-x86_64-unknown-linux-gnu
stdlib=rust-std-1.92.0-x86_64-unknown-linux-musl
target=x86_64-unknown-linux-musl
printf '%s  %s\n' \
    78b2dd9c6b1fcd2621fa81c611cf5e2d6950690775038b585c64f364422886e0 "$review/$compiler.tar.xz" \
    11f0b7efccdb5e7972e3c0fc23693a487abc28b624675c08161d055a016d527e "$review/$stdlib.tar.xz" |
    sha256sum --check
tar -xJf "$review/$compiler.tar.xz" -C "$review"
tar -xJf "$review/$stdlib.tar.xz" -C "$review"
rustc="$review/$compiler/rustc/bin/rustc"
linker="$review/$compiler/rustc/lib/rustlib/x86_64-unknown-linux-gnu/bin/rust-lld"
sysroot="$review/$stdlib/rust-std-$target"
for profile in test release; do
    case "$profile" in
      test) set -- --test ;;
      release) set -- -C opt-level=2 -C strip=symbols ;;
    esac
    "$rustc" --edition=2021 --target "$target" --sysroot "$sysroot" \
        -C linker="$linker" -C linker-flavor=ld.lld "$@" \
        fixtures/native-accounting/ledger.rs -o "$review/native-ledger-$profile"
done
"$review/native-ledger-test"
sha256sum "$review/native-ledger-release"
```

The deployed Rust binary rebuilt reproducibly at `25f8f09298ddec4d17b0d24abddc6412fe0d614d4c614ca55c6a071cf9491b8c`. Compare that digest before restoring a missing `tools/vault-runtime/native-ledger-rust` from the release build.

```sh
printf '%s  %s\n' 25f8f09298ddec4d17b0d24abddc6412fe0d614d4c614ca55c6a071cf9491b8c \
    "$review/native-ledger-release" | sha256sum --check &&
    test ! -e tools/vault-runtime/native-ledger-rust &&
    install -m 0555 "$review/native-ledger-release" tools/vault-runtime/native-ledger-rust
```

mpmath 1.3.0 already ships in the SymPy runtime. The stress adapter verifies the same wheel digest and imports it only inside its selected run. The Circom and Rust notices are retained under `tools/vendor`. OpenZeppelin sources are already in the approved package with per-source SHA-256 pins. [Phase 11 base runtime recovery](PHASE11_RUNBOOK.md) · [Circom release](https://github.com/iden3/circom/releases/tag/v2.2.3) · [Rust distribution](https://static.rust-lang.org/dist/) · [mpmath distribution](https://pypi.org/project/mpmath/1.3.0/)

## Execution limits

The host run uses the existing 26-second wall budget and 38-second lease. WSL retains network isolation, a read-only runtime, 256 MiB temporary filesystem and the existing PID and CPU controls. Process limits include 10 CPU seconds, 4 GiB virtual address space, 256 KiB output file size, and 64 open descriptors. Circom has a 5-second call timeout, Rust 3 seconds, compiler calls 3 seconds and each Z3 query 2 seconds. Sensitivity and finite enumeration are bounded by their fixed inputs and the enclosing job limit.
