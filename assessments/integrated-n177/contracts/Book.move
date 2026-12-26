module 0x42::book {
    use std::signer;
    use std::vector;
    struct Book has key { state: vector<u256> }
    public entry fun create(account: &signer) {
        move_to(account, Book { state: vector[2700u256,1350,2700,1350,5000,5000,600,300,300,300,0,0,0,0,0,0] });
    }
    public fun snapshot(owner: address): vector<u256> acquires Book {
        borrow_global<Book>(owner).state
    }
    fun need(ok: bool) { if (!ok) { abort 1 }; }
    fun get(s: &vector<u256>, i: u64): u256 { *vector::borrow(s,i) }
    fun put(s: &mut vector<u256>, i: u64, value: u256) { *vector::borrow_mut(s,i) = value; }
    fun add(s: &mut vector<u256>, i: u64, value: u256) {
        let old = get(s,i); put(s,i,old+value);
    }
    fun sub(s: &mut vector<u256>, i: u64, value: u256) {
        let old = get(s,i); need(old >= value); put(s,i,old-value);
    }
    fun ceil(a: u256, b: u256): u256 { (a+b-1)/b }
    fun root(target: u256, factor: u256, hi: u256): u256 {
        let lo = 0;
        while (lo < hi) {
            let mid = lo+(hi-lo)/2;
            if (mid*mid*factor >= target) { hi = mid; } else { lo = mid+1; };
        };
        lo
    }
    public entry fun step(owner: address, who: u256, op: u256, amount: u256, aux: u256) acquires Book {
        let s = snapshot(owner);
        if (op == 0 || op == 1) {
            need(who < 2 && aux == 0 && amount > 0);
            let wallet = (2*who) as u64;
            let share = (8+who) as u64;
            let supply = get(&s,8)+get(&s,9);
            if (op == 0) { need(amount <= 200); }
            else { need(amount <= get(&s,share) && amount < supply); };
            let dx = if (op == 0) { ceil(get(&s,6)*amount,supply) } else { get(&s,6)*amount/supply };
            let dy = if (op == 0) { ceil(get(&s,7)*amount,supply) } else { get(&s,7)*amount/supply };
            if (op == 0) {
                sub(&mut s,wallet,dx); sub(&mut s,wallet+1,dy);
                add(&mut s,6,dx); add(&mut s,7,dy); add(&mut s,share,amount);
            } else {
                sub(&mut s,share,amount); sub(&mut s,6,dx); sub(&mut s,7,dy);
                add(&mut s,wallet,dx); add(&mut s,wallet+1,dy);
            };
        } else if (op == 2) {
            need(who == 2 && aux < 2 && amount >= 2 && amount <= 400);
            let asset = aux as u64;
            let fee = ceil(amount,100);
            let net = amount-fee;
            let output = if (aux == 0) {
                let t = get(&s,6)+net;
                get(&s,7)*(t*t-get(&s,6)*get(&s,6))/(t*t)
            } else {
                get(&s,6)-root(get(&s,6)*get(&s,6)*get(&s,7),get(&s,7)+net,get(&s,6))
            };
            need(output > 0 && output < get(&s,7-asset));
            let part = fee*get(&s,8)/(get(&s,8)+get(&s,9));
            sub(&mut s,4+asset,amount); add(&mut s,5-asset,output);
            add(&mut s,6+asset,net); sub(&mut s,7-asset,output);
            add(&mut s,10+asset,part); add(&mut s,12+asset,fee-part); add(&mut s,14+asset,fee);
        } else if (op == 3) {
            need(who < 2 && aux < 2 && amount > 0);
            let asset = aux as u64;
            sub(&mut s,(10+2*who+aux) as u64,amount);
            sub(&mut s,14+asset,amount); add(&mut s,(2*who+aux) as u64,amount);
        } else { abort 2 };
        borrow_global_mut<Book>(owner).state = s;
    }
}
