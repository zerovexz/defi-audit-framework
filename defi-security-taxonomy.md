# DeFi protocol security taxonomy

Research cutoff **8 December 2026**. The review covers failures in a DeFi project’s contracts, token integrations, pricing and solvency model, governance, bridge, execution environment, and project-operated web infrastructure. Inclusion requires a plausible effect on protocol assets, availability, state, authority, or the integrity of the project-operated service. Project website incidents are labeled by whether they affected on-chain protocol authority or the delivery of the site.

A **weakness** is the control or invariant that failed. An **enabling technique** is a capability or resource, such as flash liquidity. An **outcome** is the resulting effect, such as unauthorized borrowing, unbacked minting, or frozen withdrawals. One incident can cross several families.

The coverage is anchored in Solidity/EVM and extends to selected Solana, Move/Sui, CosmWasm/IBC, Substrate, and other runtime examples where those platforms change the security assumptions. The entry list synthesizes published standards, audit references, and incident reports. New designs can introduce additional risks. Recent public incidents are labeled according to the quality of the available evidence.

## Contract execution and accounting

### 1. Authorization, permissions, and privileged actions

**Review question.** Do all state-changing paths enforce the intended caller, role, account, and scope?

- Missing function-level access control
- Missing per-account or per-position authorization
- Incorrect role hierarchy and privilege escalation
- Default-admin or role-administrator misconfiguration
- Authorization based on transaction origin
- Confused deputy or unintended permission inheritance
- Unrestricted mint, burn, withdrawal, sweep, or rescue
- Overbroad operator delegation and failure to revoke access
- Unprotected pause, unpause, emergency, or risk-parameter changes
- Unsafe ownership transfer, renunciation, or orphaned administration
- Uninitialized or sentinel address accepted as an authorized identity
- Migration or recovery path exposes administrator-equivalent operations
- Public registration of an integration grants trusted execution or callback privileges
- Authorization checks constrain caller but omit affected asset, market, or operation
- Emergency and routine privileges share an unintended authorization path

References. [OWASP SCWE][scwe], [OWASP SCSVS][scsvs], [Solidity security guidance][sol], [Hydration in DefiLlama][llama].

### 2. External calls, callbacks, and reentrancy

**Review question.** During every external call, do writes and public reads already reflect a consistent state?

- Same-function reentrancy
- Cross-function reentrancy
- Cross-contract reentrancy
- Read-only reentrancy
- Token-hook and receiver-callback reentrancy
- Callback sender or invocation-context authentication failure
- Unchecked external-call status or return data
- Arbitrary call or unsafe delegatecall authorization
- Return-data gas griefing and external-call gas hazards
- Untrusted revert propagation and broken batch isolation
- Callback authorization remains valid outside the expected operation lifecycle
- Untrusted dependency returns success without performing the expected transfer
- Selector allowlist permits calls through a mutable proxy or dispatcher
- Reentrancy crosses reward, liquidation, valuation, or bridge module boundaries
- Successful outer transaction retains a failed inner operation’s partial accounting update

References. [OWASP SCWE][scwe], [Solidity security guidance][sol], [Vyper compiler advisory][vyper], [Penpie postmortem][penpie], [MultiversX postmortem][multiversx].

### 3. Solidity, EVM, compiler, and bytecode hazards

**Review question.** Does deployed bytecode match the reviewed behavior under its exact compiler settings and chain rules?

- ABI encoding or decoding mismatch
- Packed-encoding hash ambiguity
- Function-selector collision and fallback dispatch ambiguity
- Inline assembly memory or storage corruption
- Dirty upper bits, unsafe sign extension, and word-level assumptions
- Storage-reference aliasing, shadowing, and incorrect slot access
- Unsafe transient-storage assumptions across nested calls or delegatecalls
- Contract-existence assumptions during construction or at counterfactual addresses
- Forced ETH and native-balance accounting assumptions
- Fork-specific opcode or gas semantics, including SELFDESTRUCT changes
- Compiler and optimizer defects, including incorrect lock allocation
- Address derivation, deterministic deployment, or bytecode-verification mismatch
- Noncanonical or ambiguous byte encodings interpreted differently across components
- Compatibility runtime disagrees with EVM rules for caller identity or failure rollback
- Precompile or native entry point violates the contract’s atomicity assumptions
- Deployment-specific optimizer or compiler behavior invalidates source-level assumptions

References. [Solidity security guidance][sol], [Solidity known compiler bugs][solbugs], [OWASP SCWE][scwe], [Vyper compiler advisory][vyper], [MultiversX postmortem][multiversx], [Hydration patch reporting][hydrationpatch].

### 4. Proxies, upgrades, deployment, and migration

**Review question.** Is the live deployment initialized, authorized, and compatible across every supported migration?

