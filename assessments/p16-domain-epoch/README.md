# Typed authorization epoch rotation

Two deterministic fixture keys sign only local configuration changes through the isolated Forge harness. The typed domain uses the local chain and contract identity. Approved key rotation increments a signed message epoch and resets the nonce. The exact expected setting and authorization state are recorded before and after stale or unsupported inputs. This scope assumes a trusted rotation operator and covers a single local EOA signer scheme.
