// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
contract Book {
    uint256[16] private v;
    constructor() { v = [uint256(2700),1350,2700,1350,5000,5000,600,300,300,300,0,0,0,0,0,0]; }
    function snapshot() external view returns (uint256[16] memory) { return v; }
    function step(uint256 who,uint256 op,uint256 amount,uint256 aux) external {
        if (op == 0 || op == 1) {
            require(who < 2 && aux == 0 && amount > 0);
            capital(who,amount,op == 0);
        } else if (op == 2) {
            require(who == 2 && amount >= 2 && amount <= 400 && aux < 2);
            trade(amount,aux);
        } else if (op == 3) {
            require(who < 2 && aux < 2 && amount > 0);
            uint256 c = 10 + 2 * who + aux;
            require(v[c] >= amount && v[14+aux] >= amount);
            v[c] -= amount; v[14+aux] -= amount; v[2*who+aux] += amount;
        } else { revert(); }
    }
    function capital(uint256 who,uint256 q,bool buying) private {
        uint256 supply = v[8] + v[9];
        uint256 dx; uint256 dy;
        if (buying) {
            require(q <= 200);
            dx = up(v[6]*q,supply); dy = up(v[7]*q,supply);
            require(v[2*who] >= dx && v[2*who+1] >= dy);
            v[2*who] -= dx; v[2*who+1] -= dy;
            v[6] += dx; v[7] += dy; v[8+who] += q;
        } else {
            require(q <= v[8+who] && q < supply);
            dx = v[6]*q/supply; dy = v[7]*q/supply;
            v[8+who] -= q; v[6] -= dx; v[7] -= dy;
            v[2*who] += dx; v[2*who+1] += dy;
        }
    }
    function trade(uint256 gross,uint256 asset) private {
        uint256 fee = up(gross,100);
        uint256 net = gross-fee;
        uint256 out;
        if (asset == 0) {
            uint256 next = v[6]+net;
            out = v[7]*(next*next-v[6]*v[6])/(next*next);
        } else {
            out = v[6]-root(v[6]*v[6]*v[7],v[7]+net,v[6]);
        }
        require(v[4+asset] >= gross && out > 0 && out < v[7-asset]);
        v[4+asset] -= gross; v[5-asset] += out;
        v[6+asset] += net; v[7-asset] -= out; v[14+asset] += fee;
        uint256 part = fee*v[9]/(v[8]+v[9]);
        v[10+asset] += part; v[12+asset] += fee-part;
    }
    function up(uint256 a,uint256 b) private pure returns (uint256) { return (a+b-1)/b; }
    function root(uint256 target,uint256 factor,uint256 upper) private pure returns (uint256) {
        uint256 lower;
        while (lower < upper) {
            uint256 mid = lower+(upper-lower)/2;
            if (mid*mid*factor >= target) upper = mid; else lower = mid+1;
        }
        return lower;
    }
}
