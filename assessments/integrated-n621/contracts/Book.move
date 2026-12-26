module 0x42::range_book {
    use std::signer;
    use std::vector;
    struct Book has key { slots: vector<u256> }
    public entry fun initialize(owner: &signer) {
        let address = signer::address_of(owner);
        if (exists<Book>(address)) { abort 1 };
        move_to(owner, Book { slots: vector[4u256,1800,3000,30000,10000,100000,0,0,0,0,0,0,0,0,0,0] });
    }
    public fun snapshot(owner: address): vector<u256> acquires Book {
        let book = borrow_global<Book>(owner);
        book.slots
    }
    fun read(s: &vector<u256>, i: u64): u256 { *vector::borrow(s, i) }
    fun write(s: &mut vector<u256>, i: u64, value: u256) { *vector::borrow_mut(s, i) = value; }
    fun plus(s: &mut vector<u256>, i: u64, value: u256) {
        let old = read(s, i); write(s, i, old + value);
    }
    fun minus(s: &mut vector<u256>, i: u64, value: u256) {
        let old = read(s, i); if (old < value) { abort 2 }; write(s, i, old - value);
    }
    fun band(p: u256, up: bool): u64 {
        if (up) { if (p < 4) { 0 } else if (p < 6) { 1 } else { 2 } }
        else { if (p > 6) { 2 } else if (p > 4) { 1 } else { 0 } }
    }
    fun liquidity(b: u64): u256 { if (b == 0) { 1200 } else if (b == 1) { 1800 } else { 900 } }
    fun weight(b: u64, i: u64): u256 {
        if (b == 0) { if (i == 0) { 900 } else if (i == 1) { 300 } else { 0 } }
        else if (b == 1) { if (i == 0) { 300 } else if (i == 1) { 900 } else { 600 } }
        else { if (i == 0) { 0 } else if (i == 1) { 300 } else { 600 } }
    }
    fun allocate(s: &mut vector<u256>, b: u64, side: u64, fee: u256) {
        let last = if (b == 0) { 1 } else { 2 };
        let used = 0; let i = 0;
        while (i < 3) {
            let w = weight(b, i);
            if (w > 0) {
                let share = if (i == last) { fee - used } else { fee * w / liquidity(b) };
                used = used + share; plus(s, 8 + 2 * i + side, share);
            };
            i = i + 1;
        };
    }
    public entry fun step(owner: address, who: u256, op: u256, amount: u256, aux: u256) acquires Book {
        let book = borrow_global_mut<Book>(owner);
        let s = &mut book.slots;
        if (op == 1) {
            if (who >= 3 || aux >= 2 || amount == 0) { abort 3 };
            let side = aux as u64;
            minus(s, 8 + 2 * (who as u64) + side, amount);
            minus(s, 6 + side, amount); plus(s, 14 + side, amount);
            return
        };
        if (op != 0 || who != 3 || amount < 2 || amount > 9) { abort 4 };
        if (aux == 0 || aux > 100000) { abort 5 };
        let p = read(s, 0); if (p == amount) { abort 6 };
        let up = amount > p;
        let side = if (up) { 1 } else { 0 };
        let spent = 0;
        while (p != amount) {
            let b = band(p, up);
            let edge = if (up) { if (b == 0) { 4 } else if (b == 1) { 6 } else { 9 } }
                       else { if (b == 0) { 2 } else if (b == 1) { 4 } else { 6 } };
            let next = if (up) { if (amount < edge) { amount } else { edge } }
                       else { if (amount > edge) { amount } else { edge } };
            let width = if (up) { next - p } else { p - next };
            let n = liquidity(b) * width;
            let d = p * next;
            let net = if (up) { n } else { (n + d - 1) / d };
            let output = if (up) { n / d } else { n };
            let fee = (net + 99) / 100;
            let gross = net + fee; spent = spent + gross;
            if (spent > aux) { abort 7 };
            minus(s, 4 + side, gross); plus(s, 4 + (1 - side), output);
            minus(s, 2 + (1 - side), output); plus(s, 2 + side, net);
            plus(s, 6 + side, fee); allocate(s, b, side, fee); p = next;
        };
        write(s, 0, amount); write(s, 1, liquidity(band(amount, true)));
    }
}
