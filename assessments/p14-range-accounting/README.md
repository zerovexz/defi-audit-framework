# Local concentrated-range accounting

The fixture reports the two asset amounts for a single bounded liquidity position. Inputs are square-root prices in units of 1/1000, and outputs explicitly floor to integer token units. Cases cover below, within and above the price band, both exact endpoints, and a nonintegral quote. The reviewed denominator operands are declared in the separate recorder.

The fixture does not test tick math, tick crossings, fees, trading, or integration with any deployed pool. [Uniswap v3 whitepaper](https://app.uniswap.org/whitepaper-v3.pdf)
