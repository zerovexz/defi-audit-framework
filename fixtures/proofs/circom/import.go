// SPDX-License-Identifier: MIT
package main

import (
	"bytes"
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	"errors"
	"math/big"
	"os"
	"slices"

	"github.com/consensys/gnark-crypto/ecc/bn254/fr"
	"github.com/consensys/gnark/constraint"
	cs "github.com/consensys/gnark/constraint/bn254"
)

const (
	r1csPin = "955fab3698cae177d94d4fd5c4c989708707e81159c4d0244a9f02499069a177"
	symPin  = "c1b04395c779964356d510ed2f32f4e4ec738a2b981c4c61ac7638e889607095"
)

func digest(data []byte) string {
	h := sha256.Sum256(data)
	return hex.EncodeToString(h[:])
}

// Circom encodes nonnegative scalar field elements in little-endian order.
func scalar(b []byte) *big.Int {
	buf := bytes.Clone(b)
	slices.Reverse(buf)
	return new(big.Int).SetBytes(buf)
}

var badCircuit = errors.New("unexpected Circom artifact")

func importCircuit() (*cs.R1CS, error) {
	raw, err := os.ReadFile("Conservation.r1cs")
	if err != nil || digest(raw) != r1csPin {
		return nil, badCircuit
	}
	sym, err := os.ReadFile("Conservation.sym")
	if err != nil || digest(sym) != symPin || string(sym) != "1,1,0,main.total\n2,2,0,main.left\n3,3,0,main.right\n" {
		return nil, badCircuit
	}
	le := binary.LittleEndian
	if len(raw) != 264 || string(raw[:4]) != "r1cs" || le.Uint32(raw[4:]) != 1 || le.Uint32(raw[8:]) != 3 {
		return nil, badCircuit
	}
	sections := make(map[uint32][]byte)
	for rest := raw[12:]; len(rest) > 0; {
		if len(rest) < 12 {
			return nil, badCircuit
		}
		kind, n := le.Uint32(rest), le.Uint64(rest[4:])
		if kind < 1 || kind > 3 || sections[kind] != nil || n > uint64(len(rest)-12) {
			return nil, badCircuit
		}
		sections[kind], rest = rest[12:12+n], rest[12+n:]
	}
	h, row, labels := sections[1], sections[2], sections[3]
	if len(h) != 64 || le.Uint32(h) != 32 || scalar(h[4:36]).Cmp(fr.Modulus()) != 0 ||
		le.Uint32(h[36:]) != 4 || le.Uint32(h[40:]) != 0 || le.Uint32(h[44:]) != 1 ||
		le.Uint32(h[48:]) != 2 || le.Uint64(h[52:]) != 4 || le.Uint32(h[60:]) != 1 || len(labels) != 32 {
		return nil, badCircuit
	}
	system := cs.NewR1CS(1)
	ids := []int{system.AddPublicVariable("1"), system.AddPublicVariable("total"),
		system.AddSecretVariable("left"), system.AddSecretVariable("right")}
	for i, id := range ids {
		if id != i || le.Uint64(labels[8*i:]) != uint64(i) {
			return nil, badCircuit
		}
	}
	var forms [3]constraint.LinearExpression
	for i := range forms {
		if len(row) < 4 {
			return nil, badCircuit
		}
		n := le.Uint32(row)
		row = row[4:]
		if n > 4 || len(row) < 36*int(n) {
			return nil, badCircuit
		}
		var used [4]bool
		for range n {
			wire, value := le.Uint32(row), scalar(row[4:36])
			if wire >= 4 || used[wire] || value.Cmp(fr.Modulus()) >= 0 {
				return nil, badCircuit
			}
			used[wire] = true
			forms[i] = append(forms[i], system.MakeTerm(system.FromInterface(value), ids[wire]))
			row = row[36:]
		}
	}
	gate := system.AddBlueprint(&constraint.BlueprintGenericR1C{})
	system.AddR1C(constraint.R1C{L: forms[0], R: forms[1], O: forms[2]}, gate)
	if len(row) != 0 || system.GetNbConstraints() != 1 || system.GetNbInternalVariables() != 0 ||
		system.GetNbPublicVariables() != 2 || system.GetNbSecretVariables() != 2 {
		return nil, badCircuit
	}
	// Re-encode the actual gnark coefficient table and decompressed instruction.
	data := make([]byte, 0, len(sections[2]))
	for _, c := range system.GetR1Cs() {
		for _, form := range []constraint.LinearExpression{c.L, c.R, c.O} {
			data = le.AppendUint32(data, uint32(len(form)))
			for _, term := range form {
				data = le.AppendUint32(data, term.VID)
				value := system.ToBigInt(system.GetCoefficient(int(term.CID))).FillBytes(make([]byte, 32))
				slices.Reverse(value)
				data = append(data, value...)
			}
		}
	}
	if !bytes.Equal(data, sections[2]) {
		return nil, badCircuit
	}
	return system, nil
}
