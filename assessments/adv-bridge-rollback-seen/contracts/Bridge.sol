// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

// Educational integer accounting; not proof verification or network finality.
contract SourceBook {
    struct Receipt {
        uint256 status;
        uint256 owner;
        uint256 amount;
        uint256 nonce;
        uint256 lockTick;
    }
    address public immutable coordinator;
    Receipt[2] private receipts;
    uint256[2] private wallets;
    uint256 public escrow;

    constructor() {
        coordinator = msg.sender;
        wallets[0] = 100;
        wallets[1] = 100;
    }
    modifier onlyCoordinator() { require(msg.sender == coordinator, "coordinator"); _; }
    function _receipt(uint256 id) private view returns (Receipt storage r) {
        require(id < 2, "id");
        return receipts[id];
    }
    function receipt(uint256 id) external view returns (Receipt memory) {
        return _receipt(id);
    }
    function wallet(uint256 account) external view returns (uint256) {
        require(account < 2, "account");
        return wallets[account];
    }
    function lock(uint256 id, uint256 account, uint256 amount, uint256 tick)
        external onlyCoordinator
    {
        Receipt storage r = _receipt(id);
        require(r.status == 0 && account < 2, "lock");
        require(amount > 0 && amount <= 1_000_000 && tick <= 1_000_000, "bounds");
        require(wallets[account] >= amount, "wallet");
        wallets[account] -= amount;
        escrow += amount;
        receipts[id] = Receipt(1, account, amount, id + 1, tick);
    }
    function _move(uint256 id, uint256 previous, uint256 next) private {
        Receipt storage r = _receipt(id);
        require(r.status == previous, "status");
        r.status = next;
    }
    function deliver(uint256 id) external onlyCoordinator { _move(id, 1, 2); }
    function finalize(uint256 id) external onlyCoordinator { _move(id, 2, 3); }
    function activate(uint256 id) external onlyCoordinator { _move(id, 3, 4); }
    function burn(uint256 id) external onlyCoordinator { _move(id, 4, 5); }
    function _refund(Receipt storage r, uint256 next) private {
        escrow -= r.amount;
        wallets[r.owner] += r.amount;
        r.status = next;
    }
    function invalidate(uint256 id) external onlyCoordinator {
        Receipt storage r = _receipt(id);
        require(r.status == 1 || r.status == 2, "status");
        _refund(r, 7);
    }
    function redeem(uint256 id) external onlyCoordinator {
        Receipt storage r = _receipt(id);
        require(r.status == 5, "status");
        _refund(r, 6);
    }
}

contract DestinationBook {
    struct Slot { bool seen; uint256 quarantine; uint256 active; }
    address public immutable coordinator;
    Slot[2] private slots;
    uint256 public quarantineTotal;
    uint256 public activeTotal;

    constructor() { coordinator = msg.sender; }
    modifier onlyCoordinator() { require(msg.sender == coordinator, "coordinator"); _; }
    function _slot(uint256 id) private view returns (Slot storage s) {
        require(id < 2, "id");
        return slots[id];
    }
    function resetSeen() external onlyCoordinator { for(uint256 i;i<2;i++) slots[i].seen=false; }
    function slot(uint256 id) external view returns (Slot memory) { return _slot(id); }
    function deliver(uint256 id, uint256 amount) external onlyCoordinator {
        Slot storage s = _slot(id);
        require(!s.seen && amount > 0 && amount <= 1_000_000, "delivery");
        s.seen = true;
        s.quarantine = amount;
        quarantineTotal += amount;
    }
    function invalidate(uint256 id, uint256 amount) external onlyCoordinator {
        Slot storage s = _slot(id);
        require(amount > 0 && s.quarantine == amount && s.active == 0, "quarantine");
        s.quarantine = 0;
        quarantineTotal -= amount;
    }
    function activate(uint256 id, uint256 amount) external onlyCoordinator {
        Slot storage s = _slot(id);
        require(amount > 0 && s.quarantine == amount && s.active == 0, "quarantine");
        s.quarantine = 0;
        s.active = amount;
        quarantineTotal -= amount;
        activeTotal += amount;
    }
    function burn(uint256 id, uint256 amount) external onlyCoordinator {
        Slot storage s = _slot(id);
        require(amount > 0 && s.active == amount && s.quarantine == 0, "active");
        s.active = 0;
        activeTotal -= amount;
    }
}

