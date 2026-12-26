# Weighted reserve boundary

A project-owned two-reserve calculation uses a declared 2:1 weight so the exact comparison can use the integer form (x^2 y). For a supplied first reserve, it calculates the minimum paired integer reserve that preserves the relationship. Reviewed cases cover an unchanged reserve, an exact quotient, a floor/ceiling boundary, full input width and invalid domains. The independent expectation uses a ceiling relation and separately recorded products on either side of the fractional boundary.

The inputs are held fixed. The fixture evaluates no fee, swap, price discovery, or routing behavior. [Balancer mathematical reference](https://docs-v2.balancer.fi/reference/math/weighted-math.html)
