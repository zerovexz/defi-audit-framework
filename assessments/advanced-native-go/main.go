// SPDX-License-Identifier: MIT
package main

import (
    "fmt"
    "os"
    "io"
    "strings"
    "strconv"
    "local.example/approved/ledger"
)

func main() {
    raw,err:=io.ReadAll(os.Stdin)
    words:=strings.Fields(string(raw))
    if err!=nil || len(words)!=3 {fmt.Println("invalid");return}
    values:=[3]uint64{}
    for i,word:=range words {
        value,parseErr:=strconv.ParseUint(word,10,64)
        if parseErr!=nil {fmt.Println("invalid");return}
        values[i]=value
    }
    cash,reserve,ok:=ledger.Settle(values[0],values[1],values[2])
    if !ok {fmt.Printf("rejected %d %d\n",values[0],values[1]);return}
    fmt.Printf("%d %d\n",cash,reserve)
}
