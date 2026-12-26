# Five-project pilot
Use five project-owned synthetic repositories, each frozen into two matched snapshots by an evaluator. The current diagnostic JSON is only a smoke input. No benchmark implementation or labels exist yet. Before running any arm, the owner approves manifest, compiler and intended behavior; evaluator records immutable source hashes and a separate private label-manifest digest. An unfrozen case cannot enter the pilot.

|Fixture|Split|Observable property and control|
|---|---|---|
|Share vault|Calibration|Check the direction and bound of integer rounding on conversions against exact rational values. Match decimals and fee policy across variants.|
|Lending ledger|Calibration|Reconcile debt, interest and reserves after each allowed transition. Include a zero-accrual control.|
|Two-asset AMM|Held out|Compare reserve transitions against a specified curve and fee rule. Fix initial balances and input sequence.|
|Epoch rewards and governance|Held out|Match funded emissions to accrued, paid and unallocated balances. Include transitions exactly on epoch boundaries.|
|Two-ledger settlement model|Held out|Check conservation and exactly-once bookkeeping under a documented finality assumption. Use synthetic messages only.|

An independent evaluator builds corrected controls and one or more labeled deviations. Randomize opaque case IDs; exclude labels, solutions, filenames that reveal variants, git history and this evaluator's private notes from worker snapshots. A separate OS identity or machine should own held-out material. The developer can know the tested property family; record whether any code/labels or public training analogues were seen. Freeze thresholds on calibration before opening held-out results.

Record compiler/engine hashes, config, seed, resource limits and model version for each arm. Compare deterministic baseline against baseline plus one engine or reviewed skill at the same per-case time, token and hardware budget. Repeat identical seeds to measure replay; measure variability across a prespecified set of distinct seeds. Report each case and paired delta. Include a malformed specification, a valid but inapplicable spec, a failing adapter and a corrected control. Expected outcomes are explicit rejection, skipped/inapplicable, tool error and no labeled defect respectively.

Match findings to a labeled root cause and violated property after review. Precision = confirmed true positives / adjudicated positive findings. Recall = detected labeled causes / in-scope labeled causes. Report undecided findings, unassessed cases, FP counts, missing labels and zero denominators separately. Show both full planned denominator and completed-case denominator. Count independent marginal findings by engine lineage. Property coverage = checked applicable approved properties / applicable approved properties; also list unknown applicability. Report repeated outcomes, timeouts, errors, wall time, peak memory, tokens and actual cost. For mutation, report killed, survived, invalid, equivalent and unresolved separately. Never silently remove failed runs. Compare model arms only with identical evidence and adapter versions. Five cases support a pilot decision, not a population-wide ranking.

## Phase 6 calibration update

The no-fee ERC-4626 lifecycle, caller-invariance, advertised limits and allowance tests provide additional calibration controls for the vault project. The blind worker receives numeric observations and specification rules with expected verdicts held locally. This is a fixed small control experiment, not held-out validation. Preserve the lending and AMM cases, rewards/governance and settlement controls for the full program; any initially visible calibration cases cannot count toward held-out metrics.

## Phase 7 calibration update

The lending member now exercises paired debt-accrual and reserve faults on an isolated model. Its exact assumptions and labels are known calibration material. AMM, rewards/governance and settlement remain separate benchmark cases. No aggregate detection rate should be inferred from these matched controls. The metadata-only knowledge retrieval pilot uses separate fixed questions and abstention controls.

## Phase 8 five-project roster

The now-visible AMM control moves from held-out to calibration. Four roles are kept separate for later blind evaluation. The fixture custodian keeps reference answers, the runner collects evidence, the reviewers receive only an allowlisted snapshot, and the evaluator compares adjudicated evidence to the sealed answers.

|Project package|Status and ownership|Primary checks|Comparison plan|
|---|---|---|---|
|Tokenized vault|Project-owned calibration in `fixtures/erc4626`|Directional rounding, limits and share reconciliation|Foundry plus Hypothesis, then one symbolic property under disclosed domain limits|
|Lending accrual|Project-owned calibration in `fixtures/lending`|Debt-interest recognition, reserve allocation and zero rates|Foundry versus exact and abstract SymPy accounting|
|Two-asset AMM|Project-owned calibration in `fixtures/amm`|Fee-bucket conservation, post-transition reserve and quote reconciliation|Foundry versus exact Fraction and an independent Echidna campaign|
|Funded epoch rewards and roles|Planned independently authored synthetic held-out package|Reward conservation, authorization and exact epoch boundaries|Compare the declared accounting spec, EVM results and standalone model where mappings are justified|
|Two-ledger settlement|Planned independently authored synthetic held-out package|Conservation, duplicate-handling and documented finality assumptions|Two local state-machine implementations and replay under controlled message order|