- Uninitialized proxy or implementation
- Reinitialization or missing parent initialization
- Constructor state assumed to exist in proxy storage
- Storage layout collision or incompatible storage migration
- Unauthorized upgrade or implementation replacement
- Proxy-type mismatch, including transparent and UUPS assumptions
- Beacon upgrade blast radius
- Diamond facet selector collision and storage namespace conflict
- Upgrade rollback failure or accidental bricking
- Migration double-credit, stranded balances, and stale legacy privileges
- Incorrect deployment links, addresses, chain configuration, or role handoff
- Reviewed source or build differing from the deployed implementation
- Post-upgrade default values activate previously unreachable behavior
- Proxy admin ownership transfer bypasses the intended governance path
- Old implementation, market, or migration route remains reachable after deprecation
- Allowlisted proxy silently changes its implementation or behavior
- Cross-chain deployments diverge in state layout, verifier config, or activation time

References. [OpenZeppelin upgrade guidance][upgrade], [OWASP SCWE][scwe], [Cyfrin audit checklist][cyfrin], [Term Finance recovery update][term], [Unlock governance record][unlock].

### 5. Arithmetic, balances, and state invariants

**Review question.** Are assets, shares, debt, and fees conserved at boundary values and across repeated operations?

- Integer overflow, underflow, or unsafe unchecked arithmetic
- Divide-by-zero and zero-supply handling errors
- Missing input validation for invalid amounts, addresses, indices, and array lengths
- Precision loss and truncation
- Incorrect rounding direction
- Cumulative rounding drift and dust-accounting errors
- Incorrect token decimals, fixed-point units, or scale factors
- Narrowing casts and signed/unsigned conversion errors
- Order-of-operations errors and intermediate overflow
- Stale cached totals and internal/external balance divergence
- Broken conservation, double credit, double spend, or missing debit
- Wrong fee base, fee recipient, fee tier, or fee accrual interval
- Non-atomic state transitions, partial updates, and invalid state transitions
- Division before multiplication destroys precision at low values
- Inverse operations disagree on rounding across deposit, redeem, mint, or borrow
- Self-transfer or aliased accounts receive inconsistent debits and credits
- Numerical solver leaves its valid domain, fails to converge, or returns an invalid root
- Incremental accounting and full recomputation disagree on the same state
- Zero balance, zero supply, and zero economic liability diverge
- Bootstrap-only logic becomes reachable again after supply returns to zero
- Unchecked partial rollback or fail-open fallback leaves accounting state inconsistent

References. [OWASP SCWE][scwe], [Solidity security guidance][sol], [Balancer postmortem][bal], [Yearn yETH incident disclosure][yearn], [Sonne incident analysis][sonne].

### 6. Tokens, receipt assets, and asset adapters

**Review question.** Does the integration preserve its accounting and permissions for every asset behavior it accepts?

- Missing return values and false-returning ERC-20 transfers
- Fee-on-transfer and transfer-tax misaccounting
- Rebasing, reflection, and other unsolicited balance changes
- ERC-777, ERC-721, and ERC-1155 callback handling
- Approval update race and nonstandard allowance semantics
- Pausable, blocklisted, or restricted-transfer assets
- Externally mintable, burnable, confiscatable, or upgradeable collateral
- Native/wrapped-native mismatches and refund errors
- Transfer or balance checks that account for the requested amount instead of the received amount
- Receipt tokens that encode different redemption, precision, or transfer semantics
- NFT collateral misclassified by collection, token ID, wrapper, or floor-price source
- Two token addresses resolve to the same underlying asset or transfer behavior
- Noncanonical asset identity across wrappers, share classes, or chain namespaces
- Token-program or mint authority substitution in a non-EVM integration
- Recovered-token logic misidentifies protocol backing as surplus
- Protocol-issued token carries a hook or mutable behavior assumed absent by integrations
- Rebasing denominator differs between a receipt token and its collateral adapter

References. [Weird ERC-20 catalog][weird], [OWASP SCWE][scwe], [Cyfrin audit checklist][cyfrin], [Compound/TUSD disclosure][tusd].

### 7. Protocol signatures, attestations, and forwarded calls

**Review question.** Does a signature authorize exactly the intended action, chain, contract, spender, and period of use?

- Same-contract, cross-contract, and cross-chain signature replay
- Missing nonce, expiry, cancellation, or correct nonce scope
- EIP-712 domain-separation or typed-data mismatch
- Missing action, asset, amount, recipient, or spender binding
- Signature malleability and invalid signer handling
- ERC-1271 contract-signature validation errors
- ERC-2612 permit and Permit2 scope or consumption errors
- Forwarder spoofing and unauthenticated meta-transactions
- Protocol trusted-forwarder and multicall composition corrupts caller identity
- Backend-issued quote, oracle update, or claim authorization is usable in the wrong context
- Signatures omit the current configuration version or authorization epoch
- Contract signer accepts malformed data or incorrect signature verification context
- Aggregate signer verification fails to bind the actual validator set or threshold

References. [EIP-712][eip712], [OWASP SCWE][scwe], [OpenZeppelin ERC-2771 disclosure][erc2771].

### 8. Availability, time, randomness, and lifecycle

**Review question.** Can a user still settle or exit when a component reverts, stalls, or goes offline?

