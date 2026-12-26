package seeded

import "golang.org/x/exp/constraints"

func carry[T constraints.Integer](value T) T {
	return value
}

func Balance(after, before uint64) uint64 {
	next := carry(before)
	next = carry(after)
	return next
}
