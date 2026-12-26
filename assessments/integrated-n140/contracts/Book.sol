// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
contract Book {
    uint256[16] private ledger;
    constructor() { ledger = [uint256(2700),1350,2700,1350,5000,5000,600,300,300,300,0,0,0,0,0,0]; }
    function snapshot() external view returns (uint256[16] memory) { return ledger; }
    function step(uint256 who,uint256 op,uint256 amount,uint256 aux) external {
        uint256[16] memory m = ledger;
        if (op < 2) {
            require(who < 2 && aux == 0 && amount > 0);
            resize(m,who,op,amount);
        } else if (op == 2) {
            require(who == 2 && aux < 2 && amount >= 2 && amount <= 400);
            exchange(m,amount,aux);
        } else if (op == 3) {
            require(who < 2 && aux < 2 && amount > 0);
            uint256 index = 10+2*who+aux;
            require(amount <= m[index] && amount <= m[14+aux]);
            m[index] -= amount; m[14+aux] -= amount; m[2*who+aux] += amount;
        } else { revert(); }
        ledger = m;
    }
    function resize(uint256[16] memory m,uint256 who,uint256 op,uint256 q) private pure {
        uint256 supply = m[8]+m[9];
        if (op == 0) {
            require(q <= 200);
            uint256 x = ceiling(m[6]*q,supply);
            uint256 y = ceiling(m[7]*q,supply);
            require(m[2*who] >= x && m[2*who+1] >= y);
            m[2*who] -= x; m[2*who+1] -= y;
            m[6] += x; m[7] += y; m[8+who] += q;
        } else {
            require(q <= m[8+who] && q < supply);
            uint256 x = m[6]*q/supply;
            uint256 y = m[7]*q/supply;
            m[8+who] -= q; m[6] -= x; m[7] -= y;
            m[2*who] += x; m[2*who+1] += y;
        }
    }
    function exchange(uint256[16] memory m,uint256 gross,uint256 asset) private pure {
        uint256 fee = ceiling(gross,100);
        uint256 net = gross-fee;
        uint256 output;
        if (asset == 0) {
            uint256 square = (m[6]+net)*(m[6]+net);
            output = m[7]*(square-m[6]*m[6])/square;
        } else {
            uint256 lo; uint256 hi = m[6];
            uint256 target = m[6]*m[6]*m[7];
            while (lo < hi) {
                uint256 mid = lo+(hi-lo)/2;
                if (mid*mid*(m[7]+net) >= target) hi = mid; else lo = mid+1;
            }
            output = m[6]-lo;
        }
        require(m[4+asset] >= gross && output > 0 && output < m[7-asset]);
        m[4+asset] -= gross; m[5-asset] += output;
        m[6+asset] += net; m[7-asset] -= output;
        uint256 credit = fee*m[8]/(m[8]+m[9]);
        m[10+asset] += credit; m[12+asset] += fee-credit; m[14+asset] += fee;
    }
    function ceiling(uint256 a,uint256 b) private pure returns (uint256) { return (a+b-1)/b; }
}