- Unbounded loops, storage growth, and block gas exhaustion
- Dust or spam griefing and queue saturation
- Withdrawal and settlement blocking by a reverting participant
- Gas griefing and fixed-stipend assumptions
- Epoch, deadline, and timestamp boundary errors
- Block number or block-time assumptions across chains
- Weak entropy and biasable or predictable randomness
- Randomness callback, delivery, or request-link failures
- Commit–reveal withholding and last-revealer bias
- Permanently locked tokens or trapped native currency
- Pause, expiry, and emergency-exit deadlocks
- Keeper incentives or availability failures that halt progress
- Global revert or queue blockage caused by a single failed position
- Expiry or lifecycle transition leaves debt, collateral, or claims unsettled
- Protocol exit relies on an unavailable operator, liquidity source, or gas assumption

References. [Solidity security guidance][sol], [OWASP SCWE][scwe], [Cyfrin audit checklist][cyfrin].

## Oracles, lending, vaults, and protocol incentives

### 9. Oracles, prices, and external data

**Review question.** Is every price appropriate for the action even under thin liquidity, stale data, or infrastructure failure?

- Spot-price manipulation
- TWAP manipulation and unsuitable observation windows
- Thin-market and concentrated-liquidity reference pricing
- Stale prices, liveness failures, and dropped updates
- Invalid, zero, negative, or out-of-range observations
- Decimal, quote-direction, denomination, or timestamp mismatch
- Wrong feed address, asset pair, chain, or source mapping
- Oracle reporter compromise, quorum capture, and source correlation
- Broken fallback, circuit breaker, or deviation-threshold handling
- Sequencer downtime and missing post-recovery grace periods
- LP-token, wrapped-token, share-price, or composite-rate misvaluation
- Stablecoin parity assumptions and oracle/market divergence
- Off-chain attestation spoofing, feed outages, and data provenance failures
- Price feed freezes at a configured floor while the market continues moving
- Valid market data becomes misleading under low liquidity or concentrated positions
- Feed confidence interval, deviation limits, or quote-asset quality is ignored
- Permissionless feed or collateral market registration admits counterfeit pricing sources
- Cross-chain price message does not bind source emitter, asset, or destination
- Accepted update rolls timestamp or sequence backward
- Block or transaction context allows inconsistent observations in one solvency decision
- Multiple oracle providers depend on the same RPC, venue, or upstream data source
- LP, receipt-token, or share-price oracle uses an unsafe derived exchange rate

References. [Chainlink feed selection][chainfeed], [Chainlink sequencer uptime][chainl2], [Berkeley DeFi incident study][sok], [OWASP SCWE][scwe], [Venus LUNA incident][luna], [LayerZero incident statement][kelp].

### 10. Lending, collateral, and liquidations

**Review question.** Do solvency constraints hold after every path that changes collateral, debt, or account health?

- Missing health check on a balance-changing path
- Collateral overvaluation and collateral eligibility bypass
- Borrow-cap, supply-cap, isolation, or debt-ceiling bypass
- Same-block collateral assumptions and temporary balance assumptions
- Interest-index and debt-share misaccounting
- Debt transfer, repayment, write-off, or reserve-accounting errors
- Liquidation bonus, close-factor, or priority errors
- Self-liquidation incentive abuse
- Dust debt and unliquidatable positions
- Bad-debt creation, incorrect socialization, and reserve shortfalls
- Utilization or interest-rate curve manipulation
- Liquidation cascades and insufficient liquidator liquidity
- Direct transfers bypass supply-cap accounting
- Empty lending market exchange-rate inflation combined with rounding
- Collateral treatment differs between borrow, withdraw, transfer, and liquidation routes
- Borrow-side caps use the wrong denominator, interest index, or market scope
- Self-liquidation, zero-value positions, or repay-before-liquidate changes payout eligibility
- Auction reserve-price, minimum-bid, or bidder availability assumptions fail
- Debt-settlement priority or reserve depletion transfers losses to unrelated lenders
- Market onboarding starts with unsafe collateral factors, liquidity, or caps
- Interest rate or collateral checks use balances vulnerable to temporary external changes

References. [Aave risk parameters][aave], [Euler incident analysis][euler], [Berkeley DeFi incident study][sok], [Venus governance patch][venus], [Sonne incident analysis][sonne].

### 11. Vaults, strategies, and yield aggregators

**Review question.** Do shares represent realizable asset value through deposits, losses, migrations, and withdrawals?

- First-depositor or empty-vault inflation
- Donation-driven conversion-rate distortion
- Zero-share minting and minimum-deposit handling
- ERC-4626 preview, conversion, and settlement inconsistency
- Share-price manipulation when vault shares are collateral
- Harvest timing, accounting, or fee front-running
- Stale strategy valuation and unrealized gains treated as withdrawable assets
- Incorrect allocation of losses, yield, and performance fees
- Withdrawal queue manipulation and illiquid strategy exposure
- Strategy migration loss, double-counting, or stranded assets
- Overbroad strategy allowances and dependency freezing
- Recursive vault exposure and double-counted underlying assets
- Residual protocol-owned liquidity breaks zero-supply or bootstrap assumptions
- Donations alter apparent total assets without equivalent shares or internal reserves
- Deposit, redeem, and strategy accounting use incompatible definitions of available assets
- Strategy report updates change a collateral valuation before profits or losses are realizable
- Withdrawal authorization uses stale queued shares or stale debt indices
- Owner or governance wrapper introduces a control path absent from the base vault
- Protocol-backed or protocol-owned pool math becomes unstable at depleted balances

