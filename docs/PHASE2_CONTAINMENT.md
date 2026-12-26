# Containment proof and reproduction

The Windows queue starts only the trusted ledger subprocess in a private temporary directory. It restricts inherited environment and I/O and enforces a two-second wall deadline. Cancellation fences completion and stops an active child. A hard kill of the controller can leave a synthetic temp directory under runs; the fixture child is finite. The Linux probe below establishes the stronger boundary needed for later local analyzers. The queue does not yet invoke that Linux boundary.

The one-shot probe creates private mount, PID, IPC, network and UTS namespaces. It starts as WSL root to set up the boundary, then enters an 8 MiB tmpfs chroot as UID/GID 65534 with no new privileges and an empty environment. It checks read access to a fixed fixture, denial of writes to the input, writable scratch, absence of the real host canary and host mount paths, absence of a route to TEST-NET, and installed CPU, address space, output size, file descriptor and process limits. The limits are per-process except RLIMIT_NPROC, which is enforced by UID. No broad host mounts or real target inputs enter the jail.

From the D: project in PowerShell, use the installed Go 1.27.2 and Ubuntu 24.04 WSL2. Build from the reviewed local source with outbound Go module and toolchain fetching disabled. Run only the locally compiled binary in this probe.

```powershell
$env:GOOS='linux'
$env:GOARCH='amd64'
$env:CGO_ENABLED='0'
$env:GOPROXY='off'
$env:GOSUMDB='off'
$env:GOTOOLCHAIN='local'
$env:GOTELEMETRY='off'
$env:GOCACHE=(Join-Path $PWD 'runs/go-cache')
go build -trimpath -buildvcs=false -ldflags '-s -w' -o tools/containment_probe_linux_amd64 tools/containment_probe.go
wsl -d Ubuntu-24.04 -u root --exec /bin/sh /mnt/d/path/to/defi-audit-framework/tools/containment_probe.sh
```

All nine flags must be true. The hard wall deadline for the namespace command is eight seconds, with a one-second kill grace. This probe does not establish a general hostile-code sandbox, total worker-tree CPU/RSS caps, or the absence of kernel side channels. Before admitting real tools, apply isolation through the queue's actual runner, test lifecycle cleanup, and enforce limits for the whole worker tree.
