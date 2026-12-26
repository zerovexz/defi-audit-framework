# Local evidence and review architecture

## Current product workflow

The existing `assessment.py workflow` command now binds an approved workflow digest, independent schema-2 assertions and admitted packages to existing queue jobs. Preview checks the closed source map and execution compatibility without starting jobs. Explicit execution stages only approved source bytes in the existing isolated runner. Original measurements are validated before the reusable typed reader supplies quantities to the assertion evaluator. `workflow-report` reconstructs a scoped conclusion, and `workflow-resume` continues the original pinned work. AI packets and separately stored opinions cannot overwrite measurements or approve specifications. [Current workflow](PRODUCT_WORKFLOW_RUNBOOK.md) · [Measured acceptance and limitations](PRODUCT_CYCLE1_RESULTS.md)

The sections below retain the historical architecture stages. Descriptions of proposed or disconnected components apply to those earlier stages, not the entire current application.

## Executable boundary today
Phase 1 retains its trusted in-process diagnostic. Phase 2 also supports a single project-owned ledger subprocess with fixed commands and a bounded lifetime. Its inputs are a fixed local manifest and a small hash-pinned ledger. It cannot run commands, load plugins or call a provider. The CLI writes allowlisted JSON fields and fixed error codes. Its trust boundary assumes a private project directory controlled by its owner. Do not use this process as an isolation mechanism for untrusted code.

## Proposed flow after review
Intake validates a human-approved manifest and freezes the source into a read-only snapshot. A coordinator computes a plan from authorized properties and capabilities. A local runner leases one task at a time. An adapter emits an execution envelope and content-addressed artifacts. A reviewer links evidence to a property before a report can include a finding. The terminal reads state through a query interface. A future UI can consume that same interface.

SQLite with foreign keys, explicit transactions and a single writer is sufficient for one workstation. Keep evidence bytes in per-run directories with SHA-256, byte length, media type and relative location. Stage writes under the run, atomically rename on the same volume, then commit references. On restart reconcile orphan temporary files without treating them as completed tasks. Keep generated caches outside snapshots. Prune only regenerable caches after checking active leases. Never prune original evidence as cache.

## Contracts (design version 1)
All records carry schema_version, stable ID, creation time, source/provenance IDs. Reject unknown schema versions and unrecognized authority fields.

|Record|Required payload and relationships|
|---|---|
|ProjectManifest|Owner approval and evidence reference, authorized asset roots, immutable revision, allowed local environment and operations, exclusions, compiler/build description, intended behavior and docs. Expire or revoke approval explicitly.|
|SourceSnapshot|Manifest ID, normalized relative paths, content hashes, revision, compiler settings and digest. Reject links, devices, absolute paths and case collisions.|
|ToolCapability|Adapter and underlying engine IDs, registration version, platform, compiler/EVM range, supported formats, version probe, resource profile, isolation requirement. Unknown compatibility blocks execution.|
|Task|Run, role, snapshot, property IDs, dependencies, attempt, input digest, allowed actions, deadlines and budget.|
|ToolRun|Task, adapter/engine identities and versions, compiler, config hash, sanitized argv, limits, start/end, exit, termination reason and raw artifact IDs.|
|Property|Versioned predicate, units, preconditions, rounding convention, state binding, exclusions and human approver.|
|EvidenceArtifact|ToolRun, content hash, bounded length, format, restricted relative path, provenance and retention.|
|ReviewCandidate|Raw record IDs, property and code span, hypothesized cause, assumptions, alternatives, evidence state.|
|Finding|Candidate links, root cause, expected/observed behavior, review disposition, relevance, remediation, severity and confidence recorded separately.|
|CoverageRecord|Taxonomy ID, property version, manifest, eligible mechanism, attempted runs, observed outcome, reason for any gap.|
|BudgetRecord|Task/provider/account, reserved tokens/currency, actual usage, request ID, deadline and cancellation state.|

Adapters expose describe, probe, validate_inputs, run and normalize. Health includes executable checksum and compiler compatibility. Preserve raw structured output (including SARIF where supported) separately from normalized records. Record clean completion only after a successful build, accepted exit and schema-valid result. Timeout, unsupported input, skipped, tool error and findings remain distinct. Group by snapshot, property, code location and cause. Record shared solc, solver, harness and wrapper ancestry. Preserve dissent and unmatched raw records.

## Queue and worker contracts
A transactional lease transitions pending to running. Completion records evidence hashes in the same commit as task status. Expired leases become timed_out, with a bounded new attempt on explicit retry. Other terminal states are completed, failed, blocked, cancelled and skipped. A failed prerequisite blocks its dependents only. Resume keys hash input revision, tool/version, property, config and seed. Never reuse a success after these change. Cancellation closes admission, terminates isolated jobs, captures status, then releases leases.

