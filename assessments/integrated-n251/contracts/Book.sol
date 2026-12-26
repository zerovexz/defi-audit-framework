// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
contract Book {
    uint256[3] private wx; uint256[3] private wy;
    uint256[2] private shares; uint256[2] private cx; uint256[2] private cy;
    uint256 private x; uint256 private y; uint256 private feeX; uint256 private feeY;
    constructor() {
        wx = [uint256(2700),2700,5000]; wy = [uint256(1350),1350,5000];
        shares = [uint256(300),300]; x = 600; y = 300;
    }
    function snapshot() external view returns (uint256[16] memory) {
        return [wx[0],wy[0],wx[1],wy[1],wx[2],wy[2],x,y,shares[0],shares[1],cx[0],cy[0],cx[1],cy[1],feeX,feeY];
    }
    function step(uint256 who,uint256 op,uint256 amount,uint256 aux) external {
        if (op == 0 || op == 1) {
            require(who < 2 && aux == 0 && amount > 0);
            capital(who,amount,op == 0);
        } else if (op == 2) {
            require(who == 2 && aux < 2 && amount >= 2 && amount <= 400);
            swap(amount,aux);
        } else if (op == 3) {
            require(who < 2 && aux < 2 && amount > 0);
            if (aux == 0) {
                require(cx[who] >= amount && feeX >= amount);
                cx[who] -= amount; feeX -= amount; wx[who] += amount;
            } else {
                require(cy[who] >= amount && feeY >= amount);
                cy[who] -= amount; feeY -= amount; wy[who] += amount;
            }
        } else { revert(); }
    }
    function capital(uint256 who,uint256 q,bool buying) private {
        uint256 total = shares[0]+shares[1];
        if (buying) {
            require(q <= 200);
            uint256 a = (x*q+total-1)/total; uint256 b = (y*q+total-1)/total;
            require(wx[who] >= a && wy[who] >= b);
            wx[who] -= a; wy[who] -= b; x += a; y += b; shares[who] += q;
        } else {
            require(q <= shares[who] && q < total);
            uint256 a = x*q/total; uint256 b = y*q/total;
            shares[who] -= q; x -= a; y -= b; wx[who] += a; wy[who] += b;
        }
    }
    function swap(uint256 gross,uint256 side) private {
        uint256 fee = (gross+99)/100; uint256 net = gross-fee;
        uint256 part = fee*shares[0]/(shares[0]+shares[1]);
        if (side == 0) {
            uint256 squared = (x+net)*(x+net);
            uint256 output = y*(squared-x*x)/squared;
            require(wx[2] >= gross && output > 0 && output < y);
            wx[2] -= gross; wy[2] += output; x += net; y -= output;
            feeX += fee; cx[0] += part; cx[1] += fee-part;
        } else {
            uint256 output = x-ceilingRoot(x*x*y,y+net,x);
            require(wy[2] >= gross && output > 0 && output < x);
            wy[2] -= gross; wx[2] += output; y += net; x -= output;
            feeY += fee; cy[0] += part; cy[1] += fee-part;
        }
    }
    function ceilingRoot(uint256 target,uint256 factor,uint256 hi) private pure returns (uint256) {
        uint256 lo;
        while (lo != hi) {
            uint256 m = lo+(hi-lo)/2;
            if (m*m*factor < target) lo = m+1; else hi = m;
        }
        return hi;
    }
}
