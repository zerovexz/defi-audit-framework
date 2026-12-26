// SPDX-License-Identifier: MIT
package main

import (
	"fmt"
	"io"
	"os"
	"strconv"
	"strings"
)

type posting struct{ from, to, units uint64 }
type accountState [3]uint64
type transaction struct {
	before  accountState
	commit  bool
	entries []posting
}

func transition(input transaction) (string, accountState) {
	if !input.commit {
		return "cancelled", input.before
	}
	next := input.before
	for _, entry := range input.entries {
		if entry.from >= 3 || entry.to >= 3 || entry.from == entry.to || entry.units == 0 ||
			next[entry.from] < entry.units || ^uint64(0)-next[entry.to] < entry.units {
			return "rejected", input.before
		}
		next[entry.from] -= entry.units
		next[entry.to] += entry.units
	}
	return "committed", next
}

func parse(raw string) ([]transaction, bool) {
	words := strings.FieldsFunc(raw, func(ch rune) bool { return ch == ' ' || ch == '\n' || ch == '\r' || ch == '\t' })
	if len(words) < 2 {
		return nil, false
	}
	values := make([]uint64, len(words))
	for i, word := range words {
		if len(word) == 0 || len(word) > 20 {
			return nil, false
		}
		for _, character := range word {
			if character < '0' || character > '9' {
				return nil, false
			}
		}
		value, err := strconv.ParseUint(word, 10, 64)
		if err != nil {
			return nil, false
		}
		values[i] = value
	}
	if values[0] != 1 || values[1] == 0 || values[1] > 12 {
		return nil, false
	}
	records := make([]transaction, 0, values[1])
	rest := values[2:]
	for uint64(len(records)) < values[1] {
		if len(rest) < 5 || rest[3] > 1 || rest[4] == 0 || rest[4] > 8 || uint64(len(rest)-5) < 3*rest[4] {
			return nil, false
		}
		entries := make([]posting, rest[4])
		head := rest[:5]
		rest = rest[5:]
		for index := range entries {
			entries[index] = posting{rest[0], rest[1], rest[2]}
			rest = rest[3:]
		}
		records = append(records, transaction{accountState{head[0], head[1], head[2]}, head[3] == 1, entries})
	}
	return records, len(rest) == 0
}

func main() {
	data, err := io.ReadAll(io.LimitReader(os.Stdin, 8193))
	if err != nil || len(data) > 8192 {
		os.Exit(2)
	}
	records, ok := parse(string(data))
	if !ok {
		os.Exit(2)
	}
	for _, record := range records {
		outcome, state := transition(record)
		if _, err := fmt.Println(outcome, state[0], state[1], state[2]); err != nil {
			os.Exit(3)
		}
	}
}