References. [OpenZeppelin ERC-4626 guidance][vault], [OWASP SCWE][scwe], [Cyfrin audit checklist][cyfrin], [Yearn yETH incident disclosure][yearn], [Term Finance recovery update][term].

### 12. Stable assets, synthetic collateral, and economic contagion

**Review question.** Can the system meet its obligations when prices diverge, reserves are illiquid, or redemption demand spikes?

- Collateral or stablecoin depeg
- Redemption run, redemption queue failure, and reserve illiquidity
- Unbacked minting and mint/redeem accounting asymmetry
- Peg support failure and reflexive collateral spirals
- Correlated collateral concentration and reserve custody risk
- Position netting and cross-margin contagion
- Insurance fund exhaustion and auto-deleveraging failures
- Delayed settlement, stale quotes, and stranded market exits
- One market’s liquidation or depeg contaminates collateral valuation in another
- Redemption promises conflict with actual collateral availability or withdrawal priority
- Receipts backed upstream are treated as independently collateralized downstream
- Protocol-owned liquidity losses propagate through a stable asset’s redemption model

References. [BIS stablecoin-run research][bis], [Chainlink feed selection][chainfeed], [Berkeley DeFi incident study][sok], [CoinDesk on the Kelp incident][coindesk].

### 13. Protocol rewards, staking, and epoch accounting

**Review question.** Can rewards be claimed only once under the intended eligibility, time commitment, and loss rules?

- Reward-per-share accumulator and checkpoint errors
- Reward double claims and incorrect distribution epochs
- Merkle leaf encoding, replay, and claim bitmap mistakes
- Snapshot manipulation and temporary eligibility
- Emissions gaming and vote-escrow/gauge incentive capture
- Stake, unstake, cooldown, and vesting bypass
- Slashing and reward accounting mismatches
- Liquid-staking token depeg and withdrawal queue failure
- Current-cycle deposits or reward tokens counted toward a previous reward epoch
- Harvest callback captures rewards based on an inconsistent stake checkpoint
- Permissionless reward-market registration permits fabricated accounting inputs
- Reward distributor trusts a pool, staking receipt, or Merkle root outside its intended domain

References. [OWASP SCWE][scwe], [Cyfrin audit checklist][cyfrin], [Ethereum pooled staking guidance][stake], [PEAKDEFI in DefiLlama][peak], [Penpie postmortem][penpie].

### 14. Governance, incentives, and protocol composition

**Review question.** Do authority, incentives, and financial invariants survive temporary capital, unexpected integrations, and adverse market conditions?

- Borrowed or flash-loan-funded voting power
- Voting snapshot and checkpoint manipulation
- Quorum capture and low-participation takeover
- Vote buying, delegated-vote capture, and governance coercion
- Proposal payload substitution and execution mismatch
- Timelock bypass and emergency powers abuse
- Treasury or upgrade authority capture
- Governance veto, cancellation, or executor denial of service
- Permissionless composition and unexpected callback or dependency behavior
- Recursive leverage and collateral rehypothecation
- Shared oracle, bridge, asset, or strategy contagion
- Flash-loan and flash-swap capital amplification
- Proposal description obscures changes to administrative ownership or upgrade rights
- Proposal execution trusts mutable code or an unpinned implementation
- Sunset governance is cheaply captured while legacy contracts retain authority
- Underlying protocol is sound but custom governance or executor wrapper changes trust assumptions
- Cross-chain governance message omits the original governor or chain identity
- Delegation, cancellation, or execution rules disagree across voting modules
- Long-duration accumulation and temporary capital exceed different governance assumptions

References. [Beanstalk incident statement][bean], [Berkeley DeFi incident study][sok], [OWASP Smart Contract Top 10][sctop], [Unlock governance record][unlock], [BarnBridge in DefiLlama][barn].

## Bridges and chain execution

### 15. Bridges and cross-chain messages

**Review question.** Can each destination action be traced to exactly one authorized and sufficiently finalized source action?

- Forged messages or invalid proof acceptance
- Incorrect default root, proof verification, or proof domain
- Cross-chain replay and missing message deduplication
- Source chain, source application, or destination authentication failure
- Validator, guardian, relayer, or verification quorum compromise
- Solvency break between collateral locked and representations minted
- Missing or inconsistent burn, release, mint, or escrow accounting
- Premature acceptance before source finality and reorganization handling
- Message ordering, nonce, retry, and duplicate delivery errors
- Failed-message handling, gas provisioning, and blocking queues
- Token mapping, chain ID, decimal, and wrapper collisions
- Rate-limit, withdrawal-cap, emergency-pause, and route-control weaknesses
- Liquidity bridge settlement, relayer reimbursement, and destination liquidity failure
- Proof accepts an out-of-range leaf index or fails to bind the leaf to tree size
- Proof verifier trusts caller-supplied tree metadata or an incompatible proof format
- Destination checks asset label without authenticating the backing channel
- Application uses a single external verification service for mint or release authority
- Independent-looking bridge verifiers share a correlated upstream RPC dependency
- Message-version or upgrade differences create a stale verification path
- Remote sender verification differs between value transfer and configuration messages
- Destination mint succeeds while source action or acknowledgement fails
- Bridge worker accepts remote requests before peer authorization is complete
- Native bridge client or validator library memory-safety flaw violates bridge trust boundaries