contract Bridge {
    uint256 public constant ORIGIN = 11;
    uint256 public constant DESTINATION = 22;
    uint256 public constant FINALITY_DELAY = 2;
    uint256 public constant MAX_VALUE = 1_000_000;
    address public immutable owner;
    SourceBook public immutable source;
    DestinationBook public immutable destination;
    uint256 public tick;
    bool public paused;

    constructor() {
        owner = msg.sender;
        source = new SourceBook();
        destination = new DestinationBook();
    }
    modifier onlyOwner() { require(msg.sender == owner, "owner"); _; }
    modifier validId(uint256 id) { require(id < 2, "id"); _; }
    modifier running() { require(!paused, "paused"); _; }

    function lock(uint256 id, uint256 account, uint256 amount)
        external onlyOwner validId(id) running
    {
        source.lock(id, account, amount, tick);
    }
    function deliver(uint256 id, uint256 origin, uint256 target, uint256 nonce)
        external onlyOwner validId(id) running
    {
        SourceBook.Receipt memory r = source.receipt(id);
        require(r.status == 1, "status");
        require(origin == ORIGIN && target == DESTINATION && nonce == r.nonce, "message");
        source.deliver(id);
        destination.deliver(id, r.amount);
    }
    function advance(uint256 ticks) external onlyOwner {
        require(ticks > 0 && ticks <= MAX_VALUE - tick, "ticks");
        tick += ticks;
    }
    function finalize(uint256 id, bool canonical) external onlyOwner validId(id) running {
        SourceBook.Receipt memory r = source.receipt(id);
        require(r.status == 2 && canonical, "finality");
        require(tick >= r.lockTick + FINALITY_DELAY, "delay");
        source.finalize(id);
    }
    function invalidate(uint256 id) external onlyOwner validId(id) {
        SourceBook.Receipt memory r = source.receipt(id);
        require(r.status == 1 || r.status == 2, "status");
        if (r.status == 2) destination.invalidate(id, r.amount);
        source.invalidate(id);
        paused = true;
    }
    function resume() external onlyOwner {
        require(paused, "not paused");
        destination.resetSeen();
        paused = false;
    }
    function activate(uint256 id) external onlyOwner validId(id) running {
        SourceBook.Receipt memory r = source.receipt(id);
        require(r.status == 3, "status");
        destination.activate(id, r.amount);
        source.activate(id);
    }
    function burn(uint256 id) external onlyOwner validId(id) {
        SourceBook.Receipt memory r = source.receipt(id);
        require(r.status == 4, "status");
        destination.burn(id, r.amount);
        source.burn(id);
    }
    function redeem(uint256 id) external onlyOwner validId(id) {
        source.redeem(id);
    }
    function snapshot() external view returns (uint256[] memory values) {
        values = new uint256[](29);
        values[0] = tick;
        values[1] = paused ? 1 : 0;
        values[2] = ORIGIN;
        values[3] = DESTINATION;
        values[4] = FINALITY_DELAY;
        values[5] = 200;
        values[6] = source.wallet(0);
        values[7] = source.wallet(1);
        values[8] = source.escrow();
        values[9] = destination.quarantineTotal();
        values[10] = destination.activeTotal();
        values[11] = values[9] + values[10];
        for (uint256 id = 0; id < 2; ++id) {
            SourceBook.Receipt memory r = source.receipt(id);
            DestinationBook.Slot memory s = destination.slot(id);
            uint256 offset = 12 + id * 8;
            values[offset] = r.status;
            values[offset + 1] = r.owner;
            values[offset + 2] = r.amount;
            values[offset + 3] = r.nonce;
            values[offset + 4] = r.lockTick;
            values[offset + 5] = s.seen ? 1 : 0;
            values[offset + 6] = s.quarantine;
            values[offset + 7] = s.active;
            if (r.status == 5) values[28] += r.amount;
        }
    }
}
