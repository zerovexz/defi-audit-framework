# Third-party notices

The two files under `fixtures/sequence/vendor/` are verbatim from Chimera (Recon-Fuzz and contributors) at commit `463c0d4134931de315234be94eb21f1f032ea138`. The upstream files identify their license with the MIT SPDX tag and do not give a separate copyright line. The files retain the exact upstream headers. [Asserts.sol](https://github.com/Recon-Fuzz/chimera/blob/463c0d4134931de315234be94eb21f1f032ea138/src/Asserts.sol) · [CryticAsserts.sol](https://github.com/Recon-Fuzz/chimera/blob/463c0d4134931de315234be94eb21f1f032ea138/src/CryticAsserts.sol)

## MIT permission notice

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the “Software”), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED “AS IS”, WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

Medusa is a separately invoked AGPL-3.0 release binary. The project has not incorporated its source. Verify corresponding source and notices before redistributing any tool bundle. [Medusa license](https://github.com/crytic/medusa/blob/v1.5.1/LICENSE)

## Phase 6 sources

OpenZeppelin Contracts 5.4.0 is used unmodified from its pinned npm archive. Its MIT license is in [the fixture notices](../fixtures/erc4626/licenses/openzeppelin-MIT.txt). The test-only [ConvertProperties.sol](../fixtures/erc4626/ConvertProperties.sol) adapts caller-independence checks from [a16z ERC4626.prop.sol](https://github.com/a16z/erc4626-tests/blob/ac485460e014f22807c1ff687e0b4dc3af96ee40/ERC4626.prop.sol) under the [AGPL-3.0 license](../fixtures/erc4626/licenses/a16z-AGPL-3.0.txt). Hypothesis (MPL-2.0) and Sorted Containers (Apache-2.0) are unmodified wheels. Their license notices are preserved in wheel metadata. Review obligations before redistribution.

## Phase 7 sources

The Pashov [entry_points.py](https://github.com/pashov/skills/blob/eacfc09b365d2697b83355909d0300607e596ffc/x-ray/scripts/entry_points.py) file is unchanged. Its [MIT license](../tools/vendor/pashov/LICENSE) is retained next to the file. SymPy and mpmath are verified unmodified wheels with their upstream notices included. Echidna is a separately invoked AGPL-3.0 binary, qualified for startup only. [Echidna license](https://github.com/crytic/echidna/blob/v2.4.0/LICENSE)

## Phase 8 sources

Echidna 2.4.0 is a separate AGPL-3.0 runtime. Phase 8 runs it with the previously installed Crytic Compile 0.3.11 and pinned solc. No Echidna source is incorporated in project modules. [Echidna source and license](https://github.com/crytic/echidna/tree/v2.4.0) · [Crytic Compile](https://github.com/crytic/crytic-compile)

Halmos 0.3.3 is a separately invoked AGPL-3.0 Python package. Its wheel and dependency metadata are retained in the runtime package. Gambit 1.0.6 is a separately invoked MIT release. Pin and release information are in the runbook. [Halmos license](https://github.com/a16z/halmos/blob/main/LICENSE) · [Gambit v1.0.6 source and license](https://github.com/Certora/gambit/tree/v1.0.6)

The original MIT notice is included in `tools/vault-runtime/counterflow-solver.tar.gz` with `solver/check.py` and `solver/models.py`. The two upstream files run with a local input wrapper. [Pinned Counterflow source and license](https://github.com/KryptosAI/counterflow/tree/14f0ba44c4d351ca3971d573e82c8d13ea981a47)

The historical registry links to each publisher and contains original project summaries. Repository-specific terms remain with each linked source. [Phase 8 runbook](PHASE8_RUNBOOK.md)

## Phase 9 independent package

The original OpenZeppelin Contracts v4.9.6 `contracts/utils/math/Math.sol` and MIT license are installed under `assessments/oz-math/`. The Solidity file is unchanged and pinned at SHA-256 `85a2caf3bd06579fb55236398c1321e15fd524a8fe140dff748c0f73d7a52345`. The library is an assessment input. Its local recorder is project-authored. [Upstream source](https://github.com/OpenZeppelin/openzeppelin-contracts/blob/v4.9.6/contracts/utils/math/Math.sol) · [Upstream license](https://github.com/OpenZeppelin/openzeppelin-contracts/blob/v4.9.6/LICENSE) · [Retained license](../assessments/oz-math/LICENSE)

## Phase 10 independent packages

|Package|Pinned revision and license|
|---|---|
|Solidity by Example staking and AMM|MIT source. License retained in both package directories. [Pinned source and license](https://github.com/solidity-by-example/solidity-by-example.github.io/tree/5bcdca0239409d7336a07b66a6fca8d0bcc710e6)|
|Compound fixed-point library|BSD-3-Clause source. [Pinned upstream source and license](https://github.com/compound-finance/compound-protocol/tree/a3214f67b73310d547e00fc578e8355911c9d376)|
|Solmate ERC-4626 closure|Four unchanged AGPL-3.0-only source files, with the original repository license pointer and the AGPL text retained. The local linked harness carries the same SPDX identifier. [Pinned upstream source](https://github.com/transmissions11/solmate/tree/89365b880c4f3c786bdd453d4b8e8fe410344a69) · [License text](../assessments/p10-vault/AGPL-3.0.txt)|
|OpenZeppelin Ownable2Step closure|Three unchanged MIT dependency files. [Pinned upstream source and license](https://github.com/OpenZeppelin/openzeppelin-contracts/tree/c64a1edb67b6e3f4a15cca8909c9482ad33a02b0)|

Manifests record every selected source digest and notice. Sources are local assessment inputs, with project-owned recorders and separate specifications.

## Phase 11 new dependencies and source

- cvc5 1.5.0 is a separately invoked Linux binary acquired from its checksum-verified official archive. The project keeps the upstream BSD-style cvc5 notice and bundled dependency licenses under `tools/vendor/cvc5-notices`. [Official release](https://github.com/cvc5/cvc5/releases/tag/cvc5-1.5.0)
- SimPy 4.1.1 is an unchanged MIT wheel. Its metadata and license remain inside the pinned runtime artifact. [Official wheel](https://pypi.org/project/simpy/4.1.1/)
- OpenZeppelin SafeERC20 is an unchanged MIT source closure from the pinned 5.4.0 revision. The local harness is separate. [Upstream](https://github.com/OpenZeppelin/openzeppelin-contracts/tree/c64a1edb67b6e3f4a15cca8909c9482ad33a02b0) · [Retained notice](../assessments/p11-token-compat/LICENSE)
- The native ledger is project-owned Go source built against the installed standard library. No extra Go module or dependency was fetched.

## Phase 12 dependencies

- OpenZeppelin Contracts v5.4.0 supplies the unchanged 19-file source closure in `assessments/p12-authorization/contracts/`. Each source is pinned in the package manifest. The local ledger and harness are project-owned. [Pinned MIT upstream source](https://github.com/OpenZeppelin/openzeppelin-contracts/tree/c64a1edb67b6e3f4a15cca8909c9482ad33a02b0) · [Retained MIT notice](../assessments/p12-authorization/LICENSE)
- Circom 2.2.3 is the unchanged official Linux x86-64 executable invoked as a separate process. The GPL-3.0 notice is retained in `tools/vendor/circom-notices/COPYING`. [Pinned release and source](https://github.com/iden3/circom/releases/tag/v2.2.3)
- The native Rust accounting fixture uses Rust 1.92.0 and the Linux musl standard library from the official archives. The compiler stays outside the runner. Retained MIT and Apache-2.0 notices are in `tools/vendor/rust-notices`. [Rust release source](https://github.com/rust-lang/rust/tree/1.92.0)
- The independent precision comparison reuses the already pinned mpmath 1.3.0 BSD-3-Clause wheel. Solidity SMTChecker reuses the pinned Solidity compiler and Z3. [Runtime pins and reproducibility](PHASE12_RUNBOOK.md)

## Phase 13 dependencies

- The unchanged official TLC v1.8.0 JAR ships with its retained MIT notice in `tools/vendor/tlc-notices`. The unmodified Temurin 17.0.17+10 JRE archive retains its OpenJDK licensing and notice directory, including GPLv2 with the Classpath Exception where applicable. [TLC release](https://github.com/tlaplus/tlaplus/releases/tag/v1.8.0) · [Temurin release](https://github.com/adoptium/temurin17-binaries/releases/tag/jdk-17.0.17%2B10)
- The gnark test executable links Apache-2.0 gnark v0.16.5 and gnark-crypto, with its pinned Go modules. Notices and checksums for the 14 linked modules and the Go standard library notices are retained in `tools/vendor/gnark-notices`. The project-owned source and complete build dependency lock are in `fixtures/proofs`. [gnark source release](https://github.com/Consensys-Incorporated/gnark/releases/tag/v0.16.5) · [Linked module inventory](../tools/vendor/gnark-notices/modules.json)
- The MIT OpenZeppelin sources for Ownable2Step, Ownable, Context and ReentrancyGuard are unchanged from v5.4.0. The approved recovery manifest pins each file and its notice. [Pinned source revision](https://github.com/OpenZeppelin/openzeppelin-contracts/tree/c64a1edb67b6e3f4a15cca8909c9482ad33a02b0) · [Retained notice](../assessments/p13-recovery/LICENSE)

## Phase 14 dependencies

- The project uses unchanged OpenZeppelin Contracts v5.4.0 source files for its local token and proxy fixtures. Source and license digests are retained in their approved manifests. [Pinned source](https://github.com/OpenZeppelin/openzeppelin-contracts/tree/c64a1edb67b6e3f4a15cca8909c9482ad33a02b0) · [Token package notice](../assessments/p14-token-delivery/LICENSE) · [Proxy package notice](../assessments/p14-proxy-migration/LICENSE)
- OpenZeppelin Upgrades Core 1.48.0 is an MIT-licensed storage comparison library. Its pinned upstream notice is at `tools/vendor/upgrades-core-notices/OZ-UPGRADES-CORE-LICENSE`. The unmodified Node.js 24.12.0 release archive and its retained license are pinned separately. Transitive package notices remain inside the archived dependency directories. [Pinned Upgrades repository](https://github.com/OpenZeppelin/openzeppelin-upgrades/tree/54bb8bb913c2d52f417d3bcf1ef94e9061b89da8) · [Node release](https://nodejs.org/dist/v24.12.0/) · [Reviewed package integrity lock](../tools/locks/upgrades-core-package-lock.json)
- The native batch executables use the existing reviewed Go and Rust standard-library toolchains and no additional modules. The prior notices apply to those toolchains. [Build commands and artifact pins](PHASE14_RUNBOOK.md)

## Phase 15 addition

Scribble is Apache-2.0, version 0.7.10, upstream commit `8fef54864fa77527825714eab26d50b7823be4fa`. The notice is retained at [tools/vendor/scribble-notices/LICENSE](../tools/vendor/scribble-notices/LICENSE). The approved Node closure preserves license texts in the dependency archive. The [npm lock](../tools/locks/scribble-package-lock.json) records package versions, official registry URLs and integrity digests. The [verified npm manifest](https://registry.npmjs.org/eth-scribble/0.7.10) records the package SHA-512. The runner reuses pinned Node 24.12.0 and adds the official native Solc 0.8.29 binary for the approved transformation. [Scribble source](https://github.com/ConsenSysDiligence/scribble/tree/8fef54864fa77527825714eab26d50b7823be4fa) · [Runtime digests and restoration](PHASE15_RUNBOOK.md#restore-scribble)

The new proof framing fixture uses the existing gnark v0.16.5 family and checked Go module versions. See the [fixture dependencies](../fixtures/proof-framing/go.mod) and [existing notices](../tools/vendor/gnark-notices).

## Phase 16 licenses

Vyper 0.4.3 and Alloy 6.2.0 declare Apache-2.0 in the official Vyper wheel metadata and Alloy Maven POM. Their upstream licenses are retained at [Vyper notice](../tools/vendor/vyper-notices/LICENSE) and [Alloy notice](../tools/vendor/alloy-notices/LICENSE). The [eight-wheel Vyper lock](../tools/locks/vyper-0.4.3-wheels.json) records official URLs and published hashes. Wheel notice files are preserved within the staged runtime archive. Alloy's unmodified Maven artifact retains its bundled license texts, including the SAT4J notice. The adapter uses pure Java SAT4J. See the [runbook](PHASE16_RUNBOOK.md) for hashes and verification.

## Phase 17 licenses

- The six external Nethereum JSON files retain their original bytes and [MIT notice](../fixtures/reference-proof/LICENSE). The source revision and published expected behavior are recorded in the [fixture provenance](../fixtures/reference-proof/README.md).
- SciPy 1.16.3 and NumPy 2.2.6 use the unmodified wheels from the official repository. Their BSD notices and the wheel-bundled dependencies' notices remain inside the staged runtime archive. The [wheel lock](../tools/locks/scipy-1.16.3-wheels.json) records official download URLs and evidence digests.
- The unmodified hevm 0.58.0 executable is invoked separately. The [AGPL-3.0 notice](../tools/vendor/hevm-notices/LICENSE) is retained next to the integration. The [upstream pinned source](https://github.com/argotorg/hevm/tree/8963e3df0a95936fd34b348afe55e5ac03510236) and [artifact verification](PHASE17_RUNBOOK.md#restore-hevm-0580) document the binding.

## Phase 18 licenses

- Semgrep CE 1.189.0 is a separately invoked upstream core with LGPL-2.1-or-later metadata and a retained [LGPL notice](../tools/vendor/phase18-notices/semgrep-LICENSE). The release wheel supplies its two staged native libraries. [Official wheel](https://pypi.org/project/semgrep/1.189.0/)
- evmone 0.26.0 is a separately invoked upstream program and library. Its [Apache-2.0 notice](../tools/vendor/phase18-notices/evmone-LICENSE) and signed release are recorded. [Official release](https://github.com/ipsilon/evmone/releases/tag/v0.26.0)
- The small CurveSim 0.5.0 archive retains the original MIT and applicable module notices. It also retains gmpy2 2.2.1 wheel metadata and its LGPL/GPL notice files. [Pinned wheels](../tools/locks/curvesim-0.5.0-wheels.json) · [Canonical project license](https://github.com/curveresearch/curvesim/blob/main/LICENSE.md)


## Phase 19 licenses

Staticcheck 2026.2.2 retains the upstream [MIT notice](../tools/vendor/phase19-notices/staticcheck-LICENSE). The scoped Go 1.27.5 closure retains the [BSD-3-Clause license](../tools/vendor/phase19-notices/go-LICENSE) and includes PATENTS in the runtime archive. The official archive SHA-256 and the deterministic subset digest appear in the [Phase 19 runbook](PHASE19_RUNBOOK.md#restore-the-pinned-native-analysis-runtime).

## Phase 22 licenses

The isolated Go fixture vendors only the pinned `golang.org/x/exp/constraints` source and its [BSD-style license](../assessments/p22-go-vendor/vendor/golang.org/x/exp/LICENSE). Its upstream version, Go checksum and selected file hashes appear in the [provenance and package manifest](../assessments/p22-go-vendor/README.md). The two Solidity fixtures reuse the byte-identical OpenZeppelin sources and MIT license recorded in the older approved fixture manifests.

## Phase 23 licenses

The official Linux Rust 1.92.0, GNU standard library, Cargo and Clippy component archives retain their original upstream notices and bundled third-party terms. Rust and Clippy use MIT or Apache-2.0. Cargo carries its MIT and Apache-2.0 license texts and associated notices. The standalone workspace consists of project-owned sources with one local path dependency. The existing credit fixture reuses the project-owned MIT-licensed Phase 17 quote policy byte for byte. [Component hashes](../tools/locks/rust-1.92.0-native-tools.json) · [Cargo source](https://github.com/rust-lang/cargo) · [Clippy source](https://github.com/rust-lang/rust-clippy)

## Phase 24 licenses

The vault comparison retains the [OpenZeppelin MIT notice](../assessments/p24-vault-comparison/OZ-LICENSE) and the [Solmate upstream notice](../assessments/p24-vault-comparison/SOLMATE-LICENSE) with its [AGPL-3.0 text](../assessments/p24-vault-comparison/SOLMATE-AGPL-3.0.txt). The approved package manifest pins every byte-preserved upstream Solidity file. [Source revisions and contribution](FRAMEWORK_REUSE.md#phase-24-implementation-comparison)

## Phase 25 licenses

The new role lifecycle package retains the [OpenZeppelin MIT notice](../assessments/p25-role-lifecycle/OZ-LICENSE) alongside five byte-preserved upstream Solidity files. The Sobol estimators retain the [SALib MIT license](../tools/vendor/salib-1.5.2/LICENSE). The reused NumPy wheel notices remain within the existing runtime archive. [Source release and local hashes](FRAMEWORK_REUSE.md#phase-25-component-adoption)

## Phase 26 licenses

The pinned Why3 archive retains the Ubuntu copyright file and its component license entries. The OR-Tools graph archive retains the wheel's Apache-2.0 license and its shipped native libraries. The Quint npm bundle retains individual package notices. The signed Go Ethereum interpreter retains its [distribution notice](../tools/vendor/geth-evm-1.17.11/COPYING). Clippy reuses the official Rust component archives and notices. [Source versions and contribution](FRAMEWORK_REUSE.md#phase-26-runtime-and-source-adoption)

## Astra handover licenses

The pinned strategy-unwind fixture retains the upstream [OpenZeppelin MIT notice](../assessments/astra-vault-unwind/OZ-LICENSE) and five byte-preserved Contracts 5.4.0 sources. The named payout test mutations are project-owned and use the standard library from the already pinned runner environment. [Source provenance](FRAMEWORK_REUSE.md#astra-handover-adoption)

## Mutation, Solana and circuit follow-up

The Mutmut 3.10.0 runtime retains the notices from its 19 pinned wheels. Its [builder](../tools/build_mutmut.py) checks wheel RECORD contents and omits Coverage's startup `.pth` file. [Exact runtime lock](../tools/locks/mutmut-3.10.0.json) · [Bounded results](ASTRA_MUTMUT_CIRCUIT_RESULTS.md)

The direct Rust LiteSVM fixture retains the Apache-2.0 text at the exact source revisions of [LiteSVM 0.15.2](../tools/downloads/local-svm/litesvm-0.15.2-LICENSE) and [Solana System Program 4.1.2](../tools/downloads/local-svm/solana-system-program-4.1.2-LICENSE). All 314 selected dependencies declare licenses. The original graph flagged 117 without bundled notice files; [per-crate reconciliation](RUST_NOTICE_RECONCILIATION.md) now verifies upstream exact-revision texts for 111 and qstring's embedded MIT text, leaving five unresolved. The [retained index](../tools/vendor/litesvm-notices/index.json) records every crate and missing material. This does not establish complete redistribution qualification. The pinned native Ubuntu packages retain their upstream package notices. The Solders/jsonalias route remains unqualified. [Full qualification record](LITESVM_DEPENDENCY_QUALIFICATION.md)

The same-artifact Circom prover reuses the existing 14-module gnark closure, Go checksum lock and retained [module notices](../tools/vendor/gnark-notices/modules.json). The separate pairing executable links only gnark-crypto and bitset. Both use the existing Go standard-library notices. A byte-pinned local file proxy restores the same modules without a network download during the reproducible build. The importer, control driver, replay and host grader are project-owned. [Build and execution binding](CIRCOM_PROOF_RESULTS.md)