References. [Cross-chain bridge security survey][bridge], [Coinbase Nomad incident analysis][nomad], [OWASP SCWE][scwe], [Hyperbridge postmortem][hyperbridge], [Common Prefix on Secret Network][secretbridge], [Chainflip postmortem][chainflip].

### 16. Consensus, rollups, sequencers, and proof systems

**Review question.** Can users obtain transaction inclusion, verify state, and exit if the responsible operators fail or collude?

- Majority or validator-quorum attacks
- Chain reorganization, finality reversal, and double spending
- Sequencer censorship, selective inclusion, and downtime
- Proposer failure and stalled state updates
- Forced-inclusion or escape-hatch failure
- Data availability failure or withholding
- Fraud-proof bypass and challenge-window errors
- Validity proof or verifier soundness failures
- Underconstrained ZK circuits and missing public-input binding
- Trusted-setup, proof configuration, or circuit upgrade risks where applicable
- Emergency-upgrade control and inadequate exit windows
- Settlement-layer reorganization and chain-specific timing assumptions
- State restoration or checkpoint recovery diverges across protocol dependencies
- Native asset transfer persists a credit before committing the matching debit
- Bridge or lender extrapolates one chain’s finality or execution rules to another

References. [ETHBEAT rollup risk analysis][l2], [Cross-chain bridge security survey][bridge], [Chainlink sequencer uptime][chainl2], [MultiversX postmortem][multiversx].

### 17. Selected non-EVM review areas

**Review question.** Have the chain’s own ownership, identity, invocation, and upgrade rules been included in the threat model?

- Solana signer, account owner, account type, and executable-program validation
- Solana account substitution, duplicate mutable accounts, and account aliasing
- Solana program-derived address seed, bump, and authority binding
- Solana arbitrary cross-program invocation and incorrect CPI program identity
- Solana account initialization, reinitialization, closure, and stale account data
- Solana Token-2022 extensions, transfer hooks, and authority compatibility
- Move/Sui resource or capability leakage and incorrect object ownership assumptions
- Move/Sui shared-object authorization, package upgrades, and asset type identity
- CosmWasm submessage/reply correlation and callback-state handling
- CosmWasm contract migration/admin and IBC channel, acknowledgement, or timeout handling
- Chain-specific system account or signature-verification program is not authenticated
- Non-EVM bridge confuses token symbol or denom with the actual origin channel
- Runtime or precompile reports failure without reverting native asset changes
- Cross-program call reports success from an unverified token program
- Mutable shared object or resource capability improperly grants protocol authority

References. [Solana security documentation][solana], [Sui security overview][sui], [CosmWasm documentation][cw], [Cross-chain bridge security survey][bridge], [Common Prefix on Secret Network][secretbridge], [MultiversX postmortem][multiversx].

## Project website, API, and upstream services

### 18. RPC, indexers, keepers, relayers, and automation

**Review question.** Can a compromised or stale service cause the UI or automation to approve a transaction, valuation, or state transition it shouldn’t?

- Malicious or compromised RPC responses
- Reorganization-unaware event ingestion
- Duplicate events, missing events, and failed reconciliation
- Unsafe off-chain interpretation of logs or transaction success
- Unauthenticated or untrusted relayer requests and provenance
- Relayer nonce, fee, replay, and queue management errors
- Unauthenticated webhook or forged keeper trigger
- Keeper downtime, censorship, incentive failure, or single-provider dependence
- Missing transaction idempotency, confirmation, and failure recovery
- Quorum of RPC sources is susceptible to a shared operator or deployment compromise
- Privileged automation trusts a read endpoint without checking finality or provenance
- Off-chain job accepts project action requests without binding role, operation, and destination
- Unsigned or replayable internal data triggers treasury, oracle, or execution updates
- API-supplied instructions exceed the signing or relayer service’s allowed on-chain authority

References. [OWASP Web3 attack vectors][web3], [OWASP API Security Top 10][owaspapi], [Ethereum MEV documentation][mev], [LayerZero incident statement][kelp].

### 19. Project web applications, APIs, cloud, and credentials

**Review question.** Can the application, its API, or its cloud environment substitute trusted data or actions?

