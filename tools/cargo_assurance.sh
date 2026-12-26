#!/bin/bash
# Fixed phase 23 compiler pilot. Preserve the same containment boundary as the local runner.
set -euo pipefail
script=$(realpath -- "$0")
root=$(dirname "$(dirname "$script")")
[[ $(id -u) == 0 ]]
if [[ $# == 0 ]]; then
    work=$(mktemp -d /tmp/defi-cargo.XXXXXXXX)
    group=/sys/fs/cgroup/defi-cargo-${work##*.}
    cleanup() {
        if [[ -d $group ]]; then
            printf 1 >"$group/cgroup.kill"
            for attempt in 1 2 3 4 5; do
                if rmdir -- "$group" 2>/dev/null; then break; fi
                sleep 0.1
            done
        fi
        if [[ -d $work/root ]]; then rmdir -- "$work/root"; fi
        rmdir -- "$work"
    }
    trap cleanup EXIT
    mkdir -m 700 "$work/root" "$group"
    printf '1610612736\n' >"$group/memory.max"
    printf '0\n' >"$group/memory.swap.max"
    printf '32\n' >"$group/pids.max"
    printf '100000 100000\n' >"$group/cpu.max"
    (
        printf '%s\n' "$BASHPID" >"$group/cgroup.procs"
        exec /usr/bin/timeout --kill-after=2s 75s /usr/bin/unshare --mount --pid --ipc --net --uts \
            --fork --kill-child --propagation private /bin/bash "$script" --inside "$work"
    ) </dev/null
    exit
fi
[[ $# == 2 && $1 == --inside && $2 =~ ^/tmp/defi-cargo\.[a-zA-Z0-9]{8}$ ]]
jail=$2/root
mount -t tmpfs -o size=900m,nodev,nosuid tmpfs "$jail"
mkdir -p "$jail/"{app,rust,bin,lib64,proc,dev,scratch,usr/lib/{x86_64-linux-gnu,python3.12}}
ln -s usr/lib "$jail/lib"
ln -s ../lib/x86_64-linux-gnu/ld-linux-x86-64.so.2 "$jail/lib64/ld-linux-x86-64.so.2"
ln -s scratch "$jail/tmp"
touch "$jail/dev/null"
mount --bind /dev/null "$jail/dev/null"
mount -t proc -o nosuid,nodev,noexec proc "$jail/proc"
chmod 1777 "$jail/scratch"
for library in x86_64-linux-gnu python3.12; do
    mount --bind "/usr/lib/$library" "$jail/usr/lib/$library"
    mount -o remount,bind,ro,nosuid,nodev "$jail/usr/lib/$library"
done
install -m 0555 /usr/bin/python3.12 "$jail/bin/python3.12"
install -m 0444 "$root/tools/cargo_assurance.py" "$jail/run.py"
/usr/bin/python3.12 -I -S -B "$root/tools/cargo_assurance.py" stage "$root" "$jail/app"
restore_component() {
    local package=$1 component=$2 digest=$3
    shift 3
    local stem="$package-1.92.0-x86_64-unknown-linux-gnu"
    local archive="$root/rust-download/$stem.tar.xz"
    printf '%s  %s\n' "$digest" "$archive" | sha256sum --check --status
    local paths=()
    for part in "$@"; do paths+=("$stem/$component/$part"); done
    tar -xJf "$archive" --no-same-owner --no-same-permissions -C "$jail/rust" --strip-components=2 "${paths[@]}"
}
restore_component rustc rustc 78b2dd9c6b1fcd2621fa81c611cf5e2d6950690775038b585c64f364422886e0 bin lib
restore_component rust-std rust-std-x86_64-unknown-linux-gnu 5f106805ed86ebf8df287039e53a45cf974391ef4d088c2760776b05b8e48b5d lib
restore_component cargo cargo e5e12be2c7126a7036c8adf573078a28b92611f5767cc9bd0a6f7c83081df103 bin
restore_component clippy clippy-preview 2c1bf6e7da8ec50feba03fe188fc9a744ba59e2c6ece7970c13e201d08defa9a bin
chmod -R a-w "$jail/rust" "$jail/app"
exec /usr/bin/env -i /usr/bin/prlimit --cpu=35:35 --as=4294967296:4294967296 \
    --fsize=33554432:33554432 --nofile=64:64 --core=0:0 -- \
    /usr/bin/setpriv --no-new-privs /usr/sbin/chroot --userspec=65534:65534 --groups=65534 \
    "$jail" /bin/python3.12 -I -S -B /run.py verify
