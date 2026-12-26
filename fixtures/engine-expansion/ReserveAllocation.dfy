function Total(values: seq<nat>): nat
{
  if |values| == 0 then 0 else Total(values[..|values| - 1]) + values[|values| - 1]
}

method Allocate(pools: seq<nat>, demand: nat) returns (paid: nat, unpaid: nat, unspent: nat)
  ensures paid + unpaid == demand
  ensures paid + unspent == Total(pools)
  ensures unpaid == 0 || unspent == 0
{
  paid, unpaid, unspent := 0, demand, 0;
  var i := 0;
  while i < |pools|
    invariant 0 <= i <= |pools|
    invariant paid + unpaid == demand
    invariant paid + unspent == Total(pools[..i])
    invariant unpaid == 0 || unspent == 0
    decreases |pools| - i
  {
    assert pools[..i + 1][..i] == pools[..i];
    assert pools[..i + 1][i] == pools[i];
    assert Total(pools[..i + 1]) == Total(pools[..i]) + pools[i];
    var take := if pools[i] <= unpaid then pools[i] else unpaid;
    paid, unpaid, unspent := paid + take, unpaid - take, unspent + pools[i] - take;
    i := i + 1;
  }
  assert pools[..i] == pools;
}

method Witness()
{
  var paid, unpaid, unspent := Allocate([2, 5], 6);
  assert paid == 6 && unpaid == 0 && unspent == 1;
}
