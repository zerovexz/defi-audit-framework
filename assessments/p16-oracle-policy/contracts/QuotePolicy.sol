// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

struct Quote {
    bytes32 base;
    bytes32 denomination;
    uint128 amount;
    uint8 decimals;
    uint64 recordedAt;
}

interface QuoteSource {
    function quote() external view returns (Quote memory);
}

contract QuotePolicy {
    error NoAdmissibleQuote();

    QuoteSource public immutable primary;
    QuoteSource public immutable fallbackSource;
    bytes32 public immutable base;
    bytes32 public immutable denomination;
    uint64 public immutable maxAge;

    constructor(QuoteSource primary_, QuoteSource fallback_, bytes32 base_, bytes32 denomination_, uint64 maxAge_) {
        require(address(primary_) != address(fallback_) && address(primary_) != address(0) && address(fallback_) != address(0));
        require(base_ != bytes32(0) && denomination_ != bytes32(0) && base_ != denomination_);
        (primary, fallbackSource, base, denomination, maxAge) = (primary_, fallback_, base_, denomination_, maxAge_);
    }

    function value(uint128 units, uint64 currentTick) external view returns (uint256 result, bool fallbackUsed) {
        (bool valid, uint256 primaryValue) = read(primary, units, currentTick);
        if (valid) return (primaryValue, false);
        (bool fallbackValid, uint256 fallbackValue) = read(fallbackSource, units, currentTick);
        if (!fallbackValid) revert NoAdmissibleQuote();
        return (fallbackValue, true);
    }

    function read(QuoteSource source, uint128 units, uint64 currentTick) private view returns (bool, uint256) {
        try source.quote() returns (Quote memory data) {
            if (data.base != base || data.denomination != denomination || data.amount == 0 || data.decimals > 12
                || data.recordedAt > currentTick || currentTick - data.recordedAt > maxAge) return (false, 0);
            return (true, uint256(units) * data.amount / (10 ** uint256(data.decimals)));
        } catch {
            return (false, 0);
        }
    }
}
