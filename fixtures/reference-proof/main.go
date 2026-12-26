// SPDX-License-Identifier: MIT
package main

import (
	"encoding/json"
	"fmt"
	"math/big"
	"os"
	"path/filepath"

	"github.com/consensys/gnark-crypto/ecc/bn254"
	"github.com/consensys/gnark-crypto/ecc/bn254/fp"
	"github.com/consensys/gnark-crypto/ecc/bn254/fr"
)

type jsonKey struct {
	Protocol string     `json:"protocol"`
	Curve    string     `json:"curve"`
	Inputs   int        `json:"nPublic"`
	Alpha    []string   `json:"vk_alpha_1"`
	Beta     [][]string `json:"vk_beta_2"`
	Gamma    [][]string `json:"vk_gamma_2"`
	Delta    [][]string `json:"vk_delta_2"`
	IC       [][]string `json:"IC"`
}

type jsonProof struct {
	Protocol string     `json:"protocol"`
	Curve    string     `json:"curve"`
	A        []string   `json:"pi_a"`
	B        [][]string `json:"pi_b"`
	C        []string   `json:"pi_c"`
}

type verifier struct {
	alpha              bn254.G1Affine
	beta, gamma, delta bn254.G2Affine
	ic                 []bn254.G1Affine
}

type proof struct {
	a, c bn254.G1Affine
	b    bn254.G2Affine
}

func integer(raw string, modulus *big.Int) (*big.Int, bool) {
	if len(raw) == 0 || len(raw) > 80 || (len(raw) > 1 && raw[0] == '0') {
		return nil, false
	}
	for _, ch := range raw {
		if ch < '0' || ch > '9' {
			return nil, false
		}
	}
	value, ok := new(big.Int).SetString(raw, 10)
	return value, ok && value.Cmp(modulus) < 0
}

func g1(raw []string) (bn254.G1Affine, error) {
	var p bn254.G1Affine
	if len(raw) != 3 || raw[2] != "1" {
		return p, fmt.Errorf("invalid G1 encoding")
	}
	x, validX := integer(raw[0], fp.Modulus())
	y, validY := integer(raw[1], fp.Modulus())
	if !validX || !validY {
		return p, fmt.Errorf("noncanonical G1 coordinate")
	}
	p.X.SetBigInt(x)
	p.Y.SetBigInt(y)
	if p.IsInfinity() || !p.IsOnCurve() || !p.IsInSubGroup() {
		return p, fmt.Errorf("invalid G1 point")
	}
	return p, nil
}

func g2(raw [][]string) (bn254.G2Affine, error) {
	var p bn254.G2Affine
	if len(raw) != 3 || len(raw[0]) != 2 || len(raw[1]) != 2 || len(raw[2]) != 2 ||
		raw[2][0] != "1" || raw[2][1] != "0" {
		return p, fmt.Errorf("invalid G2 encoding")
	}
	elements := []*fp.Element{&p.X.A0, &p.X.A1, &p.Y.A0, &p.Y.A1}
	for i, element := range elements {
		v, ok := integer(raw[i/2][i%2], fp.Modulus())
		if !ok {
			return p, fmt.Errorf("noncanonical G2 coordinate")
		}
		element.SetBigInt(v)
	}
	if p.IsInfinity() || !p.IsOnCurve() || !p.IsInSubGroup() {
		return p, fmt.Errorf("invalid G2 point")
	}
	return p, nil
}

func read(dir, name string, value any) error {
	data, err := os.ReadFile(filepath.Join(dir, name))
	if err != nil {
		return err
	}
	if len(data) > 16384 {
		return fmt.Errorf("oversized reference field")
	}
	return json.Unmarshal(data, value)
}

