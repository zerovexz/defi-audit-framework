// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
contract Book {
    struct Leg { uint256 end; uint256 band; uint256 net; uint256 output; uint256 fee; }
    uint256[16] private v;
    constructor() { v=[uint256(4),1800,3000,30000,10000,100000,0,0,0,0,0,0,0,0,0,0]; }
    function snapshot() external view returns(uint256[16] memory) { return v; }
    function step(uint256 who,uint256 op,uint256 amount,uint256 aux) external {
        if(op==0) { require(who==3); _travel(amount,aux); }
        else if(op==1) { _claim(who,amount,aux); }
        else { revert(); }
    }
    function _claim(uint256 who,uint256 amount,uint256 asset) private {
        require(who<3 && asset<2 && amount>0);
        uint256 k=8+2*who+asset;
        require(v[k]>=amount && v[6+asset]>=amount);
        v[k]-=amount; v[6+asset]-=amount; v[14+asset]+=amount;
    }
    function _travel(uint256 target,uint256 cap) private {
        require(target>=2 && target<=9 && target!=v[0] && cap>=1 && cap<=100000);
        uint256 p=v[0]; bool up=target>p; uint256 asset=up?1:0; uint256 spent;
        while(p!=target) {
            Leg memory g=_leg(p,target); uint256 gross=g.net+g.fee;
            spent+=gross; require(spent<=cap);
            require(v[4+asset]>=gross && v[2+(1-asset)]>=g.output);
            v[4+asset]-=gross; v[4+(1-asset)]+=g.output;
            v[2+asset]+=g.net; v[2+(1-asset)]-=g.output; v[6+asset]+=g.fee;
            _credit(g.band,asset,g.fee); p=g.end;
        }
        v[0]=target; v[1]=target<4?1200:target<6?1800:900;
    }
    function _leg(uint256 p,uint256 target) private pure returns(Leg memory g) {
        bool up=target>p;
        g.band=up?(p<4?0:p<6?1:2):(p>6?2:p>4?1:0);
        uint256 edge=up?(g.band==0?4:g.band==1?6:9):(g.band==0?2:g.band==1?4:6);
        g.end=up?(target<edge?target:edge):(target>edge?target:edge);
        uint256 n=_liquidity(g.band)*(up?g.end-p:p-g.end); uint256 d=p*g.end;
        g.net=up?n:(n+d-1)/d; g.output=up?n/d:n; g.fee=(g.net+99)/100;
    }
    function _liquidity(uint256 b) private pure returns(uint256) { return b==0?1200:b==1?1800:900; }
    function _weight(uint256 b,uint256 i) private pure returns(uint256) {
        if(b==0) return i==0?900:i==1?300:0;
        if(b==1) return i==0?300:i==1?900:600;
        return i==0?0:i==1?300:600;
    }
    function _credit(uint256 b,uint256 asset,uint256 fee) private {
        uint256 last=b==0?1:2; uint256 allocated;
        for(uint256 i=0;i<3;i++) {
            uint256 w=_weight(b,i); if(w==0) continue;
            uint256 part=i==last?fee-allocated:fee*w/_liquidity(b);
            v[8+2*i+asset]+=part; allocated+=part;
        }
    }
}
