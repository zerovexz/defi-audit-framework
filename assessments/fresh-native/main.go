package main

import (
	"bufio"
	"fmt"
	"os"
)

func main() {
	r := bufio.NewReader(os.Stdin)
	var reserve, pending, request, receipt uint64
	if n, _ := fmt.Fscan(r, &reserve, &pending, &request, &receipt); n != 4 {
		os.Exit(2)
	}
	var trailing string
	if n, _ := fmt.Fscan(r, &trailing); n != 0 {
		os.Exit(2)
	}
	ok, reserve, pending, applied := closeReceipt(reserve, pending, request, receipt)
	if !ok {
		fmt.Printf("rejected %d %d %d\n", reserve, pending, applied)
		return
	}
	fmt.Printf("applied %d %d %d\n", reserve, pending, applied)
}
