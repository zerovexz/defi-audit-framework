// SPDX-License-Identifier: MIT
// Replay the fixed no-commitment transcript without the prover or gnark backend.
package main

import (
	"bytes"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"math/big"
	"os"

	curve "github.com/consensys/gnark-crypto/ecc/bn254"
)

var malformed = errors.New("invalid fixed proof encoding")

type key struct {
	alpha, constant, total curve.G1Affine
	beta, gamma, delta     curve.G2Affine
}

func read1(p *curve.G1Affine, raw []byte, infinity bool) bool {
	n, err := p.SetBytes(raw)
	canonical := p.Bytes()
	return err == nil && n == len(raw) && bytes.Equal(raw, canonical[:]) && p.IsInfinity() == infinity && p.IsInSubGroup()
}

func read2(p *curve.G2Affine, raw []byte) bool {
	n, err := p.SetBytes(raw)
	canonical := p.Bytes()
	return err == nil && n == len(raw) && bytes.Equal(raw, canonical[:]) && !p.IsInfinity() && p.IsInSubGroup()
}

func (k *key) decode(s string) error {
	raw, err := hex.DecodeString(s)
	var beta1, delta1 curve.G1Affine
	// The constant wire has no terms in any form. Its verification coefficient is zero.
	if err != nil || len(raw) != 364 || !read1(&k.alpha, raw[:32], false) || !read1(&beta1, raw[32:64], false) ||
		!read2(&k.beta, raw[64:128]) || !read2(&k.gamma, raw[128:192]) || !read1(&delta1, raw[192:224], false) ||
		!read2(&k.delta, raw[224:288]) || !bytes.Equal(raw[288:292], []byte{0, 0, 0, 2}) ||
		!read1(&k.constant, raw[292:324], true) || !read1(&k.total, raw[324:356], false) ||
		!bytes.Equal(raw[356:], make([]byte, 8)) {
		return malformed
	}
	return nil
}

func (k *key) verify(s string, public int64) (bool, error) {
	raw, err := hex.DecodeString(s)
	var a, c, unused, sum curve.G1Affine
	var b curve.G2Affine
	if err != nil || len(raw) != 164 || !read1(&a, raw[:32], false) || !read2(&b, raw[32:96]) ||
		!read1(&c, raw[96:128], false) || !bytes.Equal(raw[128:132], make([]byte, 4)) || !read1(&unused, raw[132:], true) {
		return false, malformed
	}
	sum.ScalarMultiplication(&k.total, big.NewInt(public))
	sum.Add(&sum, &k.constant)
	a.Neg(&a)
	return curve.PairingCheck([]curve.G1Affine{a, k.alpha, sum, c}, []curve.G2Affine{b, k.beta, k.gamma, k.delta})
}

func replay() error {
	data, err := io.ReadAll(io.LimitReader(os.Stdin, 8193))
	var input struct {
		VK     string   `json:"vk_hex"`
		Proofs []string `json:"proofs"`
	}
	if err != nil || len(data) > 8192 || json.Unmarshal(data, &input) != nil || len(input.Proofs) != 6 {
		return malformed
	}
	var k key
	if err := k.decode(input.VK); err != nil {
		return err
	}
	// Independent public inputs for valid, mismatched, negated A, zero, wrap and 256.
	inputs := []int64{12, 13, 12, 0, 0, 256}
	verdicts := make([]bool, len(inputs))
	for i, total := range inputs {
		verdicts[i], err = k.verify(input.Proofs[i], total)
		if err != nil {
			return err
		}
	}
	return json.NewEncoder(os.Stdout).Encode(map[string]any{
		"input_sha256": fmt.Sprintf("%x", sha256.Sum256(data)), "public": inputs, "verified": verdicts,
	})
}

func main() {
	if err := replay(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(2)
	}
}
