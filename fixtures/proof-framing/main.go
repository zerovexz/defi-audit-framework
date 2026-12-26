// SPDX-License-Identifier: MIT
package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"os"

	"github.com/consensys/gnark-crypto/ecc"
	"github.com/consensys/gnark/backend/groth16"
	"github.com/consensys/gnark/backend/witness"
	"github.com/consensys/gnark/frontend"
	"github.com/consensys/gnark/frontend/cs/r1cs"
	"github.com/consensys/gnark/logger"
)

type Sum struct {
	First, Second frontend.Variable
	Public        frontend.Variable `gnark:",public"`
}

func (s *Sum) Define(api frontend.API) error {
	api.ToBinary(s.First, 8)
	api.ToBinary(s.Second, 8)
	api.AssertIsEqual(api.Add(s.First, s.Second), s.Public)
	return nil
}

func check(data []byte, key groth16.VerifyingKey, public witness.Witness) string {
	if len(data) == 0 || len(data) > 1024 {
		return "invalid_length"
	}
	reader := bytes.NewReader(data)
	proof := groth16.NewProof(ecc.BN254)
	if _, err := proof.ReadFrom(reader); err != nil {
		return "invalid_encoding"
	}
	if reader.Len() != 0 {
		return "trailing_bytes"
	}
	if err := groth16.Verify(proof, key, public); err != nil {
		return "verification_failed"
	}
	return "accepted"
}

func exercise() (map[string]string, error) {
	field := ecc.BN254.ScalarField()
	circuit, err := frontend.Compile(field, r1cs.NewBuilder, &Sum{})
	if err != nil {
		return nil, err
	}
	assignment := &Sum{First: 7, Second: 5, Public: 12}
	full, err := frontend.NewWitness(assignment, field)
	if err != nil {
		return nil, err
	}
	public, err := frontend.NewWitness(&Sum{Public: 12}, field, frontend.PublicOnly())
	if err != nil {
		return nil, err
	}
	wrongPublic, err := frontend.NewWitness(&Sum{Public: 13}, field, frontend.PublicOnly())
	if err != nil {
		return nil, err
	}
	prover, verifier, err := groth16.Setup(circuit)
	if err != nil {
		return nil, err
	}
	_, wrongVerifier, err := groth16.Setup(circuit)
	if err != nil {
		return nil, err
	}
	proof, err := groth16.Prove(circuit, prover, full)
	if err != nil {
		return nil, err
	}
	var serialized bytes.Buffer
	if _, err := proof.WriteTo(&serialized); err != nil {
		return nil, err
	}
	correct := serialized.Bytes()
	return map[string]string{
		"correct":      check(correct, verifier, public),
		"truncated":    check(correct[:len(correct)/2], verifier, public),
		"trailing":     check(append(bytes.Clone(correct), 0), verifier, public),
		"empty":        check(nil, verifier, public),
		"wrong_public": check(correct, verifier, wrongPublic),
		"wrong_key":    check(correct, wrongVerifier, public),
	}, nil
}

func main() {
	logger.Disable()
	result, err := exercise()
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(2)
	}
	if err := json.NewEncoder(os.Stdout).Encode(result); err != nil {
		os.Exit(3)
	}
}
