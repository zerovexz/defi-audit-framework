# Milestone local reproduction

Run PowerShell from `D:/path/to/defi-audit-framework`. These commands execute only the explicitly approved local educational sources; no provider request is part of reproduction.

Build and execute the separately admitted native Rust processor:

```powershell
wsl.exe -d Ubuntu-24.04 -u root -- /bin/bash /mnt/d/path/to/defi-audit-framework/tools/build_solana_native.sh --native assessments/solana-ledger cd48b174ac840e3a2fee50a2da79ea9c8e13590819b0fa0c8f1b5d4f66057046
python -I -S -B tools/solana_native_assurance.py --source assessments/solana-ledger --manifest-sha256 cd48b174ac840e3a2fee50a2da79ea9c8e13590819b0fa0c8f1b5d4f66057046 --execute-approved
```

The output creates a new immutable receipt directory. This route uses a trusted host Rust builtin, fixed pinned dependencies and an explicit reviewed-source registry. It provides no SBF, CPI, Anchor, SPL or Token-2022 equivalence. Two executable-account cases are rejected at setup and do not exercise processor branches. The original System Program tools and executable retain their historical identity.

Build and observe the explicitly registered source control:

```powershell
wsl.exe -d Ubuntu-24.04 -u root -- /bin/bash /mnt/d/path/to/defi-audit-framework/tools/build_solana_native.sh --native assessments/solana-ledger-no-signer 3621268a7ace4660d9cd4d3f989c5234376756120af72b8e22b0300be535ee23
python -I -S -B tools/solana_native_assurance.py --source assessments/solana-ledger-no-signer --manifest-sha256 3621268a7ace4660d9cd4d3f989c5234376756120af72b8e22b0300be535ee23 --execute-approved
```

Expected control result: one case differs because an unsigned debit commits. The control is allowed for testing and rejected by semantic grading.

Revalidate existing weighted jobs through the common workflow and independent trace reader:

```powershell
python -I -S -B tools/milestone_weighted_assurance.py --execute-approved milestone-weighted-trace
python -I -S -B tools/milestone_weighted_assurance.py --execute-approved milestone-weighted-trace-history
python -I -S -B tools/milestone_weighted_assurance.py --execute-approved milestone-weighted-trace-gross
python -I -S -B tools/milestone_weighted_assurance.py --execute-approved milestone-weighted-trace-entry
python -I -S -B tools/milestone_weighted_assurance.py --execute-approved milestone-weighted-trace-reverse
python -I -S -B tools/milestone_weighted_assurance.py --execute-approved milestone-weighted-trace-rollback
python -I -S -B tools/milestone_weighted_assurance.py --execute-approved milestone-weighted-trace-beneficiary
python -I -S -B tools/milestone_evaluation.py score
python -I -S -B -m unittest discover -s tests
python -I -S -B tests/test_vault.py --wsl
```

Completed weighted workflow commands resume their original jobs, preserving original measurements. Clean scalar expectation: 64 satisfied. History, gross, entry, reverse, rollback and beneficiary controls retain respectively 23, 45, 17, 11, 16 and seven violated assertions. Each control changes one financial behavior; an assertion count is not an independent-defect count. Raw accepted-transition assurance additionally requires 16 actions, 33 complete states and 34 rational audits to match the independent reference.

History and gross controls reach their changed paths and fail internal audits, rolling back the operation. Entry repricing, reverse arithmetic and beneficiary controls commit wrong behavior. The rollback control returns zero for a logical slippage failure while committing the debit; it omits `REVERT` and does not bypass EVM atomicity.

Revalidate published acceptances, current coverage and original reference keys:

```powershell
python -I -S -B tools/milestone_acceptance.py native
python -I -S -B tools/milestone_acceptance.py planning
python -I -S -B tools/milestone_acceptance.py weighted
python -I -S -B -m unittest discover -s tests -p test_weighted_lp_evidence.py -v
python -I -S -B tools/defensive_coverage.py
python -I -S -B tools/milestone_taxonomy.py
python -I -S -B tools/milestone_report.py host-corrected
```

The report command reuses the hash-bound final host validation receipt when its Python and shell inputs are unchanged; it makes no provider request. It reconstructs native/planning acceptance, verifies the independent weighted consumer review, grades all seven original weighted jobs through the coverage consumer, resumes terminal workflows without new jobs, checks the original and supplemental keys, and reproduces current machine-readable records. `milestone_acceptance.py weighted` alone is an index publisher; coverage additionally requires the stronger consumer. The original 88/97 baseline and twenty-area matrix are preserved; current records use `current-coverage.json` and `current-matrix.json` under `research/milestone-coverage/`.

To measure a new host validation after an intentional source change, choose a new `host-...` label with `tools/milestone_validation.py`. Existing validation labels reject changed inputs. Prior logs, including the five explicit WSL controls, are retained in `research/milestone-validation/prior.json`. A fresh `unittest` command executes the tests again; reading the saved validation record does not.

Recorder deployment sizes remain those of local Forge test instrumentation. The record does not establish production deployment eligibility. Scale 600 rejects unrepresentable fee increments rather than truncating. The sixteen supplemental evaluation cases have a separate key; prior fourteen-case and eighteen-case keys remain unchanged.

Original failed author/provider receipts, the failed first Rust compile, setup panic, oversized weighted recorder and hashes-only recorder remain retained for inspection. Five Rust notice-text gaps and redistribution qualification remain open.

Do not rerun `tools/omni_resumed_report.py` for this milestone: it publishes the immutable earlier 27-assignment, 88/97 baseline. The separate milestone report records both completed and incomplete dispatches and makes no inference from catalog cost estimates to provider charges. Original external assignment IDs reject redispatch. Current reproduction is local and uses no API credentials.
