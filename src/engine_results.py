"""Shared capability descriptions and result envelopes for existing adapters."""
from foundation import local_path


ENGINES = {
    "litesvm": ("Solana", "1.92.0", ("litesvm-system-transfer",), "system_program_accounting",
                "Local built-in System Program only. Three synthetic accounts, one transfer and one rollback."),
    "mutmut": ("Python model", None, ("mutmut-3.10.0.tar",), "arithmetic_test_assurance",
               "Two generated arithmetic substitutions in one fixed Python fixture with isolated pytest replays."),
    "payout-mutation": ("Python model", None, (), "bounded_reference_test_assurance",
                        "Four named source mutations in a pinned synthetic FIFO allocation."),
    "geth-evm": ("EVM bytecode", "0.8.30", ("geth-evm-1.17.11", "forge", "solc"),
                 "stateful_evm_conformance", "Approved journal write and rollback on two local EVMs."),
    "why3": ("WhyML", None, ("why3-1.6.0.tar.gz", "z3"), "deductive_source_verification",
             "WhyML control-flow verification conditions over mathematical integers use the shared Z3 solver."),
    "clippy": ("Rust", "1.92.0", (), "rust_checked_arithmetic_source_policy",
               "One lint on a locked two-crate fixture with no registry or build scripts."),
    "ortools": ("Integer flow model", None, ("ortools-flow-9.15.6755.tar.gz",), "integral_min_cost_flow",
                "Four-arc reserve allocation. Exact bounded optimum and feasible-flow comparison."),
    "quint": ("Quint", None, ("quint-node-0.35.0.tar.gz", "node-v24.12.0-linux-x64.tar.xz"), "executable_specification_sampling",
              "Seeded bounded safety simulations. Temporal liveness and exhaustive checking are out of scope."),
    "solc": ("Solidity", "0.8.30", ("solc",), "compile", "Approved source and import closure; no repository scripts."),
    "forge": ("Solidity", "0.8.30", ("forge", "solc"), "controlled_execution", "Approved isolated harnesses and bounded test sequences."),
    "slither": ("Solidity", "0.8.30", ("slither-packages.tar.gz", "solc"), "static_analysis", "Detector output can be incomplete or require adjudication."),
    "fraction": ("Numeric observations", None, (), "exact_arithmetic", "Checks a stated accounting reference against measured or abstract inputs."),
    "z3": ("SMT model", None, ("z3",), "abstract_model", "Solves a reviewed model within its assumptions."),
    "medusa": ("Solidity", "0.8.30", ("medusa", "solc"), "stateful_properties", "Bounded sequence pilot; local synthetic harnesses."),
    "hypothesis": ("Python model", None, ("hypothesis.whl", "sortedcontainers.whl"), "sampled_model", "Sampled model properties and no EVM execution."),
    "sympy": ("Numeric model", None, ("sympy.whl", "mpmath.whl"), "symbolic_arithmetic", "Proves abstract equations and recomputes recorded deltas."),
    "pashov": ("Solidity", None, (), "source_inventory", "Text-parser entry points only; no semantic call or inheritance graph."),
    "echidna": ("Solidity", "0.8.30", ("echidna", "solc", "slither-packages.tar.gz"), "stateful_properties", "Bounded approved property campaigns; limited corpus."),
    "halmos": ("Solidity", "0.8.30", ("forge", "solc", "z3", "phase8-symbolic.tar.gz"), "symbolic_bytecode", "Bounded pilot and solver outcomes within harness assumptions."),
    "gambit": ("Solidity", "0.8.30", ("forge", "solc", "gambit-1.0.6"), "mutation_test_strength", "One allowed arithmetic operator family and a small sample."),
    "counterflow": ("Abstract bindings", None, ("counterflow-solver.tar.gz", "phase8-symbolic.tar.gz"), "inductive_model", "Proves properties of a reviewed binding without source equivalence."),
    "cvc5": ("SMT model", None, ("cvc5-1.5.0",), "abstract_model", "Independent solver over reviewed integer obligations, with shared specifications."),
    "simpy": ("Python model", None, ("simpy-4.1.1.whl",), "discrete_event_simulation", "Synthetic settlement recovery with fixed integer event order."),
    "go": ("Go", None, ("native-ledger-go",), "native_accounting", "Pinned project-owned Linux uint64 model, with host unit/fuzz qualification."),
    "smtchecker": ("Solidity", "0.8.30", ("solc", "z3"), "source_assertion_model", "Compiler-generated bounded queries use the existing Z3 solver."),
    "mpmath": ("Numeric model", None, ("mpmath.whl",), "precision_sensitivity", "A fixed grid and exact rational comparison; no continuous stress guarantee."),
    "finite-state": ("Python model", None, (), "finite_state_enumeration", "Two synthetic receipts with an ideal finality assumption."),
    "rust": ("Rust", None, ("native-ledger-rust",), "native_accounting", "Checked integer model; no chain runtime."),
    "circom": ("Circom", "2.2.3", ("circom-2.2.3",), "circuit_constraint_evaluation", "Compiled synthetic constraint evaluated against fixed witnesses."),
    "circom-proof": ("gnark", "Go 1.27.2", ("circom-2.2.3", "circom-groth16", "circom-replay"),
                     "same_artifact_groth16", "One pinned BN254 relation, ephemeral setup and public pairing replay."),
    "tlc": ("TLA+", None, ("tla2tools-1.8.0.jar", "temurin-17.0.17-jre.tar.gz"), "finite_temporal_model",
            "Explicit finite model and weak fairness; no implementation equivalence or real finality."),
    "native-parity": ("Go and Rust", None, ("native-ledger-go", "native-ledger-rust"), "native_differential",
                      "Shared fixed transfer and rollback corpus across the existing native implementations."),
    "gnark": ("gnark", None, ("gnark-proof",), "cryptographic_proof_verification",
              "Synthetic BN254 Groth16 proof and controlled public inputs with ephemeral local test setup."),
    "upgrades-core": ("Solidity", "0.8.30", ("node-v24.12.0-linux-x64.tar.xz", "upgrades-core-1.48.0.tar.gz"),
                      "storage_layout_compatibility", "Compares manifest-pinned standard compiler layouts. Runtime namespace checks are separate."),
    "native-batch": ("Go and Rust", None, ("native-batch-go", "native-batch-rust"), "native_batch_accounting",
                     "Fixed data-only corpus for three-account atomic postings and rejected framing."),
    "receipt-replay": ("Python model", None, (), "local_receipt_execution",
                       "Two fixture processes with a public test key and ideal finality, without chain networking."),
    "spec-assurance": ("JSON", None, ("z3", "cvc5-1.5.0"), "typed_financial_specification_review",
                       "Typed linear integer grammar, explicit assumed conditions and comparison of shared solver queries."),
    "gnark-framing": ("gnark", None, ("gnark-framing",), "proof_framing_controls",
                       "Bounded format and key/public statement controls using the already qualified gnark library."),
    "scribble": ("Solidity", "0.8.29", ("node-v24.12.0-linux-x64.tar.xz", "solc-0.8.29", "forge", "scribble-0.7.10.tar.gz"),
                 "instrumented_postconditions", "Runs annotations on pinned synthetic Solidity after an isolated transformation."),
    "receipt-restart": ("Python model", None, (), "checkpointed_settlement_execution",
                        "A fixed approved checkpoint and fresh local process with no live bridge or network."),
    "native-admitted": ("Go and Rust", None, ("native-batch-go", "native-batch-rust"), "approved_data_package",
                        "Three-account u64 schema with pinned project processors. No package code execution."),
    "reference-proof": ("Circom/snarkjs JSON", None, ("reference-proof",), "external_groth16_interoperability",
                        "Published educational proof vectors and setup-key identities. No ceremony audit."),
    "staticcheck": ("Go", "1.27.5", ("staticcheck-2026.2.2", "go-analysis-1.27.5.tar.gz"),
                    "approved_go_assignment_policy", "One rule on reviewed small Go packages with local-only metadata."),
    "curvesim": ("Numeric model", None, ("curvesim-0.5.0.tar.gz",), "stableswap_trade_accounting",
                 "Balanced two-coin fee and reserve parity on four fixed trades with an integer reference."),
    "scipy": ("Numeric model", None, ("scipy-1.16.3.tar.gz",), "linear_liquidity_feasibility",
              "Bounded segregated reserves and shared funding pool; exact arithmetic verifies the numeric result."),
    "salib": ("Numeric model", None, ("scipy-1.16.3.tar.gz",), "variance_sensitivity",
              "Pinned first and total Sobol indices for three independent binary factors. No continuous or deployed risks."),
    "semgrep": ("Solidity", None, ("semgrep-core-1.189.0", "semgrep-libtree-sitter-0.26", "semgrep-libev-4"),
                "manifest_clock_source_policy", "One reviewed syntactic policy on approved Solidity files."),
    "evmone": ("EVM bytecode", "0.8.30", ("evmone-0.26.0", "evmone-lib-0.26", "solc", "forge"),
               "concrete_evm_differential", "Fixed arithmetic and revert outputs in evmone, Forge and an exact reference."),
    "hevm": ("EVM bytecode", None, ("hevm-0.58.0", "z3"), "symbolic_bytecode_equivalence",
              "Pure arithmetic bytecode with bounded calldata and the existing Z3 solver."),
    "alloy": ("Alloy", None, ("alloy-6.2.0.jar", "temurin-17.0.17-jre.tar.gz"), "bounded_relational_model",
              "A relational model solved with SAT4J for a two-receipt journal."),
    "vyper-admitted": ("Vyper", "0.4.3", ("vyper-0.4.3.tar.gz", "forge", "solc"), "approved_vyper_source_package",
                        "Pinned share previews and two-component settlement using fixed observers and typed ABIs."),
    "vyper": ("Vyper", "0.4.3", ("vyper-0.4.3.tar.gz", "forge", "solc"), "vyper_bytecode_replay",
              "Compile pinned Vyper source and deploy its creation bytecode in an offline Forge recorder."),
}

