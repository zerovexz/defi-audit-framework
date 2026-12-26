// SPDX-License-Identifier: MIT
package main

import (
	"encoding/json"
	"fmt"
	"io"
	"os"
)

type transition struct {
	Before [2]uint64 `json:"before"`
	Amount uint64    `json:"amount"`
	Commit bool      `json:"commit"`
}

func execute(input transition) [2]uint64 {
	from, to := input.Before[0], input.Before[1]
	if !input.Commit || input.Amount > from || input.Amount > ^uint64(0)-to {
		return input.Before
	}
	return [2]uint64{from - input.Amount, to + input.Amount}
}

func main() {
	var inputs []transition
	decoder := json.NewDecoder(io.LimitReader(os.Stdin, 16384))
	decoder.DisallowUnknownFields()
	if err := decoder.Decode(&inputs); err != nil || len(inputs) == 0 || len(inputs) > 16 {
		fmt.Fprintln(os.Stderr, "invalid native fixture")
		os.Exit(2)
	}
	var trailing json.RawMessage
	if err := decoder.Decode(&trailing); err != io.EOF {
		fmt.Fprintln(os.Stderr, "trailing native fixture bytes")
		os.Exit(2)
	}
	results := make([][2]uint64, len(inputs))
	for i, input := range inputs {
		results[i] = execute(input)
	}
	if err := json.NewEncoder(os.Stdout).Encode(results); err != nil {
		os.Exit(3)
	}
}
