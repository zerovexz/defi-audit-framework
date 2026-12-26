module 0x42::book {
    use std::vector;
    struct Book has store, drop { v: vector<u256> }
    public fun create(): Book {
        Book { v: vector[80u256,70,90,25,0,0,0,4,5,3,100,100,1000,0,0,0] }
    }
    fun get(b: &Book, i: u64): u256 { *vector::borrow(&b.v,i) }
    fun put(b: &mut Book, i: u64, x: u256) { *vector::borrow_mut(&mut b.v,i)=x; }
    fun add(b: &mut Book, i: u64, x: u256) { let old=get(b,i); put(b,i,old+x); }
    fun sub(b: &mut Book, i: u64, x: u256) { let old=get(b,i); put(b,i,old-x); }
    fun min(x: u256, y: u256): u256 { if(x<y) x else y }
    public fun snapshot(b: &Book): vector<u256> {
        let out=vector::empty<u256>(); let i=0u64;
        while(i<16) { vector::push_back(&mut out,get(b,i)); i=i+1; };
        out
    }
    fun healthy(b: &Book, i: u64): bool {
        let q=get(b,7+i); let assets=get(b,i)+q*get(b,10);
        let due=q*get(b,11)+(q*get(b,10)+9)/10;
        if(assets<due) false else assets-due>=get(b,4+i)
    }
    fun close(b: &mut Book, i: u64) {
        let q=get(b,7+i); let mark=get(b,10); let entry=get(b,11);
        assert!(q>0 && !healthy(b,i),1);
        if(mark<entry) {
            let loss=q*(entry-mark); let own=min(get(b,i),loss);
            sub(b,i,own); let remaining=loss-own; let covered=min(get(b,3),remaining);
            sub(b,3,covered); add(b,12,own+covered); add(b,4+i,remaining-covered);
        } else {
            let profit=q*(mark-entry); assert!(get(b,12)>=profit,2);
            sub(b,12,profit); add(b,i,profit);
        };
        let reward=min(get(b,3),q*mark/100);
        sub(b,3,reward); add(b,13,reward); put(b,7+i,0);
    }
    public fun step(b: &mut Book, who: u64, op: u8, amount: u256, aux: u256) {
        assert!(aux==0 && op<=4,3);
        if(op==0) {
            assert!(who==3 && amount>0 && amount<=200,4); put(b,10,amount); return
        };
        if(op==1) {
            assert!(who==3 && amount>0 && amount<=5,5);
            let i=0u64;
            while(i<3) {
                let charge=get(b,7+i)*amount; let paid=min(get(b,i),charge);
                sub(b,i,paid); add(b,4+i,charge-paid); add(b,12,paid); add(b,14,paid);
                i=i+1;
            };
            return
        };
        assert!(who<3,6);
        if(op==2) { assert!(amount==0,7); close(b,who); return };
        assert!(amount>0 && amount<=get(b,who),8);
        if(op==3) {
            sub(b,who,amount); assert!(healthy(b,who),9); add(b,15,amount);
        } else {
            assert!(amount<=get(b,4+who),10);
            sub(b,who,amount); sub(b,4+who,amount); add(b,12,amount);
        };
    }
}
