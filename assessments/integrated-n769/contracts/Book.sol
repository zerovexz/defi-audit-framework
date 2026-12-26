// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
contract Book {
    uint256[3] private cash;
    uint256[3] private owed;
    uint256[3] private qty;
    uint256 private insurance = 25;
    uint256 private mark = 100;
    uint256 private counterparty = 1000;
    uint256 private keeperPaid;
    uint256 private fundingPaid;
    uint256 private withdrawn;
    constructor() { cash = [uint256(80),70,90]; qty = [uint256(4),5,3]; }
    function snapshot() external view returns (uint256[16] memory a) {
        for (uint256 i; i < 3; ++i) { a[i]=cash[i]; a[4+i]=owed[i]; a[7+i]=qty[i]; }
        a[3]=insurance; a[10]=mark; a[11]=100; a[12]=counterparty;
        a[13]=keeperPaid; a[14]=fundingPaid; a[15]=withdrawn;
    }
    function min(uint256 a,uint256 b) private pure returns(uint256) { return a < b ? a : b; }
    function healthy(uint256 i) private view returns(bool) {
        uint256 assets=cash[i]+qty[i]*mark;
        uint256 floor=qty[i]*100+(qty[i]*mark+9)/10;
        return assets>=floor && assets-floor>=owed[i];
    }
    function step(uint256 who,uint256 op,uint256 amount,uint256 aux) external {
        require(aux==0 && op<=4);
        if (op==0 || op==1) {
            require(who==3 && amount>0);
            if (op==0) { require(amount<=200); mark=amount; }
            else {
                require(amount<=5);
                for (uint256 i; i<3; ++i) {
                    uint256 charge=qty[i]*amount; uint256 paid=min(cash[i],charge);
                    cash[i]-=paid; owed[i]+=charge-paid; counterparty+=paid; fundingPaid+=paid;
                }
            }
            return;
        }
        require(who<3);
        if (op==2) { require(amount==0); liquidate(who); return; }
        require(amount>0 && amount<=cash[who]);
        if (op==3) { cash[who]-=amount; require(healthy(who)); withdrawn+=amount; }
        else { require(amount<=owed[who]); cash[who]-=amount; owed[who]-=amount; counterparty+=amount; }
    }
    function liquidate(uint256 i) private {
        uint256 old=qty[i]; require(old>0 && !healthy(i));
        if (mark<100) {
            uint256 loss=old*(100-mark); uint256 own=min(cash[i],loss);
            cash[i]-=own; uint256 covered=min(insurance,loss-own);
            insurance-=covered; counterparty+=own+covered; owed[i]+=loss-own-covered;
        } else {
            uint256 gain=old*(mark-100); require(counterparty>=gain);
            counterparty-=gain; cash[i]+=gain;
        }
        uint256 tip=min(insurance,old*mark/100);
        insurance-=tip; cash[i]+=tip; qty[i]=0;
    }
}