ALIASES = {"circom-proof": "circom-proof", "payout-mutation": "payout-mutation", "geth-evm": "geth-evm", "python-fraction": "fraction", "z3-model-pilot": "z3", "finite-state": "finite-state",
           "native-parity": "native-parity", "upgrades-core": "upgrades-core",
           "native-batch": "native-batch", "receipt-replay": "receipt-replay", "spec-assurance": "spec-assurance",
           "gnark-framing": "gnark-framing", "receipt-restart": "receipt-restart", "native-admitted": "native-admitted",
           "reference-proof": "reference-proof", "vyper-admitted": "vyper-admitted"}
RESOURCE_FIELDS = ("wall_ms", "child_cpu_ms", "cumulative_child_peak_kib", "timeout_seconds")
VERSION_FALLBACK = {"fraction": "Python standard library", "sympy": "1.14.0", "pashov": "eacfc09b365d2697b83355909d0300607e596ffc"}
SHARED_COMPONENTS = {
    "circom-proof": ("Circom", "gnark 0.16.5", "gnark-crypto"),
    "litesvm": ("Rust", "Solana System Program 4.1.2"),
    "geth-evm": ("Forge for the second EVM", "Solc for the recorder only"),
    "clippy": ("Cargo", "rustc"), "why3": ("Z3", "upstream Why3 standard library"), "quint": ("Node.js", "upstream TypeScript evaluator"),
    "forge": ("solc",), "slither": ("solc",), "echidna": ("solc", "slither front end"), "medusa": ("solc",),
    "halmos": ("forge", "solc", "z3"), "gambit": ("forge for observation", "solc"),
    "counterflow": ("z3",), "smtchecker": ("solc", "z3"), "sympy": ("mpmath dependency",),
    "native-parity": ("go", "rust"),
    "upgrades-core": ("solc storage layout data",),
    "native-batch": ("Go", "Rust"), "native-admitted": ("Go batch", "Rust batch"),
    "spec-assurance": ("Z3", "cvc5", "shared reviewed obligations"), "gnark-framing": ("gnark",),
    "scribble": ("Solc 0.8.29", "Forge replay"),
    "receipt-restart": ("local receipt implementation",),
    "reference-proof": ("gnark-crypto",), "curvesim": ("gmpy2",), "scipy": ("NumPy", "HiGHS"), "salib": ("NumPy",),
    "vyper-admitted": ("Vyper compiler", "Forge EVM", "Solc for the recorder only"),
    "hevm": ("Z3",), "evmone": ("Forge for the second EVM", "Solc for the recorder only"),
    "alloy": ("Temurin JRE",), "vyper": ("Forge EVM", "Solc for the recorder only"),
}
SUPPORT_ROLES = {
    "circom-proof": "shared_proof_verifier",
    "mutmut": "test_assurance",
    "payout-mutation": "test_assurance",
    "solc": "compiler_metadata", "pashov": "source_inventory", "gambit": "mutation_generation",
    "halmos": "shared_solver_path", "counterflow": "shared_solver_path", "smtchecker": "shared_solver_path",
    "native-parity": "cross_engine_comparison",
    "native-batch": "cross_engine_comparison", "native-admitted": "cross_engine_comparison", "receipt-replay": "synthetic_implementation_replay",
    "spec-assurance": "shared_solver_path", "gnark-framing": "shared_proof_verifier",
    "receipt-restart": "synthetic_implementation_replay", "reference-proof": "shared_proof_verifier",
    "vyper-admitted": "shared_compiler_execution_path", "hevm": "shared_solver_path",
}


