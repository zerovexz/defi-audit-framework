# LiteSVM dependency qualification

The direct Rust adapter qualified for the built-in System Program pilot in two isolated runs. The Solders 0.29.0 route remains unqualified under the project's recorded-license policy. [Reproduction](ASTRA_RUNBOOK.md#repeat-the-system-program-pilot)

## Python wheel route

- The [Solders 0.29.0 PyPI wheel](https://pypi.org/pypi/solders/0.29.0/json) for Linux x86-64 ABI3 has SHA-256 `00524baf575ae5edb2ba43cdb1d80491c59efdc16b48fec96a6f929c0401d0e4`. Its [pinned upstream source](https://github.com/kevinheavey/solders/tree/87be4e8194a0dbda911057226b7f797a2ed21eec) declares `typing-extensions>=4.2.0` and `jsonalias==0.1.1`. The latter appears only in a type stub, but it remains a declared dependency. Static ELF inspection reported glibc and standard companion libraries; runtime compatibility is unverified. The wheel includes Apache-2.0 text and an SBOM; the Cargo workspace declares MIT, so the distribution and workspace records must be tracked separately.
- [jsonalias 0.1.1](https://pypi.org/pypi/jsonalias/0.1.1/json) lacks a license file and license metadata in both release formats. Local artifacts match wheel SHA-256 `a56d2888e6397812c606156504e861e8ec00e188005af149f003c787db3d3f18` and sdist SHA-256 `64f04d935397d579fc94509e1fcb6212f2d081235d9d6395bd10baedf760a769`. The independent review identified the [matching release source](https://github.com/kevinheavey/jsonalias/tree/f725a73f58e4d72068193f3e2db98175920d2781) and the [maintainer's later response](https://github.com/kevinheavey/jsonalias/issues/4#issuecomment-6522201546), which did not confirm the license of 0.1.1.
- The [October 30, 2022 license commit](https://github.com/kevinheavey/jsonalias/commit/2a98db9c4024b1914f198f088f2aaa15a8cd7423) adds MIT for 0.1.2. The installed package files are byte-identical across the two versions, but neither that match nor downstream package metadata establishes an explicit upstream license for the 0.1.1 distribution. Substituting 0.1.2 in an otherwise unchanged Solders deployment would violate its requirement pin.
- The [historical PyPI terms](https://github.com/pypi/warehouse/blob/28623ce26e3d5adb3be614c37245156031fdf476/policies/terms.md) grant reproduction and distribution rights in the original form for uploads lacking a license; the terms exclude derivative works. Astra identified this as a possible basis for retaining the unchanged wheel, with upstream declaration recorded as `NOASSERTION`. It does not establish the required explicit package license or settle application to extracted/repacked runtime files. No exception was adopted.

## Direct Rust route

|Candidate|Package license|Registry SHA-256|
|---|---|---|
|[LiteSVM 0.15.2](https://crates.io/crates/litesvm/0.15.2)|Apache-2.0|`f959134a3232f13a9c38786c49aa0778cb96b5b8559b8429aaef5cc5415f4d18`|
|[solana-system-program 4.1.2](https://crates.io/crates/solana-system-program/4.1.2)|Apache-2.0|`64154747d8e97a2ac1869e7633b9d5b8cac01d1ca99cf05f5910eb4b5718fbbc`|

The [fixture](../fixtures/litesvm-system-transfer/src/main.rs) uses `LiteSVM::default()` with explicitly configured features, builtins, sysvars, signature verification and blockhash checking. It omits the default SBF program loader. The native System Program handles every measured transfer. The signer is synthetic and all three accounts start with 1,000,000,000 lamports each. [Upstream example](https://github.com/LiteSVM/litesvm/blob/2c4534aed9b9aa76641af6bee6a1fcefb0b946be/crates/litesvm/src/lib.rs#L23-L54)

The upstream Cargo v4 lock (`ab6381e6961d21bb0ce1d0ad1831a7a0a9ffd6d2e9c715150c58c2ac750a9154`) contains 439 entries. The [fixture lock](../fixtures/litesvm-system-transfer/Cargo.lock) has 335 entries, comprising the local fixture, 314 selected Linux dependencies and 20 resolver-only packages. The [Linux graph](../tools/locks/litesvm-linux.json) includes 29 build scripts and 27 procedural macros. Cargo metadata matched the pinned package names, versions, features, dependency edges and targets before compilation. No OpenSSL crate was selected.

All 314 selected dependencies declare licenses. The original filename inventory flagged 117 without bundled notice files. The new per-crate reconciliation verifies exact-revision upstream texts for 111 and qstring's full embedded MIT text for one; five remain unresolved. Both top-level Apache-2.0 texts are retained at the exact [LiteSVM](../tools/downloads/local-svm/litesvm-0.15.2-LICENSE) and [System Program](../tools/downloads/local-svm/solana-system-program-4.1.2-LICENSE) source revisions. Redistribution qualification remains open. [Reproducible notice index and exact gaps](RUST_NOTICE_RECONCILIATION.md)

The [offline builder](../tools/build_litesvm.sh) restored Rust 1.92.0, [eight Ubuntu packages](../tools/locks/litesvm-native.json) from the March 10, 2026 snapshot and [28 host libraries](../tools/locks/litesvm-host.sha256). Two clean builds in separate network-isolated WSL sandboxes produced identical 20,115,152-byte binaries.

|Input or output|SHA-256|
|---|---|
|Fixture source|`146debfe52a623ea9c7bb882f743e00d67285f68567c44304e19df986d55524d`|
|Fixture lock|`2e41d73af7bdb0872ca3f5c2741928b375345ab73095a7a2141932365ba6c67a`|
|Linux graph|`0288848cf1c56fc67abda2261b74e137ee882d11032fd455afbd306230fcc196`|
|Linux binary|`5b6fa35a8e43c85faa7b75e124e9064bec2dd9f23a2d9ab1ccd6fde14c51e0c6`|

## Measured results

Both jobs passed all seven containment checks. The [independent grader](../src/litesvm_evidence.py) checked 26 records per run against its own fixed identities, owners, balances, fee schedule and transaction model. Both raw transcripts have SHA-256 `4392f60ba394eab970207d25d33ea5932422bb3e05055ac612c44a063c76ee15`. The repeat confirms reproducibility and contributes no additional labels.

|Operation|Payer change|Recipient change|Third account change|Fee|Outcome|
|---|---:|---:|---:|---:|---|
|Send 17|−5,017|+17|0|5,000|Committed|
|Send 9 to third, then 2,000,000,000 to recipient|−5,000|0|0|5,000|Instruction 1 returned custom error 1. The first transfer rolled back.|

Both simulations left all three persistent accounts unchanged. The successful simulation predicted the two writable balances. The rejected simulation reported the same fee and error as the send. The total balance fell by 10,000 lamports across the two sends. Custom SBF, CPI, SPL tokens and production clusters remain outside this fixture.

|Queue export|Artifact SHA-256|
|---|---|
|[First run](../runs/exports/42e23e4a89814f6fbc321b6201fc855b.json)|`c3e908f3ac4e40d728ec3667b6ae26fa2d02eef3099992a6e10678736f945fb5`|
|[Repeat](../runs/exports/744619f077294e458437c3f43d48e8e2.json)|`9e9e987419d0d2a941c9fe420dec892707befbf35d10b7af0678d2e98f3aab12`|

Seven new regression tests reject altered account identities, owners, fees, snapshots, error indices, transcript multiplicity, summary deltas, runtime identity and scope. Semantic cases recompute the receipt digest before grading. They passed within the final 220-test host suite (215 passed; five WSL skips), and all five explicitly enabled WSL tests passed separately.

The final GPT-6.1 Sol Ultrafast static review found the fixed-scope coverage promotion justified under the trusted pinned-execution assumptions. It inspected grader and test logic and the documented boundaries without executing the fixtures or tests.
