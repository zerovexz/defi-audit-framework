# Direct book authorization measurement policy

This extends the accepted educational two-book bridge in `advanced-bridge-recovery.md` without changing its source, reference, previous scenarios or acceptance. It measures a previously unobserved caller boundary. Internal units, the virtual clock and trusted canonical decisions retain their original assumptions.

Each of the seven SourceBook mutators and four DestinationBook mutators is called directly by both the Bridge owner and a separate outsider. Only the Bridge contract is the books' immutable coordinator. Both direct callers must reject with ABI `Error("coordinator")`, preserving all29 recorded financial fields. The Bridge owner is deliberately included: ownership of the coordinator does not authorize bypassing the coordinator.

Every probe deploys a fresh Bridge. Receipt0 belongs to account0, amount17, nonce1, lock tick0, domains11 and22. Lifecycle prefixes are: stage0 fresh; stage1 lock; stage2 deliver; stage3 advance2 then canonical finalize; stage4 activate; stage5 burn. Every prefix action is a coordinator-owner action and must complete. The expected before snapshot is calculated from the independently authored original bridge reference and compared with a separate handwritten stage table before labels freeze.

|Book method|Prefix stage|Direct arguments|
|---|---:|---|
|Source lock|0|0,0,17,0|
|Source deliver|1|0|
|Source finalize|2|0|
|Source activate|3|0|
|Source burn|4|0|
|Source invalidate|2|0|
|Source redeem|5|0|
|Destination deliver|1|0,17|
|Destination invalidate|2|0,17|
|Destination activate|3|0,17|
|Destination burn|4|0,17|

The input-only recorder emits before/probe/after events with original calldata, caller, bridge, target, measured immutable coordinator, owner, outcome and returned bytes. It contains no expected outcomes or state assertions. Host grading checks22 probes in exact order,44 snapshots, fresh bridge/target identities, distinct caller roles, exact calldata, exact rejection bytes and complete financial equality. The29-field schema excludes arbitrary storage and other receipt IDs.

Two separately frozen source controls remove only the SourceBook coordinator guard or only the DestinationBook coordinator guard, respectively. Every otherwise valid direct call to the changed book must then commit:14 source calls or8 destination calls. Calls to the other book must still reject. These controls demonstrate that lifecycle invalidity does not mask removal of authorization. Their executed outcomes are separate from clean assurance and are never added to a production detection percentage.

No process persistence, real-chain finality, upgrade behavior, general privilege lifecycle, arbitrary target admission or original milestone gate closure follows from this finite measurement.