Each task receives {role, task_id, scope_id, snapshot_hash, path_refs[], property_refs[], artifact_refs[], allowed_tools[], token_cap, deadline}. Each returns {task_id, facts[{claim, refs}], assumptions[], uncertainties[], outputs[], disposition}. The coordinator alone schedules work. Workers cannot delegate, call shells, alter policy or approve evidence.

|Role|Specific input|Expected output|
|---|---|---|
|Context reviewer|Approved documents and source spans|Component map with unresolved trust assumptions|
|Specification drafter|Intended behavior and units|Draft predicate and preconditions for human approval|
|Accounting reviewer|Ledger identities, units and rounding rules|Expected transitions and discrepancies with references|
|Test-quality reviewer|Assertions, controls, mutation outcomes|Non-equivalent survivors and untested boundaries|
|Evidence summarizer|Validated artifact IDs|Expected vs observed outcome, linked to raw record|
|Independent verifier|Original spec, snapshot and evidence|Independent disposition; disagreements sent to lead|

Review states are unverified, locally supported, supported under model assumptions, manually reviewed, disputed, rejected or not assessed. Formal support requires an explicit mapping to implementation. A passing fuzz campaign records its seed and bounds. Mutation results describe test sensitivity. Unknown impact stays unknown.

## CLI and reporting
Implemented: doctor, smoke, and the Phase 2 submit, resume, status, cancel and provider status commands. Proposed after gate: tools list, setup, project init, benchmark, status, resume, report and failure details. Status derives phase, task, errors, remaining token/cost budget, measured CPU/RAM and artifact path from run state. Debug and verbose projections use the same redaction policy. Export Markdown, JSON, coverage rows and manifest only after a human has reviewed local redacted output. A tool error must remain visible alongside independent results.

## Phase 2 implementation

The Windows queue stores a single synthetic task per run. SQLite v1 records status transitions and result bytes in the same commit. A lease token fences previous owners, even after cancellation. Reclaim records the expired attempt and stops after three attempts. Submission binds exact manifest bytes, approved fixture bytes and the adapter source digest. Resume checks the digest before starting a fresh attempt. SHA-256 detects accidental evidence changes. It does not authenticate a writable database against its owner.

The Windows worker has a fresh temporary directory, a minimal environment, suppressed inherited I/O and a two-second wall deadline. Its test timeout case also exits independently after six seconds. The WSL namespaces are a separate validated containment probe. Admission of compiler or third-party code requires wiring the runner to an enforceable worker boundary and repeating those checks through the real adapter.

Provider profiles contain endpoint, allowed credential origin, role, model, ordered slots and budget metadata. Deterministic mode starts with zero credentials. AI-assisted mode needs a ready primary. Worker mode needs both roles. Multiple slots share a profile budget, and a stopped profile cannot rotate to another key. The only implemented transport returns fixed synthetic responses. The profile diagnostic prints availability and slot counts. Connectivity testing, account-wide persistent accounting, live transport and hosted integrations are separate milestones.

## Phase 3 vault adapter

The existing SQLite queue now admits one pinned synthetic Solidity project through a separate vault adapter. The Windows coordinator and Linux worker exchange a bounded JSON record. The launcher checks on-disk executable and package hashes. Runtime resources are bounded in a disposable cgroup and namespaces for each attempt. Closing the control pipe signals group cancellation. Raw tool output and normalized evidence are persisted together under the same evidence hash. The queue retains task state, while the tool records separately describe analysis outcomes. The CLI exposes capabilities, tasks, start, resume, cancel, status and Markdown report. See the [runbook](VAULT_PIPELINE.md) for exact controls.

## Phase 4 evidence review

Evidence review operates as a separate consumer of a completed vault artifact. It reads a four-card numeric view, verifies typed worker and primary replies, and records advisory outcomes with the source run and digest. The opt-in network broker has no external tool dispatch and accepts one-use approval tied to the exact endpoint, model, input recipe and reservation. SQLite holds account limits and in-flight reservations across credential slots and process restarts. The optional WSL Z3 model control reuses the established runner and does not change the default vault analysis path.

## Phase 11 reference-suite path

The existing assessment CLI admits a versioned set of local model properties and binds selected modules and compatible adapters to the job scope. The WSL staging helper verifies the versioned catalog digest and stages selected pinned runtime files. It carries no deployment target, repository script or credential. The same worker registrar normalizes each tool's completion, unavailable state or skip and attaches artifact and model-scope references. Z3 and cvc5 publish independent solver outcomes over the same obligations. A timeout remains incomplete, and only definitive inconsistent verdicts count as solver disagreements.

Reference and independent-source Solidity package runs remain separate assessment types inside the same queue and report interface. Native Go output is compared with the Python reference. SimPy supplies an event replay in addition to the deterministic accounting sequence. Selected runtimes are loaded serially within the existing cgroup and timeouts. [Commands and selection](PHASE11_RUNBOOK.md)