func loadKey(dir string, inputs int) (verifier, error) {
	var raw jsonKey
	var key verifier
	if err := read(dir, "verification_key.json", &raw); err != nil {
		return key, err
	}
	if raw.Protocol != "groth16" || raw.Curve != "bn128" || raw.Inputs != inputs || len(raw.IC) != inputs+1 {
		return key, fmt.Errorf("reference key profile mismatch")
	}
	var err error
	key.alpha, err = g1(raw.Alpha)
	if err != nil {
		return key, err
	}
	for _, item := range []struct {
		raw [][]string
		dst *bn254.G2Affine
	}{{raw.Beta, &key.beta}, {raw.Gamma, &key.gamma}, {raw.Delta, &key.delta}} {
		*item.dst, err = g2(item.raw)
		if err != nil {
			return key, err
		}
	}
	for _, coords := range raw.IC {
		point, err := g1(coords)
		if err != nil {
			return key, err
		}
		key.ic = append(key.ic, point)
	}
	return key, nil
}

func loadProof(dir string) (proof, error) {
	var raw jsonProof
	var p proof
	if err := read(dir, "proof.json", &raw); err != nil {
		return p, err
	}
	if raw.Protocol != "groth16" || raw.Curve != "bn128" {
		return p, fmt.Errorf("reference proof profile mismatch")
	}
	var err error
	if p.a, err = g1(raw.A); err != nil {
		return p, err
	}
	if p.c, err = g1(raw.C); err != nil {
		return p, err
	}
	p.b, err = g2(raw.B)
	return p, err
}

func verify(p proof, key verifier, inputs []string) (bool, error) {
	if len(inputs)+1 != len(key.ic) {
		return false, nil
	}
	sum := key.ic[0]
	for i, raw := range inputs {
		x, ok := integer(raw, fr.Modulus())
		if !ok {
			return false, nil
		}
		var term bn254.G1Affine
		term.ScalarMultiplication(&key.ic[i+1], x)
		sum.Add(&sum, &term)
	}
	var negativeA bn254.G1Affine
	negativeA.Neg(&p.a)
	return bn254.PairingCheck(
		[]bn254.G1Affine{negativeA, key.alpha, sum, p.c},
		[]bn254.G2Affine{p.b, key.beta, key.gamma, key.delta},
	)
}

func exercise(base string) (map[string]bool, error) {
	paths := []string{filepath.Join(base, "multiply"), filepath.Join(base, "square")}
	keys := make([]verifier, 2)
	proofs := make([]proof, 2)
	publics := make([][]string, 2)
	output := make(map[string]bool)
	for i, dir := range paths {
		var err error
		keys[i], err = loadKey(dir, 3-i)
		if err != nil {
			return nil, err
		}
		proofs[i], err = loadProof(dir)
		if err != nil {
			return nil, err
		}
		if err := read(dir, "public.json", &publics[i]); err != nil {
			return nil, err
		}
		output[filepath.Base(dir)], err = verify(proofs[i], keys[i], publics[i])
		if err != nil {
			return nil, err
		}
	}
	changed := append([]string(nil), publics[0]...)
	if len(changed) != 3 {
		return nil, fmt.Errorf("unexpected public input length")
	}
	if changed[0] == "0" {
		changed[0] = "1"
	} else {
		changed[0] = "0"
	}
	otherKey := keys[0]
	otherKey.alpha = keys[1].alpha
	controls := []struct {
		name   string
		key    verifier
		public []string
	}{{"different_input", keys[0], changed}, {"incompatible_key", keys[1], publics[0]},
		{"different_key_point", otherKey, publics[0]}}
	for _, control := range controls {
		ok, err := verify(proofs[0], control.key, control.public)
		if err != nil {
			return nil, err
		}
		output[control.name] = ok
	}
	changed[0] = fr.Modulus().String()
	output["noncanonical_public"], _ = verify(proofs[0], keys[0], changed)
	return output, nil
}

func main() {
	if len(os.Args) != 2 {
		os.Exit(2)
	}
	result, err := exercise(os.Args[1])
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(2)
	}
	if err := json.NewEncoder(os.Stdout).Encode(result); err != nil {
		os.Exit(3)
	}
}
