// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
contract Book {
    uint256 private price;
    uint256 private active;
    uint256[2] private reserves;
    uint256[2] private trader;
    uint256[2] private custody;
    uint256[2][3] private credit;
    uint256[2] private paid;
    constructor() { price=4; active=1800; reserves=[uint256(3000),30000]; trader=[uint256(10000),100000]; }
    function snapshot() external view returns (uint256[16] memory s) {
        s[0]=price; s[1]=active;
        for(uint256 a=0;a<2;a++) { s[2+a]=reserves[a]; s[4+a]=trader[a]; s[6+a]=custody[a]; s[14+a]=paid[a]; }
        for(uint256 i=0;i<3;i++) for(uint256 a=0;a<2;a++) s[8+2*i+a]=credit[i][a];
    }
    function step(uint256 who,uint256 op,uint256 amount,uint256 aux) external {
        if(op==1) {
            require(who<3 && aux<2 && amount>0);
            require(credit[who][aux]>=amount && custody[aux]>=amount);
            credit[who][aux]-=amount; custody[aux]-=amount; paid[aux]+=amount; return;
        }
        require(op==0 && who==3 && amount>=2 && amount<=9 && amount!=price);
        require(aux>=1 && aux<=100000);
        uint256 pos=price; uint256 cost; bool rising=amount>pos;
        while(pos!=amount) {
            uint256 b=_band(pos,rising); uint256 edge=_edge(b,rising);
            uint256 next=rising ? (amount<edge?amount:edge) : (amount>edge?amount:edge);
            cost+=_exchange(pos,next,b,rising); pos=next;
        }
        require(cost<=aux); price=amount; active=_liquidity(_band(amount,true));
    }
    function _band(uint256 p,bool up) private pure returns(uint256) {
        return up ? (p<4?0:p<6?1:2) : (p>6?2:p>4?1:0);
    }
    function _edge(uint256 b,bool up) private pure returns(uint256) {
        return up ? (b==0?4:b==1?6:9) : (b==0?2:b==1?4:6);
    }
    function _liquidity(uint256 b) private pure returns(uint256) { return b==0?1200:b==1?1800:900; }
    function _exchange(uint256 from,uint256 to,uint256 b,bool up) private returns(uint256 gross) {
        uint256[4] memory q;
        q[0]=_liquidity(b)*(up?to-from:from-to);
        q[1]=up?q[0]:(q[0]+from*to-1)/(from*to);
        q[2]=up?q[0]/(from*to):q[0]; q[3]=(q[1]+99)/100;
        uint256 side=up?1:0; gross=q[1]+q[3];
        require(trader[side]>=gross && reserves[1-side]>=q[2]);
        trader[side]-=gross; trader[1-side]+=q[2];
        reserves[side]+=q[1]; reserves[1-side]-=q[2]; custody[side]+=q[3];
        _allocate(b,side,q[3]);
    }
    function _allocate(uint256 b,uint256 side,uint256 fee) private {
        uint256[3] memory part;
        if(b==0) { part[0]=fee*3/4; part[1]=fee-part[0]; }
        else if(b==1) { part[0]=fee/6; part[1]=fee/2; part[2]=fee-part[0]-part[1]; }
        else { part[1]=fee/3; part[2]=fee-part[1]; }
        for(uint256 i=0;i<3;i++) credit[i][side]+=part[i];
    }
}