PINNED_VERSIONS = {"litesvm": "0.15.2", "mutmut": "3.10.0", "payout-mutation": "1.0", "geth-evm": "1.17.11", "clippy": "0.1.92", "why3": "1.6.0", "ortools": "9.15.6755", "quint": "0.35.0", "curvesim": "0.5.0", "semgrep": "1.189.0", "evmone": "0.26.0", "staticcheck": "2026.2.2", "salib": "1.5.2"}
PINNED_VERSIONS.update(solc='0.8.30', forge='1.7.1', slither='0.11.5')


def integration_profile(engine, route):
    manifest = engine in {'solc', 'forge', 'pashov', 'fraction', 'slither', 'semgrep', 'upgrades-core'}
    profile = {'input_mode': 'approved_manifest' if manifest else 'fixed_reviewed_profile',
               'upstream_complete': False,
               'configuration': 'Only the options selected by the existing adapter are executed.',
               'boundary': 'Source observations, actual execution, abstract reference and proof evidence have separate meanings.'}
    if engine == 'slither':
        profile.update(configuration='Admitted packages select exactly three detectors; older fixed fixture runs have their recorded detector scope.',
                       admitted_package_detectors=['unchecked-transfer', 'divide-before-multiply', 'timestamp'])
    elif engine == 'forge':
        profile.update(configuration='Admitted packages execute only test_RecordObservations(), offline, one thread, pinned solc and Cancun.',
                       unsupported=['arbitrary repository scripts', 'unreviewed cheat-code or network access', 'automatic property discovery'])
    elif engine == 'solc':
        profile.update(configuration='Closed standard JSON source map, Cancun, no import callback, default optimizer.',
                       unsupported=['network import resolution', 'arbitrary build configuration', 'unlinked external libraries'])
    elif engine == 'native-admitted':
        profile.update(input_mode='approved_data_manifest', configuration='Three-account-u64 cases interpreted by fixed Go and Rust binaries.',
                       unsupported=['compiling supplied Go or Rust implementation source'])
    elif engine == 'vyper-admitted':
        profile['configuration'] = 'Only share-preview-v1 and the two-component settlement-v1 ABI profiles.'
    elif engine == 'litesvm':
        profile['configuration'] = 'One pinned native System Program executable scenario; custom SBF, CPI and SPL remain unqualified.'
    return profile


