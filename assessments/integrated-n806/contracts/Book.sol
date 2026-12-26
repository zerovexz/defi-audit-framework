// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
contract Book {
    uint256[16] private s;
    constructor() { s=[uint256(80),70,90,25,0,0,0,4,5,3,100,100,1000,0,0,0]; }
    function snapshot() external view returns(uint256[16] memory) { return s; }
    function solvent(uint256 i) private view returns(bool) {
        uint256 a=s[i]+s[7+i]*s[10];
        uint256 b=s[7+i]*s[11]+(s[7+i]*s[10]+9)/10;
        return a>=b && a-b>=s[4+i];
    }
    function step(uint256 who,uint256 op,uint256 amount,uint256 aux) external {
        require(aux==0 && op<=4);
        if (op==0) { require(who==3 && amount>=1 && amount<=200); s[10]=amount; return; }
        if (op==1) {
            require(who==3 && amount>=1 && amount<=5);
            for (uint256 j; j<3; ++j) {
                uint256 fee=s[7+j]*amount;
                uint256 paid=s[j]<fee?s[j]:fee;
                s[j]-=paid; s[4+j]+=fee-paid; s[12]+=paid; s[14]+=paid;
            }
            return;
        }
        require(who<3);
        if (op==2) {
            uint256 q=s[7+who]; require(amount==0 && q>0 && !solvent(who));
            if (s[10]<s[11]) {
                uint256 loss=q*(s[11]-s[10]);
                uint256 own=s[who]<loss?s[who]:loss;
                s[who]-=own; loss-=own;
                uint256 covered=s[3]<loss?s[3]:loss;
                s[3]-=covered; s[12]+=own+covered; s[4+who]+=loss-covered;
            } else {
                uint256 profit=q*(s[10]-s[11]); require(s[12]>=profit);
                s[12]-=profit; s[who]+=profit;
            }
            uint256 reward=q*s[10]/100; if (reward>s[3]) reward=s[3];
            s[3]-=reward; s[13]+=reward; s[7+who]=0;
            return;
        }
        require(amount>0 && amount<=s[who]);
        if (op==3) { s[who]-=amount; require(solvent(who)); s[15]+=amount; }
        else { require(amount<=s[4+who]); s[who]-=amount; s[4+who]-=amount; s[12]+=amount; }
    }
}
