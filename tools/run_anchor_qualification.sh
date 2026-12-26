#!/bin/bash
# Isolated metadata and host-runtime qualification for the release-locked Anchor probe.
set -euo pipefail
script=$(realpath -- "$0")
root=$(dirname "$(dirname "$script")")
[[ $(id -u) == 0 ]]
if [[ ( $# == 1 && $1 == metadata ) || ( $# == 2 && $1 == qualify && $2 =~ ^[0-9a-f]{64}$ ) ]]; then
    work=$(mktemp -d /tmp/defi-anchor.XXXXXXXX)
    group=/sys/fs/cgroup/$(basename "$work")
    cleanup() {
        if [[ -d $group ]]; then
            printf 1 > "$group/cgroup.kill"
            for attempt in 1 2 3 4 5; do
                if rmdir -- "$group" 2>/dev/null; then break; fi
                sleep 0.1
            done
        fi
        rmdir -- "$work/root" "$work"
    }
    mkdir -m 700 "$work/root"
    trap cleanup EXIT
    mkdir "$group"
    printf '5368709120\n' > "$group/memory.max"
    printf '0\n' > "$group/memory.swap.max"
    printf '64\n' > "$group/pids.max"
    printf '100000 100000\n' > "$group/cpu.max"
    (
        printf '%s\n' "$BASHPID" > "$group/cgroup.procs"
        exec /usr/bin/timeout --kill-after=3s 480s /usr/bin/unshare --mount --pid --ipc --net --uts \
            --fork --kill-child --propagation private /bin/bash "$script" --inside "$work" "$@"
    ) </dev/null
    exit
fi
[[ $1 == --inside && $2 =~ ^/tmp/defi-anchor\.[a-zA-Z0-9]{8}$ ]]
[[ ( $# == 3 && $3 == metadata ) || ( $# == 4 && $3 == qualify && $4 =~ ^[a-f0-9]{64}$ ) ]]
jail=$2/root
mount -t tmpfs -o size=3584m,nodev,nosuid tmpfs "$jail"
mkdir -p "$jail/"{app/src,app/.cargo,archives,bin,dev,lib64,proc,rust,scratch,vendor,usr/lib/x86_64-linux-gnu}
ln -s usr/lib "$jail/lib"
ln -s ../lib/x86_64-linux-gnu/ld-linux-x86-64.so.2 "$jail/lib64/ld-linux-x86-64.so.2"
ln -s scratch "$jail/tmp"
touch "$jail/dev/null"
mount --bind /dev/null "$jail/dev/null"
mount -t proc -o nosuid,nodev,noexec,hidepid=2,subset=pid proc "$jail/proc"
/usr/bin/python3.12 -I -S -B "$root/tools/anchor_isolated_stage.py" stage "$jail"
for archive in "$jail/archives/"*.deb; do dpkg-deb -x "$archive" "$jail"; done
while read -r digest name; do
    install -m 0555 "/usr/lib/x86_64-linux-gnu/$name" "$jail/usr/lib/x86_64-linux-gnu/$name"
done < "$jail/host.sha256"
(cd "$jail/usr/lib/x86_64-linux-gnu" && sha256sum --check --status "$jail/host.sha256")
for tool in cc gcc; do ln -s x86_64-linux-gnu-gcc-13 "$jail/usr/bin/$tool"; done
for tool in as ar ld ranlib; do ln -s "x86_64-linux-gnu-$tool" "$jail/usr/bin/$tool"; done
install -m 0555 /usr/bin/cat "$jail/bin/cat"
restore_rust() {
    local stem="$1-1.92.0-x86_64-unknown-linux-gnu" component=$2 digest=$3
    shift 3
    local paths=()
    for part in "$@"; do paths+=("$stem/$component/$part"); done
    local archive="$root/rust-download/$stem.tar.xz"
    printf '%s  %s\n' "$digest" "$archive" | sha256sum --check --status
    tar -xJf "$archive" --no-same-owner --no-same-permissions -C "$jail/rust" --strip-components=2 "${paths[@]}"
}
restore_rust rustc rustc 78b2dd9c6b1fcd2621fa81c611cf5e2d6950690775038b585c64f364422886e0 bin lib
restore_rust rust-std rust-std-x86_64-unknown-linux-gnu 5f106805ed86ebf8df287039e53a45cf974391ef4d088c2760776b05b8e48b5d lib
restore_rust cargo cargo e5e12be2c7126a7036c8adf573078a28b92611f5767cc9bd0a6f7c83081df103 bin/cargo
chmod -R a-w "$jail/"{app,bin,rust,usr,vendor,archives}
chmod 1777 "$jail/scratch"
target=x86_64-unknown-linux-gnu
isolated() {
    /usr/bin/env -i PATH=/rust/bin:/usr/bin:/bin HOME=/scratch TMPDIR=/scratch \
        CARGO_NET_OFFLINE=true CARGO_HOME=/scratch/cargo CARGO_TARGET_DIR=/scratch/target \
        CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_BUILD_JOBS=1 CARGO_TERM_COLOR=never \
        RUSTC=/rust/bin/rustc CC=/usr/bin/gcc AR=/usr/bin/ar LANG=C.UTF-8 \
        /usr/bin/prlimit --cpu=360:360 --as=4294967296:4294967296 --nofile=256:256 \
        --fsize=134217728:134217728 --core=0:0 -- /usr/bin/setpriv --no-new-privs \
        /usr/sbin/chroot --userspec=65534:65534 --groups=65534 "$jail" "$@"
}
approved=''
if [[ $3 == qualify ]]; then approved=$4; fi
isolated cargo metadata --config /app/.cargo/config.toml --manifest-path /app/Cargo.toml \
    --frozen --no-default-features --format-version 1 --filter-platform "$target" |
    /usr/bin/python3.12 -I -S -B "$root/tools/anchor_isolated_stage.py" review "$approved"
if [[ $3 == qualify ]]; then
    isolated cargo run --config /app/.cargo/config.toml --manifest-path /app/Cargo.toml \
        --frozen --no-default-features --quiet --target "$target" --example educational-account
fi
