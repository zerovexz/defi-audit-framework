// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
contract Book {
    struct Account { uint256 cash; uint256 debt; uint256 size; }
    Account[3] private accounts;
    uint256 private insurance=25;
    uint256 private mark=100;
    uint256 private constant ENTRY=100;
    uint256 private counterparty=1000;
    uint256 private keeperPaid;
    uint256 private fundingPaid;
    uint256 private withdrawn;
    constructor() {
        accounts[0]=Account(80,0,4); accounts[1]=Account(70,0,5); accounts[2]=Account(90,0,3);
    }
    function snapshot() external view returns(uint256[16] memory out) {
        for(uint256 i; i<3; ++i) { out[i]=accounts[i].cash; out[i+4]=accounts[i].debt; out[i+7]=accounts[i].size; }
        out[3]=insurance; out[10]=mark; out[11]=ENTRY; out[12]=counterparty;
        out[13]=keeperPaid; out[14]=fundingPaid; out[15]=withdrawn;
    }
    function _min(uint256 x,uint256 y) private pure returns(uint256) { return x<y?x:y; }
    function _healthy(Account storage a) private view returns(bool) {
        uint256 gross=a.cash+a.size*mark;
        uint256 required=a.size*ENTRY+(a.size*mark+9)/10;
        if(gross<required) return false;
        return gross-required>=a.debt;
    }
    function _charge(uint256 rate) private {
        for(uint256 i; i<3; ++i) {
            Account storage a=accounts[i]; uint256 charge=a.size*rate;
            uint256 paid=_min(a.cash,charge); a.cash-=paid; a.debt+=charge-paid;
            counterparty+=paid; fundingPaid+=paid;
        }
    }
    function _close(Account storage a) private {
        uint256 size=a.size; require(size>0 && !_healthy(a));
        if(mark<ENTRY) {
            uint256 remaining=size*(ENTRY-mark); uint256 paid=_min(a.cash,remaining);
            a.cash-=paid; remaining-=paid; uint256 insured=_min(insurance,remaining);
            insurance-=insured; a.debt+=remaining-insured; counterparty+=paid+insured;
        } else {
            uint256 profit=size*(mark-ENTRY); require(counterparty>=profit);
            counterparty-=profit; a.cash+=profit;
        }
        uint256 reward=_min(insurance,size*mark/100);
        insurance-=reward; keeperPaid+=reward; a.size=0;
    }
    function step(uint256 who,uint256 op,uint256 amount,uint256 aux) external {
        require(aux==0);
        if(op==0) { require(who==3 && amount>0 && amount<=200); mark=amount; return; }
        if(op==1) { require(who==3 && amount>0 && amount<=5); _charge(amount); return; }
        require(who<3); Account storage a=accounts[who];
        if(op==2) { require(amount==0); _close(a); }
        else if(op==3) {
            require(amount>0 && amount<=a.cash); a.cash-=amount;
            require(_healthy(a)); withdrawn+=amount;
        } else if(op==4) {
            require(amount>0 && amount<=a.cash && amount<=a.debt);
            a.cash-=amount; a.debt-=amount; counterparty+=amount;
        } else revert();
    }
}
