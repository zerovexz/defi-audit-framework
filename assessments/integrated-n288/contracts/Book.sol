// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
contract Book {
    uint256[16] private state;
    constructor() { state = [uint256(2700),1350,2700,1350,5000,5000,600,300,300,300,0,0,0,0,0,0]; }
    function snapshot() external view returns (uint256[16] memory) { return state; }
    function step(uint256 who,uint256 op,uint256 amount,uint256 aux) external {
        uint256[16] memory a = state;
        if (op < 2) {
            require(who <= 1 && aux == 0 && amount != 0);
            uint256 supply = a[8]+a[9];
            uint256 dx = roundUp(a[6]*amount,supply);
            uint256 dy = roundUp(a[7]*amount,supply);
            if (op == 0) {
                require(amount <= 200 && a[2*who] >= dx && a[2*who+1] >= dy);
                a[2*who] -= dx; a[2*who+1] -= dy;
                a[6] += dx; a[7] += dy; a[8+who] += amount;
            } else {
                require(amount <= a[8+who] && amount < supply);
                require(dx <= a[6] && dy <= a[7]);
                a[8+who] -= amount; a[6] -= dx; a[7] -= dy;
                a[2*who] += dx; a[2*who+1] += dy;
            }
        } else if (op == 2) {
            require(who == 2 && aux <= 1 && amount >= 2 && amount <= 400);
            uint256 fee = roundUp(amount,100);
            uint256 output = quote(a,amount-fee,aux);
            require(a[4+aux] >= amount && output > 0 && output < a[7-aux]);
            a[4+aux] -= amount; a[5-aux] += output;
            a[6+aux] += amount-fee; a[7-aux] -= output;
            uint256 portion = fee*a[8]/(a[8]+a[9]);
            a[10+aux] += portion; a[12+aux] += fee-portion; a[14+aux] += fee;
        } else if (op == 3) {
            require(who <= 1 && aux <= 1 && amount != 0);
            uint256 credit = 10+2*who+aux;
            require(amount <= a[credit] && amount <= a[14+aux]);
            a[credit] -= amount; a[14+aux] -= amount; a[2*who+aux] += amount;
        } else { revert(); }
        state = a;
    }
    function roundUp(uint256 n,uint256 d) private pure returns (uint256) { return (n+d-1)/d; }
    function quote(uint256[16] memory a,uint256 net,uint256 asset) private pure returns (uint256) {
        if (asset == 0) {
            uint256 t = a[6]+net;
            return a[7]*(t*t-a[6]*a[6])/(t*t);
        }
        uint256 left; uint256 right = a[6];
        uint256 target = a[6]*a[6]*a[7];
        while (left < right) {
            uint256 pivot = left+(right-left)/2;
            if (pivot*pivot*(a[7]+net) >= target) right = pivot; else left = pivot+1;
        }
        return a[6]-left;
    }
}
