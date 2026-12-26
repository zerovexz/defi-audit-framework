// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

contract Cohort {
    int256 private constant INPUT_LIMIT = 1e9;
    int256 private constant STATE_LIMIT = 1e30;

    error InvalidInput();
    error InvalidAction();
    error StateLimit();
    error ConservationFailure();

    struct Account {
        bool initialized;
        int256 cash;
        int256[2] quantity;
        int256[2] entry;
        int256 fundingPaid;
        int256 residualDebt;
        int256 withdrawnCash;
    }

    Account[2] private accounts;
    int256[2] private initialDeposits;
    int256[2][2] private configured;
    int256 private immutable initialInsurance;
    int256 private immutable initialTotal;
    int256 private insuranceCash;
    int256 private keeperCash;
    int256 private fundingCounterpartyCash;
    int256 private realizedCounterpartyCash;

    constructor(
        uint256[2] memory deposits,
        uint256 insurance,
        int256[2][2] memory configuredQuantities
    ) {
        initialInsurance = _unsignedInput(insurance);
        insuranceCash = initialInsurance;
        for (uint256 a; a < 2; ++a) {
            initialDeposits[a] = _unsignedInput(deposits[a]);
            accounts[a].cash = initialDeposits[a];
            for (uint256 i; i < 2; ++i) {
                _signedInput(configuredQuantities[a][i]);
                configured[a][i] = configuredQuantities[a][i];
            }
        }
        initialTotal = initialDeposits[0] + initialDeposits[1]
            + initialInsurance;
        _check();
    }

    function initialize(uint256 account, uint256[2] calldata marks) external {
        _index(account);
        int256[2] memory prices = _marks(marks);
        Account storage a = accounts[account];
        if (a.initialized || a.residualDebt != 0 || a.cash <= 0) {
            revert InvalidAction();
        }
        a.initialized = true;
        for (uint256 i; i < 2; ++i) {
            a.quantity[i] = configured[account][i];
            a.entry[i] = prices[i];
        }
        _check();
    }

    function fund(int256[2] calldata rates, uint256[2] calldata marks) external {
        _marks(marks);
        for (uint256 i; i < 2; ++i) _signedInput(rates[i]);
        for (uint256 n; n < 2; ++n) {
            Account storage a = accounts[n];
            int256 paid;
            for (uint256 i; i < 2; ++i) {
                paid += a.quantity[i] * rates[i];
            }
            a.cash -= paid;
            a.fundingPaid += paid;
            fundingCounterpartyCash += paid;
        }
        _check();
    }

    function withdraw(
        uint256 account,
        uint256 amount,
        uint256[2] calldata marks
    ) external {
        _index(account);
        int256[2] memory prices = _marks(marks);
        int256 value = _unsignedInput(amount);
        Account storage a = accounts[account];
        int256[9] memory metrics = _metrics(a, prices);
        if (value == 0 || a.cash < value || metrics[3] - value < metrics[7]) {
            revert InvalidAction();
        }
        a.cash -= value;
        a.withdrawnCash += value;
        _check();
    }

    function liquidate(
        uint256 account,
        uint256 instrument,
        uint256[2] calldata marks
    ) external {
        _index(account);
        _index(instrument);
        int256[2] memory prices = _marks(marks);
        Account storage a = accounts[account];
        int256 quantity = a.quantity[instrument];
        int256[9] memory metrics = _metrics(a, prices);
        if (quantity == 0 || metrics[8] == 1) revert InvalidAction();
        int256 realized = quantity * (prices[instrument] - a.entry[instrument]);
        int256 cost = (_abs(quantity) * prices[instrument] + 99) / 100;
        a.cash += realized;
        realizedCounterpartyCash -= realized;
        a.quantity[instrument] = 0;
        a.cash -= cost;
        keeperCash += cost;
        if (a.cash < 0) {
            int256 payment = -a.cash;
            if (payment > insuranceCash) payment = insuranceCash;
            insuranceCash -= payment;
            a.cash += payment;
            if (a.cash < 0) {
                a.residualDebt += -a.cash;
                a.cash = 0;
            }
        }
        _check();
    }

    function state() public view returns (int256[] memory out) {
        out = new int256[](30);
        out[0] = initialDeposits[0];
        out[1] = initialDeposits[1];
        out[2] = initialInsurance;
        out[3] = configured[0][0];
        out[4] = configured[0][1];
        out[5] = configured[1][0];
        out[6] = configured[1][1];
        out[7] = insuranceCash;
        out[8] = keeperCash;
        out[9] = fundingCounterpartyCash;
        out[10] = realizedCounterpartyCash;
        out[11] = initialTotal;
        for (uint256 n; n < 2; ++n) {
            Account storage a = accounts[n];
            uint256 b = 12 + 9 * n;
            out[b] = a.initialized ? int256(1) : int256(0);
            out[b + 1] = a.cash;
            out[b + 2] = a.quantity[0];
            out[b + 3] = a.quantity[1];
            out[b + 4] = a.entry[0];
            out[b + 5] = a.entry[1];
            out[b + 6] = a.fundingPaid;
            out[b + 7] = a.residualDebt;
            out[b + 8] = a.withdrawnCash;
        }
    }

    function snapshot(uint256[2] calldata marks)
        external view returns (int256[] memory out)
    {
        int256[2] memory prices = _marks(marks);
        int256[] memory stored = state();
        out = new int256[](51);
        for (uint256 i; i < 30; ++i) out[i] = stored[i];
        out[30] = prices[0];
        out[31] = prices[1];
        for (uint256 n; n < 2; ++n) {
            int256[9] memory metrics = _metrics(accounts[n], prices);
            for (uint256 i; i < 9; ++i) out[32 + 9 * n + i] = metrics[i];
        }
        out[50] = audit();
    }

    function audit() public view returns (int256 total) {
        total = insuranceCash + keeperCash + fundingCounterpartyCash
            + realizedCounterpartyCash;
        for (uint256 n; n < 2; ++n) {
            Account storage a = accounts[n];
            total += a.cash + a.withdrawnCash - a.residualDebt;
        }
    }

    function _metrics(Account storage a, int256[2] memory prices)
        private view returns (int256[9] memory result)
    {
        result[0] = a.quantity[0] * (prices[0] - a.entry[0]);
        result[1] = a.quantity[1] * (prices[1] - a.entry[1]);
        result[2] = result[0] + result[1];
        result[3] = a.cash + result[2];
        result[4] = _abs(a.quantity[0]) * prices[0];
        result[5] = _abs(a.quantity[1]) * prices[1];
        result[6] = _abs(a.quantity[0] * prices[0] + a.quantity[1] * prices[1]);
        result[7] = (result[6] + 9) / 10;
        result[8] = result[3] >= result[7] ? int256(1) : int256(0);
    }

    function _check() private view {
        int256[] memory stored = state();
        for (uint256 i; i < stored.length; ++i) {
            if (stored[i] < -STATE_LIMIT || stored[i] > STATE_LIMIT) {
                revert StateLimit();
            }
        }
        if (audit() != initialTotal) revert ConservationFailure();
    }

    function _index(uint256 value) private pure {
        if (value >= 2) revert InvalidInput();
    }

    function _signedInput(int256 value) private pure {
        if (value < -INPUT_LIMIT || value > INPUT_LIMIT) revert InvalidInput();
    }

    function _unsignedInput(uint256 value) private pure returns (int256) {
        if (value > uint256(INPUT_LIMIT)) revert InvalidInput();
        return int256(value);
    }

    function _marks(uint256[2] calldata marks)
        private pure returns (int256[2] memory prices)
    {
        for (uint256 i; i < 2; ++i) {
            if (marks[i] == 0) revert InvalidInput();
            prices[i] = _unsignedInput(marks[i]);
        }
    }

    function _abs(int256 value) private pure returns (int256) {
        return value < 0 ? -value : value;
    }
}
