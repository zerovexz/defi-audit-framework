# Selected Rust crate notice reconciliation

The offline index covers every crate in the pinned 314-package Linux graph. It verifies original crate checksums and bundled notice hashes, derives metadata and VCS information from the actual release archives, checks retained exact-revision upstream text hashes, and reproduces a deterministic per-crate index. It does not run Cargo, build scripts, macros or downloaded code.

```powershell
python -I -S -B tools/litesvm_notice_index.py
python -I -S -B tools/litesvm_notice_index.py --publish
```

Publication creates the index once and then accepts only identical bytes. Original graph, source archives and runtime pins remain unchanged.

|Notice evidence|Selected crates|
|---|---:|
|Bundled notice files checked against original graph|197|
|Exact-revision upstream texts retained|111|
|Full MIT permission text embedded in release README|1|
|Unresolved notice text|5|
|Total|314|

The [index](../tools/vendor/litesvm-notices/index.json) has SHA-256 `dd3abf8b9ccaf68620c77f7547093618ce4914daad7f334e550b1e432e7a18bd`. Each row records name/version, crate digest, declared license, repository/VCS metadata, bundled members, upstream URLs/local paths/digests, embedded texts and any missing evidence. qstring 0.7.2 contains its full MIT text in `README.md`, including `Copyright 2017 Martin Algesten`; no inferred text or attribution was added.

|Unresolved crate|Observed release declaration|Missing material and checks|
|---|---|---|
|derivation-path 0.2.0|MIT OR Apache-2.0|Release README declares the license. Exact commit `dec9b215770cc5d4445edc02b61586b29b4f3dfb` has no full text or license-named file.|
|percentage 0.1.0|MIT OR Apache-2.0|Release has no notice text, repository or homepage. VCS hash `8976cb31cdbe125d6ad3eac6834b53e1eb2f0878` is retained; current registry metadata supplies no source URL. The registry-linked publisher's current public repository listing has no percentage repository.|
|solana-bls-signatures 3.4.0|Apache-2.0|Declared repository `anza-xyz/solana-sdk` returns HTTP 422 for recorded revision `41fa4f8fab8d59f369426fa56aacf92681295688`. No matching revision license retained.|
|solana-bls12-381-syscall 0.1.1|Apache-2.0|Exact `anza-xyz/cryptography` tree at `57da8eb7c3a71ff4a4e49fe76b3032ca829251aa` has license files only under `curve25519`; they are not ancestors of the syscall package. No root or package-path notice text was found.|
|void 1.0.2|MIT|Both release and exact tag README declare MIT but omit full permission text. Tag 1.0.2 resolves to `ab2f4dbb7c95c144ccba2fa8afd11e155aa91133`. Its retained README names Jonathan Reem and has SHA-256 `f85783a6fcf9ecc19edabd710775a88430d9e886f46728bfd7d65cef55ff3e73`.|

No external messages or maintainer requests were sent. [Retained HTTP research and hashes](../research/capability-v1/notice-research/index.json) records registry responses, the unavailable commit response and both relevant recursive trees. [Initial release metadata](../research/capability-v1/rust-notice-intake.json) and [upstream text retrieval](../research/capability-v1/rust-notice-retrieval.json) remain pinned inputs.

This resolves retained-text provenance for 112 of the original 117 filename-scan gaps. It does not close redistribution qualification: the five missing texts remain, and upstream NOTICE files, modification/linking obligations, resolver-only packages, binary distributions and toolchain/runtime notices need their own review. The existing local LiteSVM execution qualification has the separately documented fixed profile. [Runtime qualification](LITESVM_DEPENDENCY_QUALIFICATION.md)

The [cycle-2 targeted follow-up](../research/product-cycle2/notice-followup.json) found maintainer publication context for the unavailable BLS revision, including the stale checkout described in upstream PR 851. The exact commit remains unavailable in the identified maintainer fork and no new authoritative missing license text was retained. All five unresolved texts and the original immutable index remain unchanged.

The [resumed independent dependency review](../research/omni-resumed/responses/dependency-qualification.txt) accepts only the unchanged fixed local technical execution qualification and leaves all five texts plus distribution obligations incomplete. The index's embedded-permission detector is a heuristic over retained hashed bytes; it does not independently establish complete terms, package-path applicability or redistribution sufficiency. No notice text or attribution was synthesized, and no external message was sent.
