// SPDX-License-Identifier: MIT
package main

import (
	"bytes"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"os"

	"github.com/consensys/gnark-crypto/ecc"
	"github.com/consensys/gnark/backend/groth16"
	"github.com/consensys/gnark/frontend"
	"github.com/consensys/gnark/frontend/cs/r1cs"
	"github.com/consensys/gnark/logger"
)

type boundedSum struct {
	Left, Right frontend.Variable
	Total       frontend.Variable `gnark:",public"`
}

func (circuit *boundedSum) Define(api frontend.API) error {
	api.ToBinary(circuit.Left, 8)
	api.ToBinary(circuit.Right, 8)
	api.AssertIsEqual(api.Add(circuit.Left, circuit.Right), circuit.Total)
	return nil
}

type evidence struct {
	Constraints        int    `json:"constraints"`
	ProofDigest        string `json:"proof_sha256"`
	CorrectPublic      bool   `json:"correct_public_verified"`
	IncorrectPublic    bool   `json:"incorrect_public_rejected"`
	OutOfRangeRejected bool   `json:"out_of_range_witness_rejected"`
}

func exercise() (evidence, error) {
	field := ecc.BN254.ScalarField()
	circuit, err := frontend.Compile(field, r1cs.NewBuilder, &boundedSum{})
	if err != nil {
		return evidence{}, fmt.Errorf("compile circuit: %w", err)
	}
	witness, err := frontend.NewWitness(&boundedSum{Left: 7, Right: 5, Total: 12}, field)
	if err != nil {
		return evidence{}, fmt.Errorf("construct witness: %w", err)
	}
	invalid, err := frontend.NewWitness(&boundedSum{Left: 256, Right: 0, Total: 256}, field)
	if err != nil {
		return evidence{}, fmt.Errorf("construct range control: %w", err)
	}
	// This setup is generated and discarded within the synthetic experiment.
	provingKey, verifyingKey, err := groth16.Setup(circuit)
	if err != nil {
		return evidence{}, fmt.Errorf("generate local test keys: %w", err)
	}
	proof, err := groth16.Prove(circuit, provingKey, witness)
	if err != nil {
		return evidence{}, fmt.Errorf("create control proof: %w", err)
	}
	validPublic, err := frontend.NewWitness(&boundedSum{Total: 12}, field, frontend.PublicOnly())
	if err != nil {
		return evidence{}, fmt.Errorf("construct public control: %w", err)
	}
	wrongPublic, err := frontend.NewWitness(&boundedSum{Total: 13}, field, frontend.PublicOnly())
	if err != nil {
		return evidence{}, fmt.Errorf("construct altered public control: %w", err)
	}
	var serialized bytes.Buffer
	if _, err := proof.WriteTo(&serialized); err != nil {
		return evidence{}, fmt.Errorf("serialize control proof: %w", err)
	}
	// Verify a decoded proof, using public values supplied independently of the prover.
	decoded := groth16.NewProof(ecc.BN254)
	if _, err := decoded.ReadFrom(&serialized); err != nil {
		return evidence{}, fmt.Errorf("decode control proof: %w", err)
	}
	correct := groth16.Verify(decoded, verifyingKey, validPublic) == nil
	wrong := groth16.Verify(decoded, verifyingKey, wrongPublic) != nil
	_, rangeErr := groth16.Prove(circuit, provingKey, invalid)
	var proofBytes bytes.Buffer
	if _, err := decoded.WriteTo(&proofBytes); err != nil {
		return evidence{}, fmt.Errorf("serialize verified proof: %w", err)
	}
	hash := sha256.Sum256(proofBytes.Bytes())
	return evidence{circuit.GetNbConstraints(), hex.EncodeToString(hash[:]), correct, wrong, rangeErr != nil}, nil
}

func main() {
	logger.Disable()
	row, err := exercise()
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(2)
	}
	if err := json.NewEncoder(os.Stdout).Encode(row); err != nil {
		os.Exit(3)
	}
}
