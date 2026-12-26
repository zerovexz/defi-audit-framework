package main

import "testing"

func TestTransferAndRollback(t *testing.T) {
	tests := []struct {
		name string
		in   transition
		want [2]uint64
	}{
		{"commit", transition{[2]uint64{70, 30}, 15, true}, [2]uint64{55, 45}},
		{"rollback", transition{[2]uint64{70, 30}, 15, false}, [2]uint64{70, 30}},
		{"insufficient", transition{[2]uint64{2, 30}, 15, true}, [2]uint64{2, 30}},
		{"overflow", transition{[2]uint64{2, ^uint64(0)}, 1, true}, [2]uint64{2, ^uint64(0)}},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			if got := execute(tt.in); got != tt.want {
				t.Fatalf("got %v, want %v", got, tt.want)
			}
		})
	}
}

func FuzzConservation(f *testing.F) {
	f.Add(uint64(70), uint64(30), uint64(15), true)
	f.Add(uint64(2), ^uint64(0), uint64(1), true)
	f.Fuzz(func(t *testing.T, from, to, amount uint64, commit bool) {
		input := transition{[2]uint64{from, to}, amount, commit}
		got := execute(input)
		if !commit || amount > from || amount > ^uint64(0)-to {
			if got != input.Before {
				t.Fatal("aborted transition changed a balance")
			}
		} else if from-got[0] != amount || got[1]-to != amount {
			t.Fatal("checked transfer failed to reconcile")
		}
	})
}
