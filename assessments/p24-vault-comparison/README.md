# ERC-4626 implementation comparison

The same local workflow measures preview boundaries, execution returns, underlying assets and outstanding shares across OpenZeppelin 5.4.0 and Solmate. OpenZeppelin uses a one-decimal share offset and its virtual terms. Solmate uses its inherited implementation and its own share scale. Observe each vault separately after an ordinary deposit and an 11-unit donation. Share counts differ by design. Receipt and share supply conservation are checked in their respective units.

OpenZeppelin source bytes come from the already pinned 5.4.0 distribution. The Solmate closure matches the exact four source files in the prior approved educational vault package. The package retains upstream notices. No upstream scripts are executed. This fixture uses ordinary local tokens and fixed in-transaction ordering.
