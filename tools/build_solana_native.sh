#!/bin/bash
# Separate offline build for explicitly reviewed educational native SVM processors.
set -euo pipefail
script=$(realpath -- "$0")
root=$(dirname "$(dirname "$script")")
[[ $(id -u) == 0 ]]
if [[ $# == 0 || ( $# == 3 && $1 == --native && $3 =~ ^[a-f0-9]{64}$ ) ]]; then
    profile=()
    if [[ $# == 3 ]]; then profile=("--native" "$2" "$3"); fi
    work=$(mktemp -d /tmp/defi-litesvm.XXXXXXXX)
    group=/sys/fs/cgroup/defi-litesvm-${work##*.}
    cleanup() {
        if [[ -d $group ]]; then
            printf 1 > "$group/cgroup.kill"
            for attempt in 1 2 3 4 5; do
                if rmdir -- "$group" 2>/dev/null; then break; fi
                sleep 0.1
            done
        fi
        rm -f -- "$work/transfer"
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
            --fork --kill-child --propagation private /bin/bash "$script" --inside "$work" "${profile[@]}"
    ) </dev/null > "$work/transfer"
    if [[ ${#profile[@]} == 0 ]]; then
        /usr/bin/python3.12 -I -S -B "$root/tools/litesvm_stage.py" publish "$work/transfer"
    else
        /usr/bin/python3.12 -I -S -B "$root/tools/solana_native_stage.py" publish "$work/transfer" "${profile[1]}" "${profile[2]}"
    fi
    exit
fi
[[ ( $# == 2 || ( $# == 5 && $3 == --native && $5 =~ ^[a-f0-9]{64}$ ) ) && $1 == --inside && $2 =~ ^/tmp/defi-litesvm\.[a-zA-Z0-9]{8}$ ]]
jail=$2/root
mount -t tmpfs -o size=3584m,nodev,nosuid tmpfs "$jail"
mkdir -p "$jail/"{app/src,app/.cargo,archives,bin,dev,lib64,proc,rust,scratch,vendor,usr/lib/x86_64-linux-gnu}
ln -s usr/lib "$jail/lib"
ln -s ../lib/x86_64-linux-gnu/ld-linux-x86-64.so.2 "$jail/lib64/ld-linux-x86-64.so.2"
ln -s scratch "$jail/tmp"
touch "$jail/dev/null"
mount --bind /dev/null "$jail/dev/null"
mount -t proc -o nosuid,nodev,noexec,hidepid=2,subset=pid proc "$jail/proc"
/usr/bin/python3.12 -I -S -B "$root/tools/litesvm_stage.py" stage "$jail"
binary=local-system-transfer
if [[ $# == 5 ]]; then
    /usr/bin/python3.12 -I -S -B "$root/tools/solana_native_stage.py" stage "$jail" "$4" "$5"
    binary=educational-solana-native
fi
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
if [[ $# == 5 ]]; then
    isolated cargo metadata --config /app/.cargo/config.toml --manifest-path /app/Cargo.toml \
        --frozen --format-version 1 --filter-platform "$target" |
        /usr/bin/python3.12 -I -S -B "$root/tools/solana_native_stage.py" verify "$jail/graph.json"
else
    isolated cargo metadata --config /app/.cargo/config.toml --manifest-path /app/Cargo.toml \
        --frozen --format-version 1 --filter-platform "$target" |
        /usr/bin/python3.12 -I -S -B "$root/tools/litesvm_stage.py" verify "$jail/graph.json"
fi
isolated cargo build --config /app/.cargo/config.toml --manifest-path /app/Cargo.toml \
    --frozen --quiet --target "$target" --bin "$binary" >&2
isolated /bin/cat "/scratch/target/$target/debug/$binary"
