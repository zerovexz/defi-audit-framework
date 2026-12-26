// SPDX-License-Identifier: MIT
package main

import (
	"bytes"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"math/big"
	"os"

	"github.com/consensys/gnark-crypto/ecc/bn254/fr"
	g16 "github.com/consensys/gnark/backend/groth16/bn254"
	"github.com/consensys/gnark/backend/witness"
	cs "github.com/consensys/gnark/constraint/bn254"
	"github.com/consensys/gnark/logger"
)

type record struct {
	Name     string    `json:"name"`
	Inputs   [3]string `json:"total_left_right"`
	Public   uint64    `json:"public"`
	Proof    string    `json:"proof_hex"`
	Decision string    `json:"outcome"`
}

type receipt struct {
	R1CS string   `json:"r1cs_sha256"`
	Sym  string   `json:"sym_sha256"`
	VK   string   `json:"vk_hex"`
	Rows []record `json:"controls"`
}

func encode(value io.WriterTo) (string, error) {
	var buf bytes.Buffer
	if _, err := value.WriteTo(&buf); err != nil {
		return "", err
	}
	return hex.EncodeToString(buf.Bytes()), nil
}

func prove() error {
	system, err := importCircuit()
	if err != nil {
		return err
	}
	var pk g16.ProvingKey
	var vk g16.VerifyingKey
	if err := g16.Setup(system, &pk, &vk); err != nil {
		return err
	}
	key, err := encode(&vk)
	if err != nil {
		return err
	}
	result := receipt{R1CS: r1csPin, Sym: symPin, VK: key}
	wrap := new(big.Int).Sub(fr.Modulus(), big.NewInt(1)).String()
	for _, test := range []struct {
		name, total, left, right string
		public                   uint64
	}{
		{"valid", "12", "7", "5", 12},
		{"wrong_equation", "13", "7", "5", 13},
		{"zero", "0", "0", "0", 0},
		{"field_wrap", "0", wrap, "1", 0},
		{"above_byte", "256", "256", "0", 256},
	} {
		row := record{Name: test.name, Inputs: [3]string{test.total, test.left, test.right}, Public: test.public}
		w, err := witness.New(fr.Modulus())
		if err != nil {
			return err
		}
		values := make(chan any, 3)
		for _, value := range row.Inputs {
			values <- value
		}
		close(values)
		if err := w.Fill(1, 2, values); err != nil {
			return err
		}
		proof, err := g16.Prove(system, &pk, w)
		if test.name == "wrong_equation" {
			var failure *cs.UnsatisfiedConstraintError
			if proof != nil || !errors.As(err, &failure) || failure.CID != 0 {
				return errors.New("expected unsatisfied constraint 0")
			}
			row.Decision = "unsatisfied_constraint_0"
			result.Rows = append(result.Rows, row)
			continue
		}
		if err != nil {
			return err
		}
		for _, name := range []string{test.name, "wrong_public", "invalid_proof"} {
			if test.name != "valid" && name != test.name {
				continue
			}
			control := row
			control.Name = name
			candidate := *proof
			switch name {
			case "wrong_public":
				control.Public = 13
			case "invalid_proof":
				candidate.Ar.Neg(&proof.Ar)
			}
			control.Proof, err = encode(&candidate)
			if err != nil {
				return err
			}
			err = g16.Verify(&candidate, &vk, fr.Vector{fr.NewElement(control.Public)})
			if err == nil {
				control.Decision = "verified"
			} else if err.Error() == "pairing doesn't match" {
				control.Decision = "pairing_rejected"
			} else {
				return err
			}
			result.Rows = append(result.Rows, control)
		}
	}
	return json.NewEncoder(os.Stdout).Encode(result)
}

func main() {
	logger.Disable()
	if err := prove(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(2)
	}
}