- Cross-site scripting, including stored, reflected, and DOM-based XSS
- Cross-site request forgery, clickjacking, and unsafe cross-window messaging
- SQL, NoSQL, command, and template injection
- Broken object, property, and function authorization, including IDOR/BOLA
- Broken authentication, session hijacking, and OAuth callback flaws
- Server-side request forgery and unsafe API consumption
- Misconfigured CORS, content security policies, and security headers
- File handling, path traversal, and unsafe deserialization
- HTTP request smuggling, cache poisoning, and host-header trust errors
- Open redirect and exposure of sensitive data or secrets
- API resource-exhaustion and automated abuse of business flows
- Cloud IAM misconfiguration, public storage, and exposed admin or origin services
- Insecure webhooks, GraphQL authorization failures, and unintended API exposure
- Privileged keys or service credentials leak through source, frontend bundles, source maps, logs, or artifacts
- An exposed API credential has deployment, write, attest, or policy-management privileges
- BOLA or mass assignment reaches the project’s own signed or state-changing operation
- Server-side request forgery crosses the trust boundary into internal services or workload identity
- Broken object or function authorization permits unauthorized administrative configuration
- Privileged webhooks are unsigned, replayable, or inadequately scoped
- Public test, debug, or staging service can act on production state
- Compromised admin session can alter oracle feeds, deployments, or protocol control settings
- An API key treated as authentication supplies broader authority than the role warrants

References. [OWASP Web Top 10][owaspweb], [OWASP API Security Top 10][owaspapi], [MITRE CWE catalog][cwe], [OWASP Secrets Management][secrets], [Microsoft on BadgerDAO][badger].

### 20. Project frontend, DNS, CDN, and release integrity

**Review question.** Does the user receive the reviewed application and the exact wallet transaction it represents?

- DNS hijacking and domain registrar takeover
- Subdomain takeover and lookalike domains
- TLS, hosting, routing, and CDN account compromise
- Malicious script injection through CDN, analytics, tags, or widgets
- Package maintainer takeover and malicious package updates
- Dependency confusion and typosquatting
- Compromised source control, build pipeline, or CI/CD credentials
- Tampered build artifacts and release provenance failure
- Unpinned runtime dependencies and mutable hosted assets
- PWA or service-worker persistence and stale compromised caches
- Untrusted frontend configuration and contract address substitution
- Registrar or DNS changes let attackers replace the genuine protocol site
- Compromised website publishes false contract addresses, network configuration, or governance payloads
- Compromised CDN or hosting token grants script modification privileges
- Privileged backend consumes data or code from a mutable, unauthenticated release channel

References. [OWASP Web3 attack vectors][web3], [OWASP Web Top 10][owaspweb], [Ledger Connect Kit incident report][ledger], [Microsoft on BadgerDAO][badger], [Blockaid on DeFi frontend compromises][blockaid].

## Incident evidence

| Published incident or disclosure | Protocol-level issue | Evidence |
|---|---|---|
| BadgerDAO, 2021 | A compromised Cloudflare API credential enabled injection into the project’s actual website. The resulting approvals affected users. This is a project frontend integrity case. | [Microsoft analysis][badger] |
| Compound/TUSD, 2021 | Legacy and current token addresses represented the same underlying asset, defeating the market’s distinction between backing and recoverable stray tokens. Public disclosure of a discovered weakness. | [OpenZeppelin retrospective][tusd] |
| C.R.E.A.M. Finance, 2021 | The collateral oracle relied on a derived vault-share price tied to a manipulable liquidity pool. Flash borrowing supplied capital. | [C.R.E.A.M. postmortem][cream] |
| Beanstalk, 2022 | Temporary capital carried effective governance authority. Flash borrowing enabled the governance takeover. | [Beanstalk statement][bean] |
| Venus LUNA market, 2022 | The feed stopped at a price floor while market prices continued to fall, leaving the protocol with an inaccurate collateral valuation. | [Venus incident update][luna] |
| Mango Markets, 2022 | The CFTC complaint describes manipulation on markets that supplied the oracle’s price inputs. The lending system treated the resulting valuations as collateral. | [CFTC complaint][mango] |
| Nomad, 2022 | An initialized default root was accepted in message verification, breaking bridge authorization. | [Coinbase incident analysis][nomad] |
| Euler, 2023 | A reserve donation could change account collateral without the health check other paths performed. | [Euler statement][eulerfoundation], [Omniscia analysis][euler] |
| Vyper compiler advisory, 2023 | Some compiler versions assigned named reentrancy locks incorrectly, removing protection across functions under the advisory’s conditions. | [Vyper advisory][vyper] |
| ERC-2771 with Multicall, 2023 | Contract composition made the identity supplied by a trusted forwarder unsafe during certain multicalls. Public disclosure of a discovered weakness. | [OpenZeppelin disclosure][erc2771] |
| Sonne Finance, 2024 | Empty-market conditions and precision loss broke fair redemption accounting in a lending market. | [CertiK analysis][sonne] |
| Penpie, 2024 | Reward harvest and deposit logic could interact through a callback, allowing fabricated market inputs to corrupt staking reward accounting. | [Penpie postmortem][penpie] |
| Resupply, 2025 | The lending pair used an inflated underlying vault-share value in its exchange-rate calculation. | [The Block coverage of BlockSec’s analysis][resupply] |
| Yearn yETH, 2025 | Solver domain and convergence failures, inconsistent invariant updates, and a reachable bootstrap path led to extreme LP share inflation. | [Yearn disclosure][yearn] |
| Venus THE market, March 2026 | Direct token transfers escaped the lending market’s supply-cap checks while changing the exchange rate used for valuation. | [Venus governance patch][venus] |
| Hyperbridge, April 2026 | A bridge verifier accepted a proof it should have rejected because of incomplete bounds checks. Hyperbridge reports deploying a permanent patch. | [Hyperbridge postmortem][hyperbridge] |
| Kelp rsETH, April 2026 | LayerZero reported that the RPC infrastructure its verifier relied on was compromised and that the deployment had only one verification service, allowing false bridge state to pass through. | [LayerZero account][kelp], [CoinDesk coverage][coindesk] |
| Secret Network’s CW20–ICS20 adapter, June 2026 | The adapter authenticated an asset by its denomination without correctly binding it to its backing IBC channel. | [Common Prefix analysis][secretbridge], [The Block coverage][secretnews] |
| BarnBridge, July 2026 | Captured legacy governance retained the ability to replace a protocol provider contract after the project shut down. | [DefiLlama protocol record][barn] |
| Term Finance, August 2026 | Governance surrounding affected vaults was compromised. The public recovery notice confirms the governance impact, while reporting attributes the scope to a custom wrapper. | [Term recovery update][term], [The Block coverage][termnews] |
| MultiversX, September 2026 | A native multi-asset transfer and its failure handler failed to reverse a partial balance update. The chain team reports fixing both VM defects. | [MultiversX postmortem][multiversx] |
| Chainflip, November 2026 | A validator networking library vulnerability crossed the boundary from an external peer to bridge infrastructure. Chainflip’s follow-up and Rekt describe the resulting compromise of threshold signing. | [Chainflip follow-up][chainflip], [Rekt coverage][chainfliprekt] |
| Unlock Protocol, December 2026 | A recorded governance proposal transferred upgrade authority according to DefiLlama’s account. The DAO record confirms execution of the proposal. | [DAO proposal index][unlock], [DefiLlama incident entry][llama] |
| Hydration Lending, December 2026 | DefiLlama attributes the incident to EVM runtime caller impersonation that bypassed oracle authorization. Independent news coverage confirms the incident and reports a runtime patch. | [DefiLlama incident entry][llama], [The Defiant coverage][hydration], [patch reporting][hydrationpatch] |
| PEAKDEFI, December 2026 | Tracker-reported reward flaw in which prior-cycle commissions included newly issued referral tokens. Flash borrowing supplied temporary capital. | [DefiLlama protocol record][peak] |

