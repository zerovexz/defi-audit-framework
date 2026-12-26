// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
contract Book {
    uint256[3][3] private rows;
    uint256[7] private totals;
    constructor() {
        rows[0]=[uint256(80),70,90]; rows[2]=[uint256(4),5,3];
        totals=[uint256(100),100,25,1000,0,0,0];
    }
    function snapshot() external view returns(uint256[16] memory v) {
        for(uint256 i; i<3; ++i) { v[i]=rows[0][i]; v[4+i]=rows[1][i]; v[7+i]=rows[2][i]; }
        v[3]=totals[2]; v[10]=totals[0]; v[11]=totals[1]; v[12]=totals[3];
        v[13]=totals[4]; v[14]=totals[5]; v[15]=totals[6];
    }
    function _min(uint256 x,uint256 y) private pure returns(uint256) { return x<y?x:y; }
    function _solvent(uint256 i) private view returns(bool) {
        uint256 size=rows[2][i]; uint256 gross=rows[0][i]+size*totals[0];
        uint256 required=size*totals[1]+(size*totals[0]+9)/10;
        return gross>=required && gross-required>=rows[1][i];
    }
    function _fund(uint256 rate) private {
        for(uint256 i; i<3; ++i) {
            uint256 charge=rows[2][i]*rate; uint256 paid=_min(rows[0][i],charge);
            rows[0][i]-=paid; rows[1][i]=charge-paid;
            totals[3]+=paid; totals[5]+=paid;
        }
    }
    function _close(uint256 i) private {
        uint256 size=rows[2][i]; require(size>0 && !_solvent(i));
        if(totals[0]<totals[1]) {
            uint256 loss=size*(totals[1]-totals[0]); uint256 paid=_min(rows[0][i],loss);
            rows[0][i]-=paid; loss-=paid; uint256 covered=_min(totals[2],loss);
            totals[2]-=covered; totals[3]+=paid+covered; rows[1][i]+=loss-covered;
        } else {
            uint256 profit=size*(totals[0]-totals[1]); require(totals[3]>=profit);
            totals[3]-=profit; rows[0][i]+=profit;
        }
        uint256 reward=_min(totals[2],size*totals[0]/100);
        totals[2]-=reward; totals[4]+=reward; rows[2][i]=0;
    }
    function step(uint256 who,uint256 op,uint256 amount,uint256 aux) external {
        require(aux==0);
        if(op==0) { require(who==3 && amount>0 && amount<=200); totals[0]=amount; }
        else if(op==1) { require(who==3 && amount>0 && amount<=5); _fund(amount); }
        else {
            require(who<3);
            if(op==2) { require(amount==0); _close(who); }
            else if(op==3) {
                require(amount>0 && amount<=rows[0][who]); rows[0][who]-=amount;
                require(_solvent(who)); totals[6]+=amount;
            } else if(op==4) {
                require(amount>0 && amount<=rows[0][who] && amount<=rows[1][who]);
                rows[0][who]-=amount; rows[1][who]-=amount; totals[3]+=amount;
            } else revert();
        }
    }
}
