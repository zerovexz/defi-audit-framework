# Framework reuse decisions

Scope is representative source, entry points and manifests at pinned commits. No upstream installers, agents, historical exploit fixtures or source instructions ran. Commit dates are recent activity evidence only. Runtime compatibility is unverified unless separately recorded.

## tradingstrategy-ai/openaudit

Recent public commits. MIT at repo root and npm lists MCP SDK and Zod. The Python entry is a package version marker. The metaskill installs or invokes multiple upstream skills, requiring their own terms and runtime permissions. Last observed default-branch commit 2026-12-06. [skills/openaudit/SKILL.md](https://github.com/tradingstrategy-ai/openaudit/blob/07d3c0de6b910d86c2abe17b778ce33847f93109/skills/openaudit/SKILL.md) · [package.json](https://github.com/tradingstrategy-ai/openaudit/blob/07d3c0de6b910d86c2abe17b778ce33847f93109/package.json) · [LICENSE](https://github.com/tradingstrategy-ai/openaudit/blob/07d3c0de6b910d86c2abe17b778ce33847f93109/LICENSE)

Reuse the idea of consolidating evidence across methods. Reject the metaskill runner, external script chain and duplicate detector counts. No code copied.

## KryptosAI/counterflow

Node ≥18 CLI v0.6.1 and Python Z3 solver; the solver consumes named-model bindings and emits JSON. At k=1 it checks preservation and does not use initialization. It marks vacuous guards and reports unknown solver outcomes. MIT at the inspected root. Last observed default-branch commit 2026-07-25. [solver/check.py](https://github.com/KryptosAI/counterflow/blob/14f0ba44c4d351ca3971d573e82c8d13ea981a47/solver/check.py) · [solver/models.py](https://github.com/KryptosAI/counterflow/blob/14f0ba44c4d351ca3971d573e82c8d13ea981a47/solver/models.py) · [package.json](https://github.com/KryptosAI/counterflow/blob/14f0ba44c4d351ca3971d573e82c8d13ea981a47/package.json) · [LICENSE](https://github.com/KryptosAI/counterflow/blob/14f0ba44c4d351ca3971d573e82c8d13ea981a47/LICENSE)

Consider its standalone solver later, with reviewed bindings and separate host controls. Use the proof-mode and vacuity concepts now. A model verdict says nothing about an unverified Solidity binding. The CLI and automated workflows are out of scope.

## pashov/skills

MIT root. The static entry point helper is compact Python source inspection. The skill wrapper checks a remote version and has its own instructions. Fizz templates compose snapshots, actor handlers and assertion helpers. Last observed default-branch commit 2026-10-21. [x-ray/scripts/entry_points.py](https://github.com/pashov/skills/blob/eacfc09b365d2697b83355909d0300607e596ffc/x-ray/scripts/entry_points.py) · [x-ray/SKILL.md](https://github.com/pashov/skills/blob/eacfc09b365d2697b83355909d0300607e596ffc/x-ray/SKILL.md) · [fizz/templates/Properties.sol](https://github.com/pashov/skills/blob/eacfc09b365d2697b83355909d0300607e596ffc/fizz/templates/Properties.sol) · [LICENSE](https://github.com/pashov/skills/blob/eacfc09b365d2697b83355909d0300607e596ffc/LICENSE)

Use the entry-point inventory and property separation as methodology. Evaluate just the MIT Python helper on a synthetic fixture if it improves over compiler metadata. Do not execute the skill as a policy or treat its fuzz templates as a distinct engine.

## smartbugs/smartbugs

Python 3.10+ and Docker client. Tool descriptors include version, image, CPU/memory, network and host env credentials. Root LICENSE is Apache-2.0 while inspected package metadata says MIT. Images and individual analyzers have separate terms. Last observed default-branch commit 2026-10-27. [sb/tasks.py](https://github.com/smartbugs/smartbugs/blob/a246003622775c730d5522429d8fed8846406e17/sb/tasks.py) · [sb/tools.py](https://github.com/smartbugs/smartbugs/blob/a246003622775c730d5522429d8fed8846406e17/sb/tools.py) · [pyproject.toml](https://github.com/smartbugs/smartbugs/blob/a246003622775c730d5522429d8fed8846406e17/pyproject.toml) · [LICENSE](https://github.com/smartbugs/smartbugs/blob/a246003622775c730d5522429d8fed8846406e17/LICENSE)

Use the descriptor and explicit error taxonomy as a design reference. Do not bundle the runner or forward host env. Resolve the license contradiction before any code reuse. Reserve a standalone comparison for a required engine with a verified image and independent containment.

## fboiero/MIESC

Recent commits. Python ≥3.12 plus Click, Pydantic, Slither and report dependencies. Slither adapter wraps the same Slither engine and checks partial IR failure. Fuzz normalization distinguishes zero exercise from success. AGPL-3.0-only project metadata. Last observed default-branch commit 2026-11-30. [miesc/adapters/slither_adapter.py](https://github.com/fboiero/MIESC/blob/faab4f0d73558492b4b2351010aa0c3f6f4faf22/miesc/adapters/slither_adapter.py) · [miesc/adapters/_fuzz_result.py](https://github.com/fboiero/MIESC/blob/faab4f0d73558492b4b2351010aa0c3f6f4faf22/miesc/adapters/_fuzz_result.py) · [pyproject.toml](https://github.com/fboiero/MIESC/blob/faab4f0d73558492b4b2351010aa0c3f6f4faf22/pyproject.toml) · [LICENSE](https://github.com/fboiero/MIESC/blob/faab4f0d73558492b4b2351010aa0c3f6f4faf22/LICENSE)

Use the partial and no-exercise behaviors as acceptance criteria. Reject whole-suite adoption with shared analyzers and additional unrelated adapters. Do not import its normalizer or count MIESC Slither as independent.

## Recon-Fuzz/chimera

The inspected source files declare MIT. Root LICENSE was not retrieved. The Foundry path imports forge-std; Crytic and Foundry assertion semantics and cheatcodes differ. Shared harness activity is different from engine independence. Last observed default-branch commit 2026-04-01. [src/CryticAsserts.sol](https://github.com/Recon-Fuzz/chimera/blob/463c0d4134931de315234be94eb21f1f032ea138/src/CryticAsserts.sol) · [src/FoundryAsserts.sol](https://github.com/Recon-Fuzz/chimera/blob/463c0d4134931de315234be94eb21f1f032ea138/src/FoundryAsserts.sol) · [src/Hevm.sol](https://github.com/Recon-Fuzz/chimera/blob/463c0d4134931de315234be94eb21f1f032ea138/src/Hevm.sol) · [foundry.toml](https://github.com/Recon-Fuzz/chimera/blob/463c0d4134931de315234be94eb21f1f032ea138/foundry.toml)

First conditional component reuse. Select MIT-tagged code only after checking required dependencies. Compile a tiny shared invariant with two engines and require consistent assertion/revert classification before combining their outcomes.

## trailofbits/skills

CC BY-SA 4.0 root. Context workflow bounds per-function outputs and evaluates cross-call continuity. Runtime expects agent tooling and related plugin actions. Last observed default-branch commit 2026-11-12. [plugins/audit-context-building/skills/audit-context-building/SKILL.md](https://github.com/trailofbits/skills/blob/149d7b21f4067765b82e67029730b42d228ef4b4/plugins/audit-context-building/skills/audit-context-building/SKILL.md) · [plugins/audit-context-building/evals/continuity-across-calls/case.yaml](https://github.com/trailofbits/skills/blob/149d7b21f4067765b82e67029730b42d228ef4b4/plugins/audit-context-building/evals/continuity-across-calls/case.yaml) · [LICENSE](https://github.com/trailofbits/skills/blob/149d7b21f4067765b82e67029730b42d228ef4b4/LICENSE)

Reuse as method only. Our original evidence cards implement bounded outputs without importing prompts. Review attribution and share-alike terms before copying or adapting text.

## 0xsimao/0xsimao-ai

The actual skill requests accounting-first model construction and multiple agent passes, with a sequential fallback. No root license was verified at the inspected commit. Last observed default-branch commit 2026-08-07. [SKILL.md](https://github.com/0xsimao/0xsimao-ai/blob/3f81e5803174182a7db07eca87849d2b3d571113/SKILL.md)

Use accounting-first review as a methodology. Keep skill execution and prompt copying blocked until rights are clear and any pilot demonstrates incremental value.

## crytic/properties

Solidity ^0.8.0. Actual rounding tests depend on an ERC-4626 proxy, mock ERC-20 and property base. Source SPDX is AGPL-3.0-or-later even though npm metadata says MIT. The current integer ledger is not a complete ERC-4626 implementation. Last observed default-branch commit 2025-11-29. [contracts/ERC4626/properties/RoundingProps.sol](https://github.com/crytic/properties/blob/5ea14b813ff296e24b4257ab52a0402360f916f6/contracts/ERC4626/properties/RoundingProps.sol) · [contracts/ERC4626/util/ERC4626PropertyTestBase.sol](https://github.com/crytic/properties/blob/5ea14b813ff296e24b4257ab52a0402360f916f6/contracts/ERC4626/util/ERC4626PropertyTestBase.sol) · [package.json](https://github.com/crytic/properties/blob/5ea14b813ff296e24b4257ab52a0402360f916f6/package.json) · [LICENSE](https://github.com/crytic/properties/blob/5ea14b813ff296e24b4257ab52a0402360f916f6/LICENSE)

Use the categories as a specification reference. Plan a standalone, license-reviewed harness comparison after building a compliant mock. Do not copy or claim compliance now.

## a16z/erc4626-tests

AGPL-3.0 Dapptools-style fuzz/symbolic property harness with mock token setup. Last observed default-branch commit 2025-07-29. [README.md](https://github.com/a16z/erc4626-tests/blob/ac485460e014f22807c1ff687e0b4dc3af96ee40/README.md) · [LICENSE](https://github.com/a16z/erc4626-tests/blob/ac485460e014f22807c1ff687e0b4dc3af96ee40/LICENSE)

Compare as an alternative property suite once a compatible token and vault fixture exists. Do not assume it increases engine diversity.

## Reuse order

1. Compare a reviewed Chimera harness against the same handwritten invariant and keep the reusable assertions only if both engines interpret them consistently.
2. Compare a license-reviewed ERC-4626 property catalog after the fixture implements the standard. Reuse an existing library only if its preconditions match and it improves coverage per observed cost.
3. Pilot the Counterflow solver against manually reviewed bindings and an independent numerical oracle. Keep initiation, vacuity and code correspondence separate.
4. Adopt narrowly useful, cited methods from the agent projects. Keep the product controller as the only scheduling and credential authority.

## Adopted in Phase 5

The two Chimera MIT-tagged assertion files now run unchanged in the synthetic Foundry and Medusa harness. The rest of the framework, its dependencies, skill agents and external controls remain separate. See [source notices](THIRD_PARTY_NOTICES.md) and [runtime evidence](PHASE5_RESULTS.md). Counterflow, SmartBugs, MIESC and the other prior decisions are unchanged.

## Adopted in Phase 6

The ERC-4626 fixture executes stock OpenZeppelin Contracts 5.4.0 and adapts the caller-invariance checks from the a16z property suite under its AGPL-3.0 test-only license. Reusing the stock vault avoids rewriting ERC-4626 behavior. The localized test adapter removes forge-std's broad dependency while preserving caller comparison via Foundry's prank cheatcode. Hypothesis is a standalone solver-independent model test engine, not a bytecode analyzer. The prior methodology choices for OpenAudit, Pashov, Trail of Bits, 0xSimao, SmartBugs and Counterflow still apply. The expanded fixture creates a meaningful next comparison for crytic/properties once its preconditions and distribution terms are reviewed.

## Adopted in Phase 7

The licensed Pashov entry-point helper is now used from the lending jail on a single hash-pinned source. Its actual useful contribution is one state-changing declaration and source location suitable for report context. Compiler-assisted semantics remain the authority for deeper call and inheritance analysis. The Counterflow approach of separating proof initiation, preservation and vacuity is instantiated in the exact SymPy model. No Counterflow executable, agent prompt or solver implementation was bundled. SmartBugs, OpenAudit, Trail of Bits, 0xSimao and the alternative property libraries retain the prior selective adoption decisions. [Scope and provenance](PHASE7_RUNBOOK.md)

## Phase 8 adoption decisions

|Project|Reuse type|Measured contribution and limit|
|---|---|---|
|Echidna|Standalone software integration|One bounded campaign per AMM control in the existing WSL runner. Coverage-guided corpus generation is off for this calibration.|
|Crytic Compile|Reusable installed component|Reuse the pinned 0.3.11 compiler from Slither's package bundle through a deterministic launcher. Compile same source with the existing solc and verify independent Echidna outcomes. Count the compiler as a shared dependency.|
|Counterflow|Standalone upstream solver component|The pinned MIT solver and model files were run without its Node CLI. Corrected and incorrect abstract staking-credit bindings distinguish initiation and preservation under a fixed predicate. Halmos and Counterflow share Z3 ancestry and work at different semantic layers.|
|Halmos and Gambit|Standalone software integration|Qualified separately on one fixed arithmetic package. Halmos checks symbolic paths; Gambit provides test-strength measurements.|
|Pashov Skills and Chimera|Existing component reuse|Retain the lending entry-point helper and two shared sequence assertion files. Phase 8 does not add more files from these projects.|
|Trail of Bits Skills and crytic/properties|Reference material and methodology|Use property and harness conventions for engine selection. AMM specifications and harnesses are original. No additional skill or property package installed.|
|OpenAudit|Methodology|Keep evidence from distinct methods in one report and rank source inventory separately. Keep the metaskill runner unused.|
|SmartBugs, 0xSimao AI|Evaluated but unused|Keep runner comparison and human-review references. The existing runner supplies the necessary isolation, and the historical corpus and third-party agent prompts are outside this pilot.|

See [version pins and notices](PHASE8_RUNBOOK.md) and [fixture outcomes](PHASE8_RESULTS.md).

## Phase 9

The existing pinned Pashov MIT parser now inventories manifest-approved Solidity packages, including the rewards package. Solidity's own compiler output supplies contract and library declarations. The locally added lexical declaration pass supplies source anchors for internal arithmetic routines without claiming call-graph precision. The Counterflow solver's prior verified staking-credit binding is linked when reports compare observed aggregate principal.

OpenZeppelin's unchanged MIT Math library is the new independent package. The observation harness and expected-value calculations are separate project code. This supplies an independent Solidity source layout and real arithmetic paths, while the reference judge remains project-authored. [Pinned artifact and notice](THIRD_PARTY_NOTICES.md)

OpenAudit's consolidation pattern remains useful, as does SmartBugs' consistent result ordering. The existing runner and result model cover those needs. Chimera's selected assertion files stay in the sequence adapter. Trail of Bits Skills and crytic/properties remain references for reviewed harness scope and test preconditions. 0xSimao AI is an evaluated reference. No extra metaskill, corpus or agent installer was introduced.

## Phase 10 decisions

|Project|Disposition|Concrete use or adoption gate|
|---|---|---|
|Slither and Crytic Compile|Existing integration extended|Package-entry static checks and verified normalized source locations. Compiler lineage remains shared with the existing solc runtime.|
|OpenAudit|Methodology reference|Keep independent evidence and claim staging. The current review separation supplies that without loading the upstream metaskill.|
|Trail of Bits Skills|Reference material|Apply source-linked architecture and dependency-boundary checklists. Keep skills out of the trusted execution oracles.|
|0xSimao AI|Evaluated reference|The accounting-review organization informs property selection. Use of its corpus or executable requires separate license and evidence validation.|
|SmartBugs|Methodology reference and runtime deferred|Retain consistent detector output status and replay procedure. Running a wrapper over current engines adds no independent engine.|
|crytic/properties|Reference material and direct reuse deferred|Review rounding preconditions and source-level AGPL notices before importing a complete ERC-4626 property harness. Current independent vault checks cite ERC-4626.|
|Pashov, Chimera and Counterflow|Existing partial adoption|Keep entry-point inventory, shared sequence assertions and standalone abstract binding separate from fully qualified package proof.|

The newly vendored upstream components are benchmark inputs: Solidity by Example staking and AMM, Compound's fixed-point component, Solmate's vault closure and OpenZeppelin's ownership closure. [Retained notices](THIRD_PARTY_NOTICES.md)

## Phase 11 component decisions

|Source|Disposition|Evidence or qualification gate|
|---|---|---|
|OpenZeppelin SafeERC20|Pinned reusable component adopted|MIT closure now compiles and executes with empty-return and explicit-false local controls. Compiler metadata meanwhile provides an elementary storage comparison. The full Upgrades tooling remains a candidate for nested layouts, namespaces and migration.|
|cvc5 and SimPy|Standalone solver and library adopted|Verified distributions are loaded only for selected compatible model modules. Both produced independent observations under described assumptions.|
|Pashov, Chimera and a16z|Previously adopted components retained|Source parser, sequence assertion helpers and vault properties continue through their existing routes. No second engine is counted for the same parser or harness.|
|Counterflow|Previously adopted solver component retained|Keep the bounded model-to-code suitability distinction. Z3 lineage remains shared with its local solver.|
|OpenAudit, Trail of Bits Skills, and 0xSimao AI|Reviewed methods and references|Reuse evidence classification and accounting review structure. Executable imports or corpus use require component-level provenance and a demonstrated local benefit.|
|SmartBugs and MIESC|Wrapper reuse deferred|Legacy dependencies, licensing and overlapping analyzers require a distinct controlled comparison before adding runtime stacks.|
|PropertyGPT, GPTScan, Krait, AuditWizard and BotSec|Candidate AI or research frameworks|Current offline schemas already support scoped inputs and evidence validation. Evaluate individual specifications or readers with pinned source and valid authorization. Live reasoning remains unverified during the outages.|
|crytic/properties, Weird ERC20 and ERCx|Specification and reference-test candidates|The new OpenZeppelin compatibility fixture exercises selected return conventions. Before bundling wider suites, validate source-level licenses and matching preconditions per test.|

See the [measured implementation](PHASE11_RESULTS.md) and [property-specific next checks](PHASE11_BACKLOG.md).

## Phase 12 component decisions

|Source|Disposition and qualified use|
|---|---|
|OpenZeppelin Contracts|Added a pinned 19-file MIT dependency closure for Initializable, UUPS, ERC-1967, ECDSA, typed hash helpers and IERC1271. It compiles and executes in the isolated authorization package with 13 observed controls. OpenZeppelin Upgrades tooling remains a candidate for storage layout coverage. [Pinned revision](https://github.com/OpenZeppelin/openzeppelin-contracts/tree/c64a1edb67b6e3f4a15cca8909c9482ad33a02b0)|
|iden3 Circom|Adopted the official 2.2.3 Linux compiler and independently evaluated the resulting R1CS with three project-owned controls. Circomspect remains an optional static-analysis candidate. [Pinned release](https://github.com/iden3/circom/releases/tag/v2.2.3)|
|Pashov Skills, Counterflow, Chimera and a16z|Retained the source parser, reviewed solver component and property helpers qualified in earlier phases. Counterflow shares the existing Z3 solver.|
|OpenAudit, Trail of Bits Skills and 0xSimao AI|Methodology/reference only. Retained the scoped evidence interfaces and citation review with offline fixtures.|
|SmartBugs and MIESC|Deferred wrapper adoption because the local engines already cover their qualified tasks and no complementary capability was shown.|
|PropertyGPT and GPTScan|Deferred executable adoption. A future candidate must submit narrowly scoped structured properties that can be validated independently offline.|
|crytic/properties and ERCx|Reviewed property pools. Whole-suite adoption deferred until per-test preconditions and project runner fit are validated.|

See the [new dependency notices](THIRD_PARTY_NOTICES.md) and [Phase 12 qualification gates](PHASE12_BACKLOG.md).

## Phase 13 decisions

|Framework|Decision and actual contribution|
|---|---|
|TLA+ / TLC|Adopted TLC v1.8.0's official JAR for a distinction from plain enumeration: conditional liveness under explicit weak fairness. The local specification and two controls reside in `fixtures/settlement/`. The `tools/tlc_worker.py` adapter uses a separately pinned JRE and existing jail. [Pinned release](https://github.com/tlaplus/tlaplus/releases/tag/v1.8.0)|
|gnark|Adopted v0.16.5 and its checksum-verified dependency closure. The project-owned eight-bit sum and test setup live in `fixtures/proofs`. `tools/proof_worker.py` parses the pinned runner's verification evidence. [Pinned release](https://github.com/Consensys-Incorporated/gnark/releases/tag/v0.16.5)|
|OpenZeppelin|Reused v5.4.0 Ownable2Step and added v5.4.0 ReentrancyGuard in `assessments/p13-recovery/contracts`. Phase 13 exercised authority, lock state and receiver failure. Kept OpenZeppelin Upgrades core separate because namespace and layout evolution still need their own audited assertions and Node closure. [Pinned contract revision](https://github.com/OpenZeppelin/openzeppelin-contracts/tree/c64a1edb67b6e3f4a15cca8909c9482ad33a02b0)|
|CurveSim, SALib and numerical simulation stacks|The six StableSwap measurements independently compare EVM integer iteration against exact cubic bracketing. CurveSim's broader fee and liquidity behavior is an integration question. Separate SALib, SciPy, Mesa, cadCAD and CVXPY qualification requires a controlled economic question and specified inputs. [Curve mathematical specification](https://docs.curve.finance/developer/amm/stableswap-ng/utility-contracts/math/) · [CurveSim API](https://curvesim.readthedocs.io/en/stable/api.html)|
|Wake and Scribble|No runtime adopted. Wake needs a pinned Python and Solidity tool closure and a bounded detector question. Scribble transforms source before tests and needs its Node/compiler closure and an approved transformation path. WSL had no Node runtime. [Wake](https://github.com/Ackee-Blockchain/wake) · [Scribble](https://docs.scribble.codes/)|
|Circomspect|No runtime adopted. It provides static circuit observations and complements the new proof controls. The checked v0.9.0 release metadata listed no assets, so a separate pinned Rust dependency build needs review. [Circomspect release](https://github.com/trailofbits/circomspect/releases/tag/v0.9.0)|
|hevm, Kontrol and local Certora|No execution. Each needs an independent compatibility and runtime qualification question. The existing pinned SMTChecker/Halmos and Phase 13 TLC cover the bounded properties used in these replays.|
|SmartBugs, OpenAudit, Trail of Bits Skills, 0xSimao AI and PropertyGPT|Retained the Phase 12 decisions. No additional analyzer wrapper or live model orchestration was merged. The requirement library gives future proposals named local review targets.|
|crytic/properties and ERCx|Maintained as property pools. Add individual licensed tests when the intended token behavior matches their preconditions.|

[Third-party notices and dependency pins](THIRD_PARTY_NOTICES.md) · [Phase 13 measured results](PHASE13_RESULTS.md)

## Phase 14 adoption and decisions

|Candidate|Technical and adoption decision|
|---|---|
|OpenZeppelin Upgrades Core|Adopted MIT v1.48.0 storage comparison at upstream commit `54bb8bb913c2d52f417d3bcf1ef94e9061b89da8`. `tools/upgrades_core.cjs` calls the upstream comparator over the exact ordinary Solc layouts used by the local checker. Verified two controls; shared compiler source is explicit. Integrating full namespaced layout extraction requires additional compiler metadata and qualification. [Upstream](https://github.com/OpenZeppelin/openzeppelin-upgrades/tree/54bb8bb913c2d52f417d3bcf1ef94e9061b89da8)|
|OpenZeppelin Contracts|Reused pinned MIT v5.4.0 SafeERC20, ReentrancyGuard, Initializable, ERC1967Proxy and UUPS. The new token and proxy manifests hash all imported sources. Approved local tests measured behavior through the actual component calls. [Pinned source](https://github.com/OpenZeppelin/openzeppelin-contracts/tree/c64a1edb67b6e3f4a15cca8909c9482ad33a02b0)|
|Wake and Semgrep CE|Public upstream metadata lists active repositories and ISC and LGPL-2.1 respectively. Wake could add a compiler-informed check; its Python and Solidity closure needs a targeted qualification. Semgrep can enforce a distinct policy rule if a pinned CLI and separate rule pack can execute within the jail. No additional analyzer was installed or run. [Wake](https://github.com/Ackee-Blockchain/wake) · [Semgrep](https://github.com/semgrep/semgrep)|
|SmartBugs and MIESC|SmartBugs publishes Apache-2.0 metadata and maintains a wrapper. Both are deferred because the selected analyzers already execute directly, while wrapper/container orchestration adds a larger dependency and overlaps existing evidence. [SmartBugs](https://github.com/smartbugs/smartbugs) · [MIESC](https://github.com/fboiero/MIESC)|
|Scribble, Bulloak, crytic/properties and ERCx|Scribble's source transformation requires a separately approved instrumented-source path, even though a pinned Node binary now exists. Bulloak 0.9.2 provides tree scaffolding and structural test coverage, with additional Rust/Cargo dependencies. crytic/properties is AGPL-3.0 and needs component-level license and token precondition review. ERCx needs the same property-by-property suitability check. This phase reused SafeERC20 and measured actual custom token behavior. [Scribble](https://github.com/ConsenSysDiligence/scribble) · [Bulloak crate](https://docs.rs/crate/bulloak/0.9.2) · [crytic properties](https://github.com/crytic/properties) · [ERCx](https://github.com/runtimeverification/ercx-tests)|
|hevm, Kontrol, local Certora and Act|The public repositories list AGPL-3.0, BSD-3-Clause, GPL-3.0 and AGPL-3.0 respectively. A bounded source-level or EVM equivalence question is needed for hevm or Act. Kontrol's KEVM runtime and the JVM dependencies of Certora need separate compatibility and resource evaluation. The existing scoped SMT and TLC methods cover the fixed obligations in this phase. [hevm](https://github.com/argotorg/hevm) · [Kontrol](https://github.com/runtimeverification/kontrol) · [Certora Prover](https://github.com/Certora/CertoraProver) · [Act](https://github.com/argotorg/act)|
|CurveSim, mpmath, SciPy and SALib|Keep the already operational BSD-licensed mpmath comparison and separately specified exact relations. CurveSim's MIT implementation is a candidate for fee and LP dynamics. SciPy's BSD numerical backend and SALib's MIT sensitivity methods add dependencies that need a reviewed continuous or probabilistic experiment. [CurveSim](https://github.com/curveresearch/curvesim) · [mpmath](https://github.com/mpmath/mpmath) · [SciPy](https://github.com/scipy/scipy) · [SALib](https://github.com/SALib/SALib)|
|cadCAD and Mesa|Their MIT and Apache-2.0 public metadata and simulation models were reviewed. CadCAD's public activity was older than Mesa's. The new episodes use fixed accounting and local process transitions; an agent-based model needs calibration data and a distinct criterion before adoption. [cadCAD](https://github.com/cadCAD-org/cadCAD) · [Mesa](https://github.com/mesa/mesa)|
|Staticcheck, Clippy, proptest and Kani|Staticcheck's MIT analyzer extends Go vet, which passed for the new native fixture. Clippy can identify Rust implementation patterns, proptest adds generated cross-language data, and Kani supplies bounded Rust checks. The qualified Rust build used a compiler and musl target rather than a full Cargo toolchain, so additional packages remain unqualified. [Staticcheck](https://github.com/dominikh/go-tools) · [Clippy](https://github.com/rust-lang/rust-clippy) · [proptest](https://github.com/proptest-rs/proptest) · [Kani](https://github.com/model-checking/kani)|
|Circomspect|GPL-3.0 static circuit analyzer. The earlier checked release had no matching prebuilt asset in metadata. A pinned Cargo build and meaningful local warning controls remain pending. The existing Circom and gnark paths replayed. [Circomspect](https://github.com/trailofbits/circomspect)|
|OpenAudit, Trail of Bits Skills, Pashov Skills, 0xSimao AI, PropertyGPT, GPTScan, Counterflow and Chimera|Existing approved parser, bounded Counterflow component and harness reuse remain operational. Phase 14 adopted no additional agent framework code. Review and citation structure remain reusable. The enlarged catalog provides stable requirement IDs for a future offline proposal format.|

[Third-party notices](THIRD_PARTY_NOTICES.md) · [Phase 14 results](PHASE14_RESULTS.md)

## Phase 15 adoption and qualification

|Framework or tool|Decision and actual contribution|
|---|---|
|Scribble|Adopted Apache-2.0 version 0.7.10 at upstream commit `8fef54864fa77527825714eab26d50b7823be4fa`. `tools/scribble_worker.py` instruments the two pinned annotation controls and runs them in the existing offline Forge path. It records source and instrumentation metadata digests. The Node closure, pinned Solc and scratch restriction are documented in the runbook. [Pinned source](https://github.com/ConsenSysDiligence/scribble/tree/8fef54864fa77527825714eab26d50b7823be4fa) · [Verified run](../runs/exports/8f85b73ecdea4d82904b47a005c5a569.json)|
|gnark, TLC and the local receipt lab|Reused the pinned Apache-2.0 gnark v0.16.5 runtime inputs, project-owned proof/receipt code and existing TLC model. The six framing/verifier checks and four restart controls contribute new evidence. They use the same gnark implementation and ideal finality assumptions as documented. [gnark release](https://github.com/Consensys-Incorporated/gnark/releases/tag/v0.16.5) · [TLC release](https://github.com/tlaplus/tlaplus/releases/tag/v1.8.0)|
|Z3, cvc5, SymPy, Hypothesis, Counterflow and mpmath|Reused the existing Z3 and cvc5 installations for typed linear integer proof obligations. The approved Counterflow arithmetic component shares Z3. Exact Fraction evaluates concrete samples. SymPy can supply separately written symbolic forms, Hypothesis can extend boundary sampling and mpmath can check numerical error when future scopes require those methods. Their earlier reviewed paths remain available. No additional method was counted for the common SMT translation.|
|Wake and Semgrep CE|Keep both as qualified investigation targets. Wake's ISC source and compiler-aware Python dependency closure need hashing and an isolated detector comparison. Semgrep's LGPL-2.1 CE engine needs a verified Linux runtime plus a locally pinned Solidity policy ruleset with correct and rejected examples and a measured sandbox budget. Start with one such rule before widening either installation. [Wake](https://github.com/Ackee-Blockchain/wake) · [Semgrep](https://github.com/semgrep/semgrep)|
|hevm, Kontrol, local Certora Prover and Act|Defer pending one relevant EVM equivalence question with compatible Solidity bytecode. Qualify hevm's pinned runtime and solver first. Kontrol needs KEVM distribution and memory measurements. Local Certora needs a verified Java/toolchain closure and a CVL specification. Act needs an approved equivalence target and independent acceptance evidence. The Phase 14 license decisions remain in force. [hevm](https://github.com/argotorg/hevm) · [Kontrol](https://github.com/runtimeverification/kontrol) · [Certora Prover](https://github.com/Certora/CertoraProver) · [Act](https://github.com/argotorg/act)|
|SmartBugs and MIESC|Retain registry and normalization references. Direct adapters already cover the verified common analyzer roles. No container wrapper was adopted. [SmartBugs](https://github.com/smartbugs/smartbugs) · [MIESC](https://github.com/fboiero/MIESC)|
|crytic/properties, ERCx and Chimera|Retain the existing pinned Chimera harness. Review crytic's AGPL-3.0 source and the actual token preconditions and licenses per ERCx property before any component reuse. The Phase 15 funding and redemption properties live in project-owned fixtures. [crytic properties](https://github.com/crytic/properties) · [ERCx](https://github.com/runtimeverification/ercx-tests) · [Chimera](https://github.com/Recon-Fuzz/chimera)|
|OpenAudit, Trail of Bits Skills, Pashov Skills, 0xSimao AI, PropertyGPT and GPTScan|The existing scoped evidence interface, citation validator and Pashov parser remain in use. OpenAudit, Trail of Bits Skills and 0xSimao AI remain methodology references. PropertyGPT and GPTScan need a candidate with a reviewed offline output schema before runtime adoption. No live agent framework was integrated.|
|Circomspect|Defer offline build. The checked v0.9.0 release has no assets. Static constraint analysis would be distinct from proof framing once a pinned Cargo closure and a separately labeled circuit corpus are available. [Release](https://github.com/trailofbits/circomspect/releases/tag/v0.9.0)|
|CurveSim, SciPy, SALib, cadCAD and Mesa|Prioritize CurveSim for an independently checkable StableSwap fee or LP claim. SciPy and SALib require a stated continuous model and reviewed parameter ranges or distributions. cadCAD and Mesa need a synthetic population/behavior model with a separate acceptance criterion. Keep the existing mpmath and SimPy paths for numerical and discrete-event questions respectively. [CurveSim](https://github.com/curveresearch/curvesim) · [SciPy](https://github.com/scipy/scipy) · [SALib](https://github.com/SALib/SALib)|
|CVXPY and OR-Tools|Defer numerical optimization dependencies until the project defines a defensive feasibility problem with an exact oracle and requires a distinct solver. Reuse typed SMT identity checks for the fixed financial relations in this phase.|
|Staticcheck, Clippy, proptest, cargo-fuzz and Kani|Qualify Staticcheck first against fixed Go source and verdicts. Clippy and proptest require a pinned Cargo/rustup closure, cargo-fuzz needs a separate reviewed LLVM/nightly toolchain, and Kani needs a bounded proof-specific Rust toolchain. The existing Go vet and parity coverage replayed.|
|Additional state-machine methods|Retain finite-state exploration for the existing explicit safety cases and TLC for conditional liveness. A second temporal tool needs a different semantics or state-space bottleneck to justify qualification.|

[Measured participation and resources](PHASE15_RESULTS.md) · [Qualification backlog](PHASE15_BACKLOG.md)

## Phase 16 adoption and reuse

Vyper 0.4.3 upstream release commit prefix `bff19ea2` and the official Alloy 6.2.0 Maven distribution were adopted. `tools/vyper_worker.py` compiles the approved pure preview and runs a separate local Forge recorder against the emitted bytecode. `tools/alloy_worker.py` runs the pinned solver profile and parses the Alloy receipt. Both use project-owned control inputs and the preexisting normalized engine envelope. [Measured outputs and workspace locations](PHASE16_RESULTS.md) · [Versions, restoration and limits](PHASE16_RUNBOOK.md)

The project reused the exact Phase 15 Council on the expanded expiry recorder. Existing Pashov, Counterflow, Chimera, a16z and OpenZeppelin components retain their prior scope and licensing. See the [Phase 16 adoption decisions](PHASE16_TOOL_DECISIONS.md#github-framework-adoption) for the other candidate frameworks.

## Phase 17 adoption and reuse

The project incorporated six unchanged Nethereum Groth16 test data files at MIT-licensed commit `cde9ee8d69a08f700398abfd5a8c5d1a7bbdfd3f`. It qualifies two external setups through locally verified key fingerprints and the existing gnark-crypto dependency. The new `fixtures/reference-proof/main.go` verifier consumes test data and does not import the .NET runtime. [Source provenance](../fixtures/reference-proof/README.md)

SciPy 1.16.3 and NumPy 2.2.6 are separate pinned official wheel dependencies. `tools/scipy_reserve.py` invokes HiGHS for a bounded feasibility problem. `tools/reserve_worker.py` independently checks allocation and feasibility using exact quantities. hevm 0.58.0 executes the fixed pure EVM comparison with the existing Z3 runtime. `tools/hevm_launch.py` adapts its one permitted solver command while preserving the jail limits.

The new lending composition reuses the unchanged Phase 16 quote policy. The two Vyper source programs are project-owned. Existing Pashov, Chimera, Counterflow, OpenZeppelin and a16z component ledgers remain valid. [Tested contributions and candidate dispositions](PHASE17_RESULTS.md)

## Phase 18 adoption and reuse

|Upstream|Pinned artifact and license|Local role and evidence|
|---|---|---|
|[curveresearch/curvesim](https://github.com/curveresearch/curvesim)|MIT, official 0.5.0 wheel locked by SHA-256. Its four unchanged modules carry original notices.|`tools/stage_curvesim.py` stages the four library files and gmpy2. `tools/curve_fee_entry.py` applies the upstream pool code. `tools/curve_fee_worker.py` checks the observations using an independent polynomial bracket. [Tested profile](../runs/exports/34e1a28e875c49f8bea0191287a6f5eb.json)|
|[semgrep/semgrep](https://github.com/semgrep/semgrep)|LGPL-2.1-or-later core, official 1.189.0 pin and bounded native closure.|`tools/semgrep_worker.py` invokes the unchanged core against one manifest-selected rule. [Separate labels](../tests/labels/p18-clock-controls.json)|
|[ipsilon/evmone](https://github.com/ipsilon/evmone)|Apache-2.0, tag `v0.26.0`, signed release commit prefix `ec94617` and digest-verified upstream Linux artifacts.|`tools/evmone_worker.py` verifies concrete output against Forge and exact Python for the four local bytecode cases. [Tested profile](../runs/exports/219b8a1a5236451c8756cdbb594a22c5.json)|

All 52 original repository entries remain represented in the inventory. Existing executable or test component use includes Pashov source inventory, the Counterflow solver component, Chimera helpers and the a16z vault property. crytic/properties and ERCx remain candidates for independently pinned token-behavior checks, with overlap to be measured against the current fixtures. OpenAudit, Trail of Bits Skills, and 0xSimao supply methodology references. PropertyGPT, GPTScan and Krait remain offline research candidates. SmartBugs and MIESC remain wrapper/methodology references without additional independent verification credit. No external framework gained live provider access. [Full dispositions](INTEGRATION_STATUS.md) · [Artifact pins and limits](PHASE18_RUNBOOK.md)


## Phase 19 adoption and reuse

|Upstream|Pinned artifact and license|Demonstrated contribution|
|---|---|---|
|[dominikh/go-tools](https://github.com/dominikh/go-tools/releases/tag/2026.2.2)|MIT, Staticcheck 2026.2.2, signed tag with commit prefix `5445559`.|Unmodified official executable. `tools/go_static_worker.py` normalizes SA4006, while `src/go_source.py` admits the scoped module. [Measured controls](../runs/exports/0563d899ca4a4fab9fd7af205e904b16.json)|
|[Go releases](https://go.dev/dl/)|Go 1.27.5, BSD-3-Clause, official release SHA-256 and separate deterministic subset SHA-256.|Local compiler and standard library inputs for one source-only analyzer. The toolchain is a dependency of Staticcheck.|
|[Balancer weighted math](https://github.com/balancer/docs-developers/blob/main/resources/pool-math/weighted-math.md)|Published mathematical provenance. No upstream source files were imported.|Independent exact integer and Fraction references for the project-owned weighted fixture and local LP fee rule. [Fixture evidence](../runs/exports/4ee36d67f9044acaa139de384596858a.json)|

The 52 original repository entries retain the statuses recorded in the inventory. No new AI audit framework was imported. Evidence calibration reuses the app's existing typed worker transport and spend ledger and adds an independently labeled local rubric. [Receipts and limits](PHASE19_RESULTS.md)

## Phase 24 implementation comparison

|Upstream|Pinned files and license|Demonstrated contribution|
|---|---|---|
|OpenZeppelin Contracts|5.4.0 at `c64a1edb67b6e3f4a15cca8909c9482ad33a02b0`. Fifteen byte-preserved files under `contracts/oz`, with the MIT notice.|The independently developed vault supplied actual preview and settlement measurements with a one-decimal share offset. The admitted manifest pins each imported file. [Upstream](https://github.com/OpenZeppelin/openzeppelin-contracts/tree/c64a1edb67b6e3f4a15cca8909c9482ad33a02b0)|
|Solmate| `89365b880c4f3c786bdd453d4b8e8fe410344a69`. `ERC4626.sol`, `ERC20.sol`, `FixedPointMathLib.sol` and `SafeTransferLib.sol` under `contracts/solmate`, with upstream license and AGPL-3.0 text.|The same recorder workflow exercised the Solmate vault at its own share scale and verified the same standard-level directions and accounting deltas. [Upstream](https://github.com/transmissions11/solmate/tree/89365b880c4f3c786bdd453d4b8e8fe410344a69)|

These actual components reuse the existing pinned imports in a new comparison. The new assessment provides independent implementations and a shared evidence interface. It runs both in one Forge EVM. The original framework decisions remain recorded. crytic/properties still needs a nonoverlapping control and license review. [Package manifest](../assessments/p24-vault-comparison/assessment.json) · [Licensed notices](THIRD_PARTY_NOTICES.md) · [Measured results](PHASE24_RESULTS.md)

## Phase 25 component adoption

|Component|Upstream revision and local path|Demonstrated contribution|
|---|---|---|
|OpenZeppelin AccessControl, MIT|`5.4.0` at `c64a1edb67b6e3f4a15cca8909c9482ad33a02b0`. The admitted role package stores the exact upstream `AccessControl.sol`, `IAccessControl.sol`, `Context.sol`, `ERC165.sol` and `IERC165.sol` under `contracts/oz`. The source tarball SHA-256 is `4e4d51f18935b32f0c877bf666ac37f5e5a98e75f03e7a77eb7569f84701f680`. [Upstream](https://github.com/OpenZeppelin/openzeppelin-contracts/tree/c64a1edb67b6e3f4a15cca8909c9482ad33a02b0/contracts/access) · [Manifest](../assessments/p25-role-lifecycle/assessment.json)|Two independently pinned local components exercised the upstream registry for grant and revocation. Local epoch fencing, the timing policy and the acceptance rules are project-owned.|
|SALib 1.5.2, MIT|`55e7079a93c05b216e3b4dac99977be788a08cb2`. Two functions and their constant are preserved in [sobol_estimators.py](../tools/vendor/salib-1.5.2/sobol_estimators.py) with minimal imports. [Upstream Sobol source](https://github.com/SALib/SALib/blob/55e7079a93c05b216e3b4dac99977be788a08cb2/src/SALib/analyze/sobol.py) · [Release](https://pypi.org/project/SALib/1.5.2/)|Variance attribution for the three-factor liquidity model, checked against exact conditional variance and separate binary-contrast labels. The isolated route uses NumPy from the already pinned SciPy bundle.|

The SALib wheel SHA-256 is `6f4b6bebc1eeed1d081c8f951fa8c2ad7b0cd8a7159d206af48ef137cc806c43`. Its `SALib/analyze/sobol.py` matches the reviewed GitHub source with SHA-256 `32b5c6b0ce24a887bb1a252e50297bdbc71b3328ca9e3e5a4640320a3d1cf97e`. The local subset SHA-256 is `69acf58b206320d27cfac7a410a3656e975e023791a4dba165ee75e2351d7db6`. The retained MIT notice SHA-256 is `954fea77d90439a34c285a0989b31350c6f9c3e32bd44ad373fbe235995e56d1`. Reuse consists of the exact estimator definitions, the constant warning text and a small set of imports. [Source decision and candidates](PHASE25_TOOL_DECISIONS.md) · [Results and bounds](PHASE25_RESULTS.md)

## Phase 26 runtime and source adoption

|Component|Upstream pin, local path and notes|Observed use|
|---|---|---|
|Why3 CLI, proof command and standard theories|Why3 1.6.0 via Ubuntu build `1.6.0-1build7`. The pinned `tools/vault-runtime/why3-1.6.0.tar.gz` retains `usr/bin/why3`, `why3prove.cmxs`, the Why3 data tree and Ubuntu copyright notice. Core terms are LGPL-2.1, with component exceptions listed in the notice. [Official package](https://packages.ubuntu.com/noble/why3)|WhyML's integer and reference theories and stock Z3 driver produce the reviewed loop's decomposition. The existing pinned Z3 processes the generated queries.|
|OR-Tools graph component|Google OR-Tools 9.15.6755 official manylinux CPython 3.12 wheel. The graph module `ortools/graph/python/min_cost_flow.cpython-312-x86_64-linux-gnu.so`, minimal package entry points, `ortools/.libs`, `ortools.libs` and the wheel's license are retained in `tools/vault-runtime/ortools-flow-9.15.6755.tar.gz`. OR-Tools is Apache-2.0. [Upstream](https://github.com/google/or-tools/tree/v9.15) · [PyPI release](https://pypi.org/project/ortools/9.15.6755/)|`SimpleMinCostFlow` returns the exact optima and infeasible status for the three reviewed allocations. The graph import runs with the selected native wheel closure.|
|Go Ethereum EVM|Signed Linux all-tools release 1.17.11, commit `8f1cb1550562e2066276b9b815af025758e03926`. Only the `evm` executable is installed as `tools/vault-runtime/geth-evm-1.17.11`. Its binary distribution's GPL notice is retained. [Source revision](https://github.com/ethereum/go-ethereum/tree/8f1cb1550562e2066276b9b815af025758e03926/cmd/evm) · [Published fingerprint](https://geth.ethereum.org/downloads)|The app uses the stock local execution and state dump implementation. It measures two pinned London cases and compares directly observed storage and call status with Forge.|
|Quint language and evaluator|Apache-2.0 Quint 0.35.0 npm release with 79 packages locked by integrity in `tools/locks/quint-node-0.35.0.json`. The bundle retains upstream `dist/src/cli.js`, parser and evaluator with scoped Node.js execution. npm lifecycle scripts remained disabled. [Release](https://github.com/quint-co/quint/releases/tag/v0.35.0)|The upstream parser and TypeScript evaluator run the approved sampled settlement cases and report a trace for the rejected invariant.|
|Clippy and locked toolchain|Clippy 0.1.92 under official Rust/Cargo 1.92.0 components, with MIT and Apache-2.0 terms and original notices. The app reuses the Phase 23 source-closure reviewer and the verified Rust component archives. [Rust release lock](../tools/locks/rust-1.92.0-native-tools.json) · [Clippy source](https://github.com/rust-lang/rust-clippy)|The reviewed lint finds an exact unchecked-arithmetic source location in a locked, no-script two-crate workspace. The queue retains its diagnostics separately from the grade key.|

The runtime lock identifies exact archive and installed file digests. The original catalogs still show the narrower component adoption for selected Chimera, a16z, Pashov and Counterflow files. The new tools contribute actual engine code within the recorded scope. [Runtime lock](../tools/locks/phase26-engines.json) · [Reconciliation](PHASE26_INVENTORY.md)

## Astra handover adoption

The bounded strategy-unwind benchmark reuses the actual OpenZeppelin Contracts 5.4.0 ERC20 implementation at `c64a1edb67b6e3f4a15cca8909c9482ad33a02b0`. Five source files are preserved under the admitted package with their hashes and MIT notice. `ERC20.sol`, `IERC20.sol`, `IERC20Metadata.sol`, `Context.sol` and `draft-IERC6093.sol` supply ordinary transfers, allowances and custody balances. The vault, strategy timing and independent withdrawal-priority rubric are project-owned. The payout test-assurance profile uses only the existing Python runtime and its pinned project-owned fixture. [OpenZeppelin source revision](https://github.com/OpenZeppelin/openzeppelin-contracts/tree/c64a1edb67b6e3f4a15cca8909c9482ad33a02b0/contracts) · [Package manifest](../assessments/astra-vault-unwind/assessment.json) · [Retained license](../assessments/astra-vault-unwind/OZ-LICENSE) · [Measured results](ASTRA_HANDOVER_RESULTS.md)

## Mutation, Solana and circuit qualification

|Component|Pinned contribution|Observed use|
|---|---|---|
|Mutmut 3.10.0|Actual upstream Python mutation API, with 19 pinned wheels and retained notices in the offline runtime. The runner selects two exact, non-equivalent arithmetic substitutions.|Three isolated runs record original and mutant pytest calls under two suites. The external grader binds assertions, executed source identity and outcome totals. [Measured scope](ASTRA_MUTMUT_CIRCUIT_RESULTS.md)|
|LiteSVM 0.15.2 and Solana System Program 4.1.2|Upstream Apache-2.0 runtime and native System Program, linked from a hash-pinned Linux graph of 314 selected crates. The default bundled SBF loader is omitted. The remaining notice reconciliation gap is explicit.|Actual signed local transactions and simulations produce account snapshots, fees and a two-instruction rollback. Two runs match the independent ledger. [Dependency and execution records](LITESVM_DEPENDENCY_QUALIFICATION.md)|
|Circom 2.2.3, gnark 0.16.5 and gnark-crypto|The existing compiler and 14-module Go closure are reused. A project-owned importer preserves the exact compiler matrices and round-trips gnark's coefficient representation. A separate pairing executable links only gnark-crypto and bitset.|Two isolated experiments use distinct ephemeral setups for the same artifact. Seven controls cover public binding, proof alteration, invalid equation, zero, modular wrap and 256. Replay is a separate process sharing cryptographic code, counted as a shared verifier. [Exact artifacts and limitations](CIRCOM_PROOF_RESULTS.md)|