### Recent reports with limited public detail

- **Sovryn, October–November 2026.** The project confirms that lending and margin were affected and explicitly withholds technical details in the report reviewed. That evidence confirms an incident without establishing a mechanism. [Sovryn report][sovryn]
- **Moola Market, December 2026.** The tracker records a precautionary pause and investigation. Its entry does not establish an unauthorized transfer, loss, or vulnerability. [DefiLlama incident entry][llama]

## What makes a website or API issue a protocol finding

| Observation | Impact to establish |
|---|---|
| API key in JavaScript, a repository, or a source map | Whether it is a public client identifier or an actual credential, what identity it represents, and which read, write, deploy, or administrative capabilities it grants. |
| Unauthorized read or write through a project API | Which resources and operations are exposed, who should control them, and whether the service can alter protocol configuration, publish oracle data, submit transactions, or invoke a trusted signer. |
| Project domain, CDN, or deployment compromise | Whether the genuine project service was altered and whether the consequences were limited to site integrity or reached a privileged protocol action. |
| RPC or indexer integrity issue | Whether a trusted protocol component acts on the result, whether data provenance and finality are verified, and which state or value can change. |
| Contract allowance exposure | Whether a weakness in the protocol’s own authorized contract can spend allowances outside the intended rules, and which protocol-approved actions are affected. |

References. [OWASP API Security Top 10][owaspapi], [OWASP Secrets Management][secrets], [Microsoft analysis of BadgerDAO][badger], [LayerZero incident statement][kelp], [Blockaid on DeFi frontend compromises][blockaid].

## Research sources and coverage

The incident pass compared [DefiLlama Hacks][llama] and [Rekt][rekt] with [The Block][termnews], [The Defiant][hydration], [CoinDesk][coindesk], and project or researcher disclosures. Direct project statements and postmortems take precedence for technical claims. A project statement can establish an incident without disclosing or establishing its root cause. Where a claim rests on a tracker or third-party account, the case says so.

The taxonomy uses [OWASP’s smart-contract weakness catalog][scwe], [OWASP’s verification standard][scsvs], the [Cyfrin audit checklist][cyfrin], and [Berkeley’s DeFi incident study][sok] as baselines, complemented by chain and protocol-specific references in each family. [OWASP’s general web catalog][owaspweb] and [API catalog][owaspapi] cover deployment-specific web details. A review inventory is open-ended because undisclosed issues and new protocol designs are outside published evidence.