def describe(root):
    runtime = local_path(root, "tools/vault-runtime")
    result = {}
    for engine, (language, compiler, dependencies, capability, limit) in ENGINES.items():
        missing = [path for path in dependencies if not local_path(runtime, path).is_file()]
        if engine == "pashov":
            if not local_path(root, "tools/vendor/pashov/entry_points.py").is_file():
                missing.append("tools/vendor/pashov/entry_points.py")
        if engine == "clippy":
            paths = [f"rust-download/{name}-1.92.0-x86_64-unknown-linux-gnu.tar.xz"
                     for name in ("rustc", "rust-std", "cargo", "clippy")]
            missing.extend(path for path in paths if not local_path(root, path).is_file())
            dependencies = tuple(paths)
        if engine == "salib" and not local_path(root, "tools/vendor/salib-1.5.2/sobol_estimators.py").is_file():
            missing.append("tools/vendor/salib-1.5.2/sobol_estimators.py")
        route = ("approved_packages_and_fixtures" if engine in {"solc", "forge", "slither", "fraction", "pashov", "upgrades-core", "semgrep"}
                 else "pinned_reference_models" if engine in
                  {"z3", "cvc5", "simpy", "go", "smtchecker", "mpmath", "finite-state", "rust", "circom", "litesvm",
                  "tlc", "native-parity", "gnark", "circom-proof", "native-batch", "receipt-replay",
                  "spec-assurance", "gnark-framing", "scribble", "receipt-restart", "alloy", "vyper", "native-admitted",
                  "reference-proof", "scipy", "salib", "vyper-admitted", "hevm", "evmone", "curvesim", "staticcheck",
                  "why3", "ortools", "quint", "clippy", "geth-evm", "payout-mutation", "mutmut"}
                 else "pinned_legacy_fixtures")
        result[engine] = {"language": language, "compiler": compiler, "dependencies": list(dependencies),
                           "capability": capability, "status": "unavailable" if missing else "available",
                           'availability_basis': 'dependency_file_presence_only',
                           'execution_readiness': 'unmeasured_until_verified_run',
                          "missing_dependencies": missing, "adapter": "implemented", "route": route,
                          "pinned_version": PINNED_VERSIONS.get(engine),
                          "limitation": limit, "compatibility": "verified_per_run",
                           "shared_components": list(SHARED_COMPONENTS.get(engine, ())),
                          "role": SUPPORT_ROLES.get(engine, "evaluation_method"),
                          "integration_profile": integration_profile(engine, route)}
    return result


