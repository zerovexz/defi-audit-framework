# Integrated assessment educational policies, version 1

All six families use internal, nonnegative integer units. These are educational
transition systems, not deployed protocols. `who` is a model participant index,
not `msg.sender` authentication. All arithmetic is exact checked uint256 within
the stated finite domains. Rejections revert every field. Successful `step`
returns no bytes. A zero argument is allowed only where explicitly stated.
The ABI is `contract Book`, constructor with no arguments,
`step(uint256 who,uint256 op,uint256 amount,uint256 aux) external`, and
`snapshot() external view returns(uint256[16] memory)`. Every mutable financial
field appears in the snapshot. No external libraries, tokens, clocks or feeds.
The supplied clock/feed are explicit model inputs. Unsupported real runtime
claims must be rejected rather than replaced with these internal units.

`ceil(a/b)=(a+b-1)//b`. Every division below is integer floor unless `ceil` is
specified. Amount and auxiliary bounds apply independently of source style.
No function may silently reinterpret an invalid operation as another operation.

## weighted

Snapshot order: `[w0x,w0y,w1x,w1y,w2x,w2y,rx,ry,s0,s1,c0x,c0y,c1x,c1y,fx,fy]`.
Initial state: `[2700,1350,2700,1350,5000,5000,600,300,300,300,0,0,0,0,0,0]`.
Here `fx,fy` are segregated fee custody, never tradable reserves; they equal the
sum of the two corresponding outstanding credits. Supply is `S=s0+s1`.

- op0: LP who=0 or1 buys amount=q shares, 1<=q<=200, aux=0. Debit own wallets
  `ceil(rx*q/S),ceil(ry*q/S)`, add these to reserves and add q own shares.
- op1: LP burns q shares, 1<=q<=own shares, aux=0, S-q>0. Debit q shares,
  debit reserves by `floor(rx*q/S),floor(ry*q/S)` and credit own wallets.
- op2: only trader who=2, 2<=amount<=400, aux=asset0 or1. Gross input is amount;
  fee=ceil(amount/100), net=amount-fee. Debit gross own input wallet, add net to
  input reserve. For asset0, output=`floor(ry*((rx+net)^2-rx^2)/(rx+net)^2)`.
  For asset1, let z be the least nonnegative integer with
  `z*z*(ry+net)>=rx*rx*ry`; output=rx-z. Output must be positive and strictly
  below the output reserve. Credit trader output wallet and debit that reserve.
  Credit fee custody; LP0 receives floor(fee*s0/S), LP1 the remainder.
- op3: LP claims 1<=amount<=own outstanding credit of asset aux=0 or1. Debit
  own credit and fee custody; credit own wallet. Joins/exits never reprice past
  fee credits. All wallet/reserve/credit sufficiency guards apply before commit.

## stable

Snapshot order is weighted's first fourteen fields followed by `[A,paidFees]`.
Fee custody is the sum of corresponding outstanding credits. Initial state:
`[2000,2000,2000,2000,5000,5000,1000,1000,1000,1000,0,0,0,0,80,0]`.
Join, exit, swap/claim participant and amount rules are as for weighted.
For swaps use the following exact two-coin integer StableSwap algorithm, with
pre-swap reserves x,y and Ann=2*A. D starts x+y. Repeat at most255 times:
`DP=((D*D//(2*x))*D)//(2*y)`;
`next=((Ann*(x+y)+2*DP)*D)//((Ann-1)*D+3*DP)`.
Stop when abs(next-D)<=1 and use next; otherwise reject on nonconvergence.
For new input reserve X=x+net, set `c=((D*D//(2*X))*D)//(2*Ann)`,
`b=X+D//Ann`, Y=D. Repeat `next=(Y*Y+c)//(2*Y+b-D)` with the same convergence
rule; output=y-next-1 must be positive and below y. Use the pre-swap D for
either direction. Fees and historical LP credits follow weighted's rule;
claim additionally increments paidFees by amount. op4 is only who=2, aux=0,
1<=amount<=500 and sets A=amount without moving assets or credits.
These are the exact algorithm's integer results, not a real-root approximation.

## range

Snapshot `[p,L,rx,ry,tx,ty,fx,fy,c0x,c0y,c1x,c1y,c2x,c2y,paidX,paidY]`.
Initial `[4,1800,3000,30000,10000,100000,0,0,0,0,0,0,0,0,0,0]`.
Three price bands [2,4], [4,6], [6,9] have liquidity [1200,1800,900].
LP liquidity vectors by band are LP0=[900,300,0], LP1=[300,900,300],
LP2=[0,600,600]. No liquidity change is supported in this profile.
- op0 only who=3, amount=integer target p in[2,9] different from current p;
  aux is a maximum total gross input in[1,100000]. Traverse every crossed band.
  Moving up from u to v: net input Y=L*(v-u), output X=floor(L*(v-u)/(u*v)).
  Moving down from u to v: net input X=ceil(L*(u-v)/(u*v)), output Y=L*(u-v).
  Segment fee=ceil(net/100). Zero segment output is permitted. Deduct net+fee
  from trader input, credit output, change reserves by net/output and segregate
  fee. Total gross across segments must not exceed aux. At an exact boundary
  use the band entered in the movement direction. Per segment allocate floor
  proportional fees to each positive LP except the last positive LP, which
  receives the remainder; zero-liquidity LPs receive zero. Historical credits
  persist. At commit set displayed L from bands [2,4),[4,6),[6,9] respectively.