[scwe]: https://scs.owasp.org/SCWE/
[scsvs]: https://scs.owasp.org/SCSVS/
[sol]: https://docs.soliditylang.org/en/latest/security-considerations.html
[llama]: https://defillama.com/hacks
[vyper]: https://github.com/vyperlang/vyper/security/advisories/GHSA-5824-cm3x-3c38
[penpie]: https://blog.penpiexyz.io/penpie-post-mortem-report-1ac9863b663a
[multiversx]: https://cdn.multiversx.com/webflow/MultiversX_Post-Mortem_Incident_Report_v1.21.pdf
[solbugs]: https://docs.soliditylang.org/en/latest/bugs.html
[hydrationpatch]: https://cointime.cloud/en/news/57832.html
[upgrade]: https://docs.openzeppelin.com/upgrades-plugins/writing-upgradeable
[cyfrin]: https://github.com/Cyfrin/audit-checklist
[term]: https://www.term.finance/post/term-vault-recovery-distribution-update
[unlock]: https://governance.unlock-protocol.com/proposals
[bal]: https://medium.com/balancer-protocol/nov-3-exploit-post-mortem-51dcbeb6b020
[yearn]: https://github.com/yearn/yearn-security/blob/master/disclosures/2025-12-01.md
[sonne]: https://www.certik.com/blog/sonne-finance-incident-analysis
[weird]: https://github.com/d-xo/weird-erc20
[tusd]: https://www.openzeppelin.com/news/compound-tusd-integration-issue-retrospective
[eip712]: https://eips.ethereum.org/EIPS/eip-712
[erc2771]: https://www.openzeppelin.com/news/arbitrary-address-spoofing-vulnerability-erc2771context-multicall-public-disclosure
[chainfeed]: https://docs.chain.link/data-feeds/selecting-data-feeds
[chainl2]: https://docs.chain.link/data-feeds/l2-sequencer-feeds
[sok]: https://rdi.berkeley.edu/defi-attacks/
[luna]: https://community.venus.io/t/venus-protocol-luna-incident-update-2/2654
[kelp]: https://layerzero.network/blog/kelpdao-incident-statement
[aave]: https://aave.com/docs/reference/parameters
[euler]: https://medium.com/@omniscia.io/euler-finance-incident-post-mortem-1ce077c28454
[venus]: https://community.venus.io/t/multi-chain-patch-fix-for-the-market-donation-attack/5718
[vault]: https://docs.openzeppelin.com/contracts/5.x/erc4626
[bis]: https://www.bis.org/publications/working-paper-1164-public-information-and-stablecoin-runs
[coindesk]: https://www.coindesk.com/tech/2026/04/19/2026-s-biggest-crypto-exploit-kelp-dao-hit-for-usd292-million-with-wrapped-ether-stranded-across-20-chains
[stake]: https://ethereum.org/staking/pools/
[peak]: https://investors.defillama.com/protocol/peakdefi
[bean]: https://bean.money/blog/beanstalk-governance-exploit
[sctop]: https://scs.owasp.org/sctop10/
[barn]: https://enterprise.defillama.com/protocol/barnbridge
[bridge]: https://arxiv.org/abs/2312.12573
[nomad]: https://www.coinbase.com/blog/nomad-bridge-incident-analysis
[hyperbridge]: https://blog.hyperbridge.network/april-13-post-mortem/
[secretbridge]: https://www.commonprefix.com/blog/secret-network-exploit
[chainflip]: https://chainflip.io/blog/incident-report-vault-exploit-21-november-2026-part-2
[l2]: https://ethbeat.org/layer2s/risk
[solana]: https://solana.com/developers/docs/tools/security
[sui]: https://www.sui.io/security
[cw]: https://cosmwasm.github.io/
[web3]: https://scs.owasp.org/sctop10/Web3-Attack-Vectors-Top15/
[owaspapi]: https://api-security.owasp.org/editions/2023/en/0x11-t10/
[mev]: https://ethereum.org/en/developers/docs/mev/
[owaspweb]: https://top10.owasp.org/2025/
[cwe]: https://cwe.mitre.org/
[secrets]: https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html
[badger]: https://www.microsoft.com/en-us/security/blog/2022/02/16/ice-phishing-on-the-blockchain/
[ledger]: https://www.ledger.com/blog/security-incident-report
[blockaid]: https://ba-website.payloadcms.app/blog/frontend-hijacking-and-the-web2-attack-surface-threatening-web3-protocols
[eulerfoundation]: https://forum.euler.finance/t/special-announcement/900
[secretnews]: https://www.theblock.co/news/ecosystems/2026-06-20-secret-networks-axelar-bridge-drained-for-4-67-million-in-infinite-mint-exploit-that-went-unnoticed-for-seven-days-405459
[termnews]: https://www.theblock.co/news/defi/2026-08-23-defi-lending-protocol-term-finance-loses-an-estimated-8-5-million-to-governance-exploit-412543
[chainfliprekt]: https://rekt.news/chainflip-rekt
[hydration]: https://thedefiant.io/news/hacks/hydration-reports-2-23-million-outflow-after-exploit
[sovryn]: https://forum.sovryn.com/t/sovryn-incident-report-31-october-1-november-2026/3609
[cream]: https://medium.com/cream-finance/post-mortem-exploit-oct-27-507b12bb6f8e
[mango]: https://www.cftc.gov/media/8046/enfeisenbergcomplaint010923/download
[resupply]: https://www.theblock.co/news/ecosystems/2025-06-26-resupply-exploited-blocksec-359764
[rekt]: https://rekt.news/leaderboard
