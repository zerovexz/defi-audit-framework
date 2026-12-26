package clean

import "golang.org/x/exp/constraints"

func carry[T constraints.Integer](value T) T {
	return value
}

func Balance(after, before uint64, settled bool) uint64 {
	next := carry(before)
	if settled {
		next = carry(after)
	}
	return next
}