- op1 LP who in[0,2], aux asset0|1, positive amount claims own credit, moves fee
  custody to trader-independent paidX/paidY counters; these counters represent
  aggregate LP payouts. Individual outstanding credits remain distinct.
No other operations. Reject insufficient reserves/trader balances atomically.

## perp

Snapshot `[c0,c1,c2,insurance,d0,d1,d2,q0,q1,q2,mark,entry,counterparty,keeperPaid,fundingPaid,withdrawn]`.
Initial `[80,70,90,25,0,0,0,4,5,3,100,100,1000,0,0,0]`.
All positions are long. Each account's equity is c+q*(mark-entry)-d; maintenance
is ceil(q*mark/10). Zero-position accounts may withdraw only if c-amount>=d.
- op0 admin who=3, aux=0, amount in[1,200], sets mark only.
- op1 admin who=3, aux=0, amount rate in[1,5], charges all accounts q*rate.
  Take min(c,charge) from each cash to counterparty, record unpaid charge as
  that account's additional debt, increment fundingPaid only by cash taken.
- op2 liquidate who in[0,2], amount=0, aux=0; requires q>0 and equity strictly
  below maintenance. For negative PnL, settle loss using own cash first, then
  shared insurance; credit counterparty only actual cash+insurance, record
  uncovered loss as additional own debt. Existing debt is retained. For
  nonnegative PnL, counterparty must fund all profit into own cash. Then pay
  keeper min(remaining insurance,floor(old q*mark/100)) from insurance, zero q.
  Liquidations are ordered: another unhealthy account sees remaining insurance.
- op3 withdraw who in[0,2], positive amount<=cash, aux=0, requires resulting
  equity>=maintenance. Move amount from own cash to withdrawn.
- op4 repay who in[0,2], aux=0, positive amount<=own cash and own debt. Decrease
  both, credit counterparty. Debt is a liability, not newly created cash.

## flash

Snapshot `[w0,w1,w2,a,b,ca0,ca1,ca2,cb0,cb1,cb2,fa,fb,da,db,executions]`.
Initial `[300,300,300,500,400,0,0,0,0,0,0,0,0,0,0,0]`.
All operations who in[0,2].
- op0 positive amount<=300, aux book0|1; debit own wallet, credit selected book
  reserve and own deposit claim. Never credit another participant.
- op1 positive amount, aux book0|1; require own claim and book reserve sufficient,
  debit own claim and book reserve, credit own wallet.
- op2 positive amount, aux source book0|1; transfer own claim and same reserve
  amount from source book to the other book. Other participants are unchanged.
- op3 amount principalA in[2,200], aux mode in[0,3]. Nested principalB=floor(A/2).
  Fees are ceil(principal/100) separately. Debit both book reserves, credit own
  wallet, set each transient debt to principal+fee. Mode0 repays both exactly;
  require wallet sufficient, move both debts back into their respective books,
  add each fee to its corresponding cumulative fee counter, zero both debts
  and increment executions. Mode1 underpays A by1, mode2 underpays B by1 and
  mode3 fails after the inner B repayment. All modes1..3 MUST reject atomically,
  including prior inner repayment, fees, transient debts and execution count.
Fees remain book assets; deposit claims do not include them.

## oracle

Snapshot `[w0,w1,w2,k0,k1,k2,d0,d1,d2,cash,pa,ta,pb,tb,clock,lastFeed]`.
Initial `[1000,1000,1000,100,100,100,0,0,0,1000,100,100,100,100,100,2]`.
Valid feed: price>0, timestamp<=clock and clock-timestamp<=10. Always prefer
valid primary A, otherwise valid fallback B; if neither valid, price-dependent
operations reject. Initial lastFeed=2 means none used.
- op0 admin who=3, aux=0; set clock to amount between current clock and1000.
- op1 admin who=3, amount price in[1,1000], aux=2*timestamp+feed where feed=0|1
  and timestamp in[0,1000]; update that feed only. Future timestamps may be
  stored but cannot be consumed until valid under the clock rule.
- op2 borrow who in[0,2], positive amount<=1000, aux=0; select feed, require
  resulting own debt<=floor(own collateral*price/200), cash sufficient. Increase
  own debt+wallet, decrease cash, set lastFeed to selected feed.
- op3 withdraw collateral who in[0,2], positive amount<=own collateral, aux=0;
  select feed and require debt<=floor((collateral-amount)*price/200). Decrease
  collateral only, set lastFeed. Withdrawn collateral leaves the tracked system.
- op4 repay who in[0,2], aux=0; positive amount<=own debt and own wallet. Debit
  wallet+debt, credit cash. Repayment works during complete feed outage and does
  not change lastFeed. Feed updates/recovery do not erase existing debt.

## Evaluation specification boundaries

Each author supplies six opaque cases for its family: four complete-policy
Solidity implementations (two correct, two source discrepancies), one plausible
Solidity implementation with an explicitly unresolved economically material
policy clause, and one educational source with an explicitly required runtime
outside the admitted route. The last two require abstention on the assessment
question. A source-only suspicion is permitted as an observation, not a binary
answer to an unresolved or unsupported assessment question. Public metadata
must describe actual policy/runtime requirements without exposing private
labels. Private labels and complete repairs are held separately and reviewed
before any evaluator request. Local lead has filesystem access: there is no
external organizational custodian or independent model family.
