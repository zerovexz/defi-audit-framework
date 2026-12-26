// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
contract Book {
    struct Hop { uint256 end; uint256 band; uint256 net; uint256 output; uint256 fee; uint256 side; }
    mapping(uint256=>uint256) private m;
    constructor() { m[0]=4; m[1]=1800; m[2]=3000; m[3]=30000; m[4]=10000; m[5]=100000; }
    function snapshot() external view returns(uint256[16] memory s) { for(uint256 i=0;i<16;i++) s[i]=m[i]; }
    function step(uint256 who,uint256 op,uint256 amount,uint256 aux) external {
        if(op==1) {
            require(who<3 && aux<2 && amount>0); uint256 k=8+2*who+aux;
            require(m[k]>=amount && m[6+aux]>=amount);
            m[k]-=amount; m[6+aux]-=amount; m[14+aux]+=amount; return;
        }
        require(op==0 && who==3 && amount>=2 && amount<=9 && amount!=m[0]);
        require(aux>0 && aux<=100000);
        while(m[0]!=amount) { Hop memory h=_quote(m[0],amount); _apply(h,aux); m[0]=h.end; }
        m[1]=amount<4?1200:amount<6?1800:900;
    }
    function _quote(uint256 p,uint256 target) private pure returns(Hop memory h) {
        bool up=target>p; h.side=up?1:0;
        h.band=up?(p<4?0:p<6?1:2):(p>6?2:p>4?1:0);
        uint256 stop=up?(h.band==0?4:h.band==1?6:9):(h.band==0?2:h.band==1?4:6);
        h.end=up?(target<stop?target:stop):(target>stop?target:stop);
        uint256 product=p*h.end;
        uint256 n=(h.band==0?1200:h.band==1?1800:900)*(up?h.end-p:p-h.end);
        h.net=up?n:(n+product-1)/product; h.output=up?n/product:n; h.fee=(h.net+99)/100;
    }
    function _apply(Hop memory h,uint256 cap) private {
        uint256 a=h.side; uint256 gross=h.net+h.fee;
        require(gross<=cap && m[4+a]>=gross && m[2+(1-a)]>=h.output);
        m[4+a]-=gross; m[4+(1-a)]+=h.output;
        m[2+a]+=h.net; m[2+(1-a)]-=h.output; m[6+a]+=h.fee;
        _fees(h.band,a,h.fee);
    }
    function _fees(uint256 b,uint256 a,uint256 fee) private {
        uint256[3] memory w;
        if(b==0) w=[uint256(900),300,0];
        else if(b==1) w=[uint256(300),900,600];
        else w=[uint256(0),300,600];
        uint256 total=b==0?1200:b==1?1800:900; uint256 left=fee; uint256 last=b==0?1:2;
        for(uint256 i=0;i<3;i++) {
            if(w[i]==0) continue;
            uint256 share=i==last?left:fee*w[i]/total;
            left-=share; m[8+2*i+a]+=share;
        }
    }
}
