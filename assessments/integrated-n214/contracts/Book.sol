// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
contract Book {
    struct Position { uint256 x; uint256 y; uint256 shares; uint256 cx; uint256 cy; }
    Position[2] private lp;
    uint256 private tx = 5000; uint256 private ty = 5000;
    uint256 private rx = 600; uint256 private ry = 300;
    uint256 private fx; uint256 private fy;
    constructor() { lp[0] = Position(2700,1350,300,0,0); lp[1] = Position(2700,1350,300,0,0); }
    function snapshot() external view returns (uint256[16] memory) {
        return [lp[0].x,lp[0].y,lp[1].x,lp[1].y,tx,ty,rx,ry,lp[0].shares,lp[1].shares,lp[0].cx,lp[0].cy,lp[1].cx,lp[1].cy,fx,fy];
    }
    function step(uint256 who,uint256 op,uint256 amount,uint256 aux) external {
        if (op < 2) {
            require(who < 2 && aux == 0 && amount > 0);
            adjust(lp[who],amount,op == 0);
        } else if (op == 2) {
            require(who == 2 && aux < 2 && amount >= 2 && amount <= 400);
            execute(amount,aux);
        } else if (op == 3) {
            require(who < 2 && aux < 2 && amount > 0);
            Position storage p = lp[who];
            if (aux == 0) {
                require(p.cx >= amount && fx >= amount);
                p.cx -= amount; fx -= amount; p.x += amount;
            } else {
                require(p.cy >= amount && fy >= amount);
                p.cy -= amount; fy -= amount; p.y += amount;
            }
        } else { revert(); }
    }
    function adjust(Position storage p,uint256 q,bool joining) private {
        uint256 total = lp[0].shares+lp[1].shares;
        if (joining) {
            require(q <= 200);
            uint256 x = ceil(rx*q,total); uint256 y = ceil(ry*q,total);
            require(p.x >= x && p.y >= y);
            p.x -= x; p.y -= y; rx += x; ry += y; p.shares += q;
        } else {
            require(q <= p.shares && q < total);
            uint256 x = rx*q/total; uint256 y = ry*q/total;
            p.shares -= q; rx -= x; ry -= y; p.x += x; p.y += y;
        }
    }
    function execute(uint256 gross,uint256 asset) private {
        uint256 fee = ceil(gross,100); uint256 net = gross-fee;
        uint256 output;
        if (asset == 0) {
            uint256 square = (rx+net)*(rx+net);
            output = ry*(square-rx*rx)/square;
            require(tx >= gross && output > 0 && output < ry);
            tx -= gross; ty += output; rx += net; ry -= output;
            fx += fee; lp[0].cx += fee/2; lp[1].cx += fee-fee/2;
        } else {
            output = rx-root(rx*rx*ry,ry+net,rx);
            require(ty >= gross && output > 0 && output < rx);
            ty -= gross; tx += output; ry += net; rx -= output;
            fy += fee; lp[0].cy += fee/2; lp[1].cy += fee-fee/2;
        }
    }
    function ceil(uint256 a,uint256 b) private pure returns (uint256) { return (a+b-1)/b; }
    function root(uint256 target,uint256 factor,uint256 high) private pure returns (uint256) {
        uint256 low;
        while (low < high) {
            uint256 middle = low+(high-low)/2;
            if (middle*middle*factor >= target) high = middle; else low = middle+1;
        }
        return low;
    }
}
