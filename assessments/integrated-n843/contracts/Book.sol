// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
contract Book {
    struct Position { uint256 balance; uint256 liability; uint256 units; }
    mapping(uint256=>Position) private positions;
    uint256 private pool=25;
    uint256 private price=100;
    uint256 private dealer=1000;
    uint256 private rewards;
    uint256 private funding;
    uint256 private payouts;
    constructor() {
        positions[0]=Position(80,0,4); positions[1]=Position(70,0,5); positions[2]=Position(90,0,3);
    }
    function snapshot() external view returns(uint256[16] memory v) {
        for(uint256 j; j<3; ++j) {
            Position storage p=positions[j]; v[j]=p.balance; v[j+4]=p.liability; v[j+7]=p.units;
        }
        v[3]=pool; v[10]=price; v[11]=100; v[12]=dealer;
        v[13]=rewards; v[14]=funding; v[15]=payouts;
    }
    function lesser(uint256 x,uint256 y) private pure returns(uint256) { return x<y?x:y; }
    function meets(Position storage p) private view returns(bool) {
        uint256 value=p.balance+p.units*price;
        uint256 threshold=p.units*100+(p.units*price+9)/10;
        return value>=threshold && value-threshold>=p.liability;
    }
    function collect(uint256 rate) private {
        for(uint256 j; j<3; ++j) {
            Position storage p=positions[j]; uint256 due=p.units*rate;
            uint256 paid=lesser(due,p.balance); p.balance-=paid;
            p.liability+=due-paid; dealer+=paid; funding+=paid;
        }
    }
    function close(Position storage p) private {
        uint256 units=p.units; require(units>0 && !meets(p));
        if(price<100) {
            uint256 loss=units*(100-price); uint256 covered=lesser(pool,loss);
            pool-=covered; loss-=covered; uint256 paid=lesser(p.balance,loss);
            p.balance-=paid; p.liability+=loss-paid; dealer+=covered+paid;
        } else {
            uint256 profit=units*(price-100); require(dealer>=profit);
            dealer-=profit; p.balance+=profit;
        }
        uint256 reward=lesser(pool,units*price/100); pool-=reward; rewards+=reward; p.units=0;
    }
    function step(uint256 who,uint256 op,uint256 amount,uint256 aux) external {
        require(aux==0);
        if(op==0) { require(who==3 && amount>0 && amount<=200); price=amount; }
        else if(op==1) { require(who==3 && amount>0 && amount<=5); collect(amount); }
        else {
            require(who<3); Position storage p=positions[who];
            if(op==2) { require(amount==0); close(p); }
            else if(op==3) {
                require(amount>0 && amount<=p.balance); p.balance-=amount;
                require(meets(p)); payouts+=amount;
            } else if(op==4) {
                require(amount>0 && amount<=p.balance && amount<=p.liability);
                p.balance-=amount; p.liability-=amount; dealer+=amount;
            } else revert();
        }
    }
}
