// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
contract Book {
    uint256[16] private state;
    constructor() { state=[uint256(4),1800,3000,30000,10000,100000,0,0,0,0,0,0,0,0,0,0]; }
    function snapshot() external view returns(uint256[16] memory) { return state; }
    function step(uint256 who,uint256 op,uint256 amount,uint256 aux) external {
        uint256[16] memory a=state;
        if(op==0) {
            require(who==3 && amount>=2 && amount<=9 && amount!=a[0]);
            require(aux>0 && aux<=100000); _walk(a,amount,aux);
        } else if(op==1) {
            require(who<3 && aux<2 && amount>0);
            uint256 k=8+2*who+aux;
            require(a[k]>=amount && a[6+aux]>=amount);
            a[k]-=amount; a[6+aux]-=amount; a[14+aux]+=amount;
        } else { revert(); }
        state=a;
    }
    function _walk(uint256[16] memory a,uint256 target,uint256 cap) private pure {
        uint256 p=a[0]; bool rising=target>p; uint256 side=rising?1:0; uint256 spent;
        while(p!=target) {
            uint256[4] memory z=_part(p,target);
            uint256 gross=z[1]+z[3]; spent+=gross;
            require(a[4+side]>=gross && a[2+(1-side)]>=z[2]);
            a[4+side]-=gross; a[4+(1-side)]+=z[2];
            a[2+side]+=z[1]; a[2+(1-side)]-=z[2]; a[6+side]+=z[3];
            _distribute(a,z[3],side); p=z[0];
        }
        require(spent<=cap); a[0]=target; a[1]=target<4?1200:target<6?1800:900;
    }
    function _part(uint256 p,uint256 target) private pure returns(uint256[4] memory z) {
        bool up=target>p;
        uint256 b=up?(p<4?0:p<6?1:2):(p>6?2:p>4?1:0);
        uint256 edge=up?(b==0?4:b==1?6:9):(b==0?2:b==1?4:6);
        z[0]=up?(target<edge?target:edge):(target>edge?target:edge);
        uint256 n=(b==0?1200:b==1?1800:900)*(up?z[0]-p:p-z[0]);
        uint256 d=p*z[0]; z[1]=up?n:(n+d-1)/d;
        z[2]=up?n/d:n; z[3]=(z[1]+99)/100;
    }
    function _distribute(uint256[16] memory a,uint256 fee,uint256 side) private pure {
        uint256 b=a[0]<4?0:a[0]<6?1:2;
        uint256 first; uint256 second; uint256 third;
        if(b==0) { first=fee*900/1200; second=fee-first; }
        else if(b==1) { first=fee*300/1800; second=fee*900/1800; third=fee-first-second; }
        else { second=fee*300/900; third=fee-second; }
        a[8+side]+=first; a[10+side]+=second; a[12+side]+=third;
    }
}