The held-out packages get opaque names and locally curated, independently authored corrected and defective cases. Attach label commitments to the evaluation record before issuing review assignments. Share evidence rows and public property statements with reviewers, and keep answer keys, counterpart labels, grading output and revealing names outside their input. Freeze the engine builds, hardware, time limits and seeds after calibration. Record each arm separately by completed and planned denominators. Measure missed labeled defects and false positives alongside confirmed findings, wall/CPU time and cumulative peak memory. Classify timeout, missing evidence, inapplicability, invalid/equivalent mutations and spec ambiguity explicitly. No production calls or state access are needed.

## Phase 9 evaluation protocol

The five domains and packages remain vault, lending, AMM, funded rewards/roles, and two-ledger settlement. The current rewards package is calibration. Use a separately authored funded-rewards/roles package for the held-out arm. Use an independently authored synthetic settlement package that has no production target. Record package owner, upstream license or permission, exact source revision and hashes, compiler closure, allowed operations, evaluation assumptions and approved local scope for each package. The OpenZeppelin Math result is a separate portability preflight on published MIT source and six exact numerical controls. It adds no positive-defect cases to the five-project evaluation.

Freeze one deterministic baseline and one additional-engine arm per applicable property before the evaluation. Each run uses the existing 18-second controller budget, 1 GiB aggregate memory, one CPU quota, 32 process slots and 1 MiB host evidence cap. Record engine-specific bounds, seeds, compiler hashes and configuration. Use the same input sequence for the baseline and comparison. Repeat each fixed seed, then compare how changed seeds affect sample-based engines. Each timeout and skip stays in the planned denominator and separately outside the completed-check denominator.

Capture an opaque case ID, committed expected outcomes and eligibility before executing. The evaluator stores expected labels outside the staged package and reviewer payload. Give the adjudicator both outcome records only after reviewing ends. Evaluate confirmed findings, misses, false positives, independent contributions, specification validity, wall time, CPU, peak RSS and replay agreement. Miss rate is undefined for the upstream Math preflight because it contains no labeled defective controls. The five-project evaluation remains unexecuted. [Phase 9 measured results](PHASE9_RESULTS.md)

## Phase 10 independent-source pilot

|Domain|Pinned package|Eligible checks|
|---|---|---|
|Lending|Compound ExponentialNoError|Fixed-point accrual and truncation arithmetic. Full lending market excluded.|
|Tokenized vault|Solmate ERC-4626|Deposit, previews, rounding and full redemption with an ordinary asset.|
|AMM|Solidity by Example CPAMM|Initial share supply, fixed-fee quote and reserve reconciliation.|
|Staking and rewards|Solidity by Example StakingRewards|Two funded epochs, two participants, exact boundaries, duration authority, funding rejection and ordinary token boundaries.|
|Governance authority|OpenZeppelin Ownable2Step|Pending-owner role, authorized acceptance and cleanup. Full governance excluded.|

These are five independently developed upstream code packages from four upstream repositories. Project-owned harnesses observe outcomes, and the label key is committed separately for scoring after verified evidence is available. The first pilot compares known-correct arithmetic and permissions under declared assumptions, with two deliberately changed recorder values. The recorded controls measure the reviewer and evidence pipeline. The upstream implementations stayed unchanged. Label concealment from the runner is verified. Fixture authors are not blinded, and this pilot has no independently labeled upstream protocol defects. Record upstream defect recall as undefined.

The evaluation records distinct contributions by compiler, source parser, execution, exact reference and optional static analysis. Static observations require independent adjudication before assigning true or false positives. Compare the same selected Slither detectors on both eligible packages under the retained resource limits. Report unsupported engine/package pairs explicitly. Preserve the existing five-domain calibration plans and their prior results as regression, and use the next independent labeled set for genuine defect detection estimates. [Phase 10 results](PHASE10_RESULTS.md)
