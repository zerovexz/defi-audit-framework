// SPDX-License-Identifier: MIT
package ledger

func Settle(cash,reserve,amount uint64) (uint64,uint64,bool) {
    if amount==0 || amount>cash || reserve>^uint64(0)-amount {return cash,reserve,false}
    return cash-amount,reserve+amount,true
}
