// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
contract Book {
    struct Slice { uint256 end; uint256 band; uint256 net; uint256 output; uint256 fee; uint256 side; }
    uint256 private p=4;
    uint256 private L=1800;
    uint256[2] private pool;
    uint256[2] private wallet;
    uint256[2] private fees;
    uint256[3][2] private owed;
    uint256[2] private payouts;
    constructor() { pool=[uint256(3000),30000]; wallet=[uint256(10000),100000]; }
    function snapshot() external view returns(uint256[16] memory s) {
        s[0]=p; s[1]=L;
        for(uint256 a=0;a<2;a++) {
            s[2+a]=pool[a]; s[4+a]=wallet[a]; s[6+a]=fees[a]; s[14+a]=payouts[a];
            for(uint256 i=0;i<3;i++) s[8+2*i+a]=owed[a][i];
        }
    }
    function step(uint256 who,uint256 op,uint256 amount,uint256 aux) external {
        if(op==0) {
            require(who==3 && amount>=2 && amount<=9 && amount!=p && aux>0 && aux<=100000);
            uint256 spent;
            while(p!=amount) { Slice memory h=_next(amount); spent+=h.net+h.fee; _hop(h); }
            require(spent<=aux); L=p<4?1200:p<6?1800:900;
        } else if(op==1) {
            require(who<3 && aux<2 && amount>0);
            require(owed[aux][who]>=amount && fees[aux]>=amount);
            owed[aux][who]-=amount; fees[aux]-=amount; payouts[aux]+=amount;
        } else { revert(); }
    }
    function _next(uint256 target) private view returns(Slice memory h) {
        bool up=target>p; h.side=up?1:0;
        h.band=up?(p<4?0:p<6?1:2):(p>6?2:p>4?1:0);
        uint256 edge=up?(h.band==0?4:h.band==1?6:9):(h.band==0?2:h.band==1?4:6);
        h.end=up?(target<edge?target:edge):(target>edge?target:edge);
        uint256 n=(h.band==0?1200:h.band==1?1800:900)*(up?h.end-p:p-h.end);
        uint256 d=p*h.end; h.net=up?n:(n+d-1)/d;
        h.output=up?n/d:n; h.fee=(h.net+99)/100;
    }
    function _hop(Slice memory h) private {
        uint256 a=h.side; uint256 gross=h.net+h.fee;
        require(wallet[a]>=gross && pool[1-a]>=h.output);
        wallet[a]-=gross; wallet[1-a]+=h.output;
        pool[a]+=h.net; pool[1-a]-=h.output; fees[a]+=h.fee;
        _apportion(h.band,a,h.fee); p=h.end;
    }
    function _apportion(uint256 b,uint256 a,uint256 fee) private {
        uint256[3] memory part;
        if(b==0) { part[1]=fee/4; part[0]=fee-part[1]; }
        else if(b==1) { part[1]=fee/2; part[2]=fee/3; part[0]=fee-part[1]-part[2]; }
        else { part[2]=fee*2/3; part[1]=fee-part[2]; }
        for(uint256 i=0;i<3;i++) owed[a][i]+=part[i];
    }
}
