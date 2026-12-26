pragma circom 2.2.3;

template Conservation() {
    signal input total;
    signal input left;
    signal input right;

    left + right === total;
}

component main {public [total]} = Conservation();