def normalized(source, digest):
    versions = source.get("versions", {})
    results = []
    for index, row in enumerate(source.get("tools", [])):
        tool = row["tool"]
        engine = ALIASES.get(tool, tool.split("-")[0])
        info = ENGINES.get(engine)
        resources = {name: row.get(name) for name in RESOURCE_FIELDS}
        severity = row.get("status", "unavailable")
        status = severity if severity in {"completed", "failed", "skipped", "blocked", "timed_out", "unavailable"} else "unknown"
        results.append({"engine": engine, "tool": tool, "status": status, "code": row.get("code"),
                        "version": row.get("version") or versions.get(engine) or VERSION_FALLBACK.get(engine),
                        "capability": info[3] if info else "unknown", "limitation": info[4] if info else None,
                        "shared_components": list(SHARED_COMPONENTS.get(engine, ())),
                        "role": SUPPORT_ROLES.get(engine, "evaluation_method") if info else "unknown",
                        "resources": resources, "evidence": {"sha256": digest, "tool_index": index},
                        "findings": row.get("findings", []),
                        "measurements": {name: row[name] for name in ("tests", "checks", "outcomes", "controls",
                            "entries", "model", "proof", "baseline", "contracts", "diagnostics", "observations",
                            "observation_locations",
                            "outcome", "warnings", "detector_scope", "source", "seed", "transaction_limit",
                            "constraints", "public_inputs", "field", "proof_sha256", "declared_namespaces",
                            "r1cs_sha256", "sym_sha256", "source_sha256", "vk_sha256",
                            "solver_versions", "generated_sha256", "specification_sha256",
                            "resolved_nonstandard_packages") if name in row}})
    return results


def consolidate(rows):
    """Keep distinct engine references for equivalent claims and retain disagreements."""
    grouped = {}
    for row in rows:
        key = (row["property"], row["case"], row["source"], row["line"])
        claim = grouped.setdefault(key, {key: row[key] for key in
                                   ("property", "case", "source", "line", "assumptions", "kind")})
        samples = claim.setdefault("support", [])
        if row["support"] not in samples:
            samples.append(row["support"])
    for claim in grouped.values():
        verdicts = {row["verdict"] for row in claim["support"]}
        claim["verification_status"] = ("contradictory_evidence" if len(verdicts) > 1 else verdicts.pop())
        if claim["verification_status"] == "contradictory_evidence":
            claim["kind"] = "contradictory_evidence"
    return list(grouped.values())
