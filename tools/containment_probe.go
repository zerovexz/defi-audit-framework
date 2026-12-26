// Linux-only containment assertions for a project-owned synthetic worker.
package main

import (
	"encoding/json"
	"errors"
	"io/fs"
	"os"
	"syscall"
)

func limit(resource int, bound uint64) bool {
	var value syscall.Rlimit
	return syscall.Getrlimit(resource, &value) == nil && value.Cur == bound && value.Max == bound
}

func main() {
	if len(os.Args) != 2 {
		os.Exit(2)
	}
	input, inputErr := os.ReadFile("/input/ledger.json")
	_, hostErr := os.Stat(os.Args[1])
	_, mountsErr := os.Stat("/mnt")
	_, procErr := os.Stat("/proc")
	file, writeErr := os.OpenFile("/input/ledger.json", os.O_WRONLY, 0)
	if writeErr == nil {
		file.Close()
	}
	scratchErr := os.WriteFile("/scratch/output", []byte("probe"), 0600)
	fd, socketErr := syscall.Socket(syscall.AF_INET, syscall.SOCK_STREAM, 0)
	var routeErr error
	if socketErr == nil {
		routeErr = syscall.Connect(fd, &syscall.SockaddrInet4{Port: 443, Addr: [4]byte{192, 0, 2, 1}})
		syscall.Close(fd)
	}
	checks := map[string]bool{
		"unprivileged":       os.Getuid() == 65534 && os.Getgid() == 65534,
		"host_canary_hidden": errors.Is(hostErr, fs.ErrNotExist),
		"host_mounts_absent": errors.Is(mountsErr, fs.ErrNotExist) && errors.Is(procErr, fs.ErrNotExist),
		"environment_empty":  len(os.Environ()) == 0,
		"input_intact":       inputErr == nil && string(input) == "{\"assets\":12,\"liabilities\":12}\n",
		"input_read_only":    errors.Is(writeErr, fs.ErrPermission) || errors.Is(writeErr, syscall.EROFS),
		"scratch_writable":   scratchErr == nil,
		"egress_denied": errors.Is(routeErr, syscall.ENETUNREACH) ||
			errors.Is(routeErr, syscall.EHOSTUNREACH),
		"limits_applied": limit(syscall.RLIMIT_CPU, 2) && limit(syscall.RLIMIT_AS, 1610612736) &&
			limit(syscall.RLIMIT_FSIZE, 65536) && limit(syscall.RLIMIT_NOFILE, 64) &&
			limit(6, 32), // Linux RLIMIT_NPROC
	}
	if err := json.NewEncoder(os.Stdout).Encode(checks); err != nil {
		os.Exit(2)
	}
	for _, present := range checks {
		if !present {
			os.Exit(1)
		}
	}
}
