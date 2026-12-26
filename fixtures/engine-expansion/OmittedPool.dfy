method OmittedPool(primary: nat, secondary: nat, demand: nat) returns (paid: nat, unpaid: nat)
  requires 0 < secondary && primary + secondary <= demand
  ensures paid + unpaid == demand
{
  paid := primary;
  unpaid := demand - primary - secondary;
}
