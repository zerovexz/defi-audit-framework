// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
import "./Asset.sol";

contract StablePool {
    uint256 public constant AMPLIFICATION = 100;
    uint256 private constant ANN = 200;
    uint256 private constant LIMIT = 1_000_000_000;
    Asset[2] public assets;
    address[2] public providers;
    address public immutable trader;
    bool public initialized;
    uint256 public supply;
    uint256[2] public reserves;
    uint256[2] public fees;
    uint256[2] public shares;
    uint256[2][2] public credits;

    constructor(address x,address y,address a,address b,address t) {
        require(x!=address(0)&&y!=address(0)&&x!=y,"assets");
        require(a!=address(0)&&b!=address(0)&&t!=address(0)&&a!=b&&a!=t&&b!=t,"actors");
        assets=[Asset(x),Asset(y)];providers=[a,b];trader=t;
    }
    modifier ready() { require(initialized,"initialization"); _; }
    function provider() private view returns(uint256) {
        require(msg.sender==providers[0]||msg.sender==providers[1],"provider");
        return msg.sender==providers[0]?0:1;
    }
    function nonpositive(uint256 d,uint256 x,uint256 y) private pure returns(bool) {
        return d*d*d+4*x*y*(ANN-1)*d<=4*x*y*ANN*(x+y);
    }
    function invariant(uint256 x,uint256 y) private pure returns(uint256 d) {
        require(x>0&&y>0&&x<=LIMIT&&y<=LIMIT,"domain");
        uint256 lo;uint256 hi=x+y+1;uint256 iterations;
        while(hi-lo>1) {
            require(++iterations<=128,"iterations");
            uint256 mid=(lo+hi)/2;
            if(nonpositive(mid,x,y))lo=mid;else hi=mid;
        }
        require(nonpositive(lo,x,y)&&!nonpositive(lo+1,x,y),"invariant bracket");
        return lo;
    }
    function outputReserve(uint256 d,uint256 x,uint256 oldY) private pure returns(uint256) {
        require(x<=LIMIT&&nonpositive(d,x,oldY),"output bracket");
        uint256 lo=1;uint256 hi=oldY;uint256 iterations;
        while(lo<hi) {
            require(++iterations<=128,"iterations");
            uint256 mid=(lo+hi)/2;
            if(nonpositive(d,x,mid))hi=mid;else lo=mid+1;
        }
        require(nonpositive(d,x,lo)&&!nonpositive(d,x,lo-1),"output ceiling");
        return lo;
    }
    function pull(uint256 asset,uint256 amount) private {
        require(assets[asset].transferFrom(msg.sender,address(this),amount),"pull");
    }
    function pay(uint256 asset,uint256 amount) private {
        require(assets[asset].transfer(msg.sender,amount),"pay");
    }
    function bootstrap() external {
        require(msg.sender==providers[0]&&!initialized,"bootstrap");
        pull(0,6000);pull(1,6000);reserves=[uint256(6000),6000];
        supply=invariant(6000,6000);shares[0]=supply;initialized=true;
    }
    function join(uint256 amountX,uint256 amountY,uint256 minShares) external ready {
        uint256 who=provider();
        require(amountX<=LIMIT&&amountY<=LIMIT&&minShares<=LIMIT&&(amountX>0||amountY>0),"join input");
        uint256 d0=invariant(reserves[0],reserves[1]);
        uint256 d1=invariant(reserves[0]+amountX,reserves[1]+amountY);
        require(d1>d0,"growth");
        uint256 minted=supply*(d1-d0)/d0;
        require(minted>0&&minted>=minShares,"mint slippage");
        pull(0,amountX);pull(1,amountY);
        reserves[0]+=amountX;reserves[1]+=amountY;
        supply+=minted;shares[who]+=minted;
    }
    function swap(uint256 inputAsset,uint256 grossInput,uint256 minOutput) external ready {
        require(msg.sender==trader,"trader");
        require(inputAsset<2&&grossInput>0&&grossInput<=LIMIT&&minOutput<=LIMIT,"swap input");
        uint256 fee=(grossInput+99)/100;uint256 net=grossInput-fee;
        require(net>0,"zero net");
        uint256 outputAsset=1-inputAsset;
        uint256 d=invariant(reserves[0],reserves[1]);
        uint256 z=outputReserve(d,reserves[inputAsset]+net,reserves[outputAsset]);
        require(z<reserves[outputAsset],"zero output");
        uint256 output=reserves[outputAsset]-z;
        require(output>=minOutput,"output slippage");
        uint256 creditA=fee*shares[0]/supply;
        pull(inputAsset,grossInput);
        reserves[inputAsset]+=net;reserves[outputAsset]=z;
        fees[inputAsset]+=fee;credits[0][inputAsset]+=creditA;credits[1][inputAsset]+=fee-creditA;
        pay(outputAsset,output);
        require(invariant(reserves[0],reserves[1])>=d,"invariant decrease");
    }
    function exit(uint256 amount,uint256 minX,uint256 minY) external ready {
        uint256 who=provider();
        require(amount>0&&amount<supply&&amount<=shares[who]&&amount<=LIMIT&&minX<=LIMIT&&minY<=LIMIT,"exit input");
        uint256 outX=reserves[0]*amount/supply;uint256 outY=reserves[1]*amount/supply;
        require(outX>0&&outY>0&&outX>=minX&&outY>=minY&&outX<reserves[0]&&outY<reserves[1],"exit output");
        shares[who]-=amount;supply-=amount;
        for(uint256 i;i<2;i++){credits[0][i]=fees[i]*shares[0]/supply;credits[1][i]=fees[i]-credits[0][i];}reserves[0]-=outX;reserves[1]-=outY;
        pay(0,outX);pay(1,outY);
    }
    function claim(uint256 asset,uint256 amount) external ready {
        uint256 who=provider();
        require(asset<2&&amount>0&&amount<=LIMIT&&amount<=credits[who][asset],"claim");
        credits[who][asset]-=amount;fees[asset]-=amount;pay(asset,amount);
    }
    function snapshot() external view returns(uint256[] memory values) {
        values=new uint256[](23);
        values[0]=initialized?1:0;values[1]=AMPLIFICATION;
        values[2]=initialized?invariant(reserves[0],reserves[1]):0;values[3]=supply;
        values[4]=reserves[0];values[5]=reserves[1];values[6]=fees[0];values[7]=fees[1];
        values[8]=shares[0];values[9]=shares[1];
        for(uint256 i;i<2;i++)for(uint256 j;j<2;j++)values[10+2*i+j]=credits[i][j];
        for(uint256 i;i<3;i++)for(uint256 j;j<2;j++)
            values[14+2*i+j]=assets[j].balanceOf(i<2?providers[i]:trader);
        values[20]=assets[0].balanceOf(address(this));values[21]=assets[1].balanceOf(address(this));values[22]=ANN;
    }
}
