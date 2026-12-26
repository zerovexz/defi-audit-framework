module settlement_gate {
  var available: int
  var pending: Set[int]
  var settled: Set[int]

  action init = all {
    available' = 3,
    pending' = Set(0, 1),
    settled' = Set(),
  }

  action pay(claim: int): bool = all {
    pending.contains(claim),
    available >= claim + 1,
    available' = available - claim - 1,
    pending' = pending.exclude(Set(claim)),
    settled' = settled.union(Set(claim)),
  }

  action step = nondet claim = Set(0, 1).oneOf()
    any {
      pay(claim),
      all {
        not(pending.contains(claim)),
        available' = available,
        pending' = pending,
        settled' = settled,
      },
    }

  val preservesCash = available + (if (settled.contains(0)) 1 else 0)
                               + (if (settled.contains(1)) 2 else 0) == 3
  val separatesLifecycle = pending.intersect(settled) == Set() and pending.union(settled) == Set(0, 1)
  val opposedAllPaid = not(settled == Set(0, 1))
}
