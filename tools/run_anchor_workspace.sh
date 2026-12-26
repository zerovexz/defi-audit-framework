#!/bin/bash
# Isolated metadata and host-runtime qualification for the release-locked Anchor probe.
set -euo pipefail
script=$(realpath -- "$0")
root=$(dirname "$(dirname "$script")")
[[ $(id -u) == 0 ]]
if [[ $# == 4 || $# == 5 ]]; then
    work=$(mktemp -d /tmp/defi-anchor-work.XXXXXXXX)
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
[[ $1 == --inside && $2 =~ ^/tmp/defi-anchor-work\.[a-zA-Z0-9]{8}$ && $5 =~ ^[a-f0-9]{64}$ ]]
[[ ( $# == 6 && ( $3 == metadata || ( $3 == resolve && $6 == draft ) ) ) || ( $# == 7 && $3 == qualify && $7 =~ ^[a-f0-9]{64}$ ) ]]
manifest=$4
pin=$5
lock=$6
stage="$root/tools/anchor_workspace.py"
jail=$2/root
mount -t tmpfs -o size=3584m,nodev,nosuid tmpfs "$jail"
mkdir -p "$jail/"{app/src,app/.cargo,archives,bin,dev,lib64,proc,rust,scratch,vendor,usr/lib/x86_64-linux-gnu}
ln -s usr/lib "$jail/lib"
ln -s ../lib/x86_64-linux-gnu/ld-linux-x86-64.so.2 "$jail/lib64/ld-linux-x86-64.so.2"
ln -s scratch "$jail/tmp"
touch "$jail/dev/null"
mount --bind /dev/null "$jail/dev/null"
mount -t proc -o nosuid,nodev,noexec,hidepid=2,subset=pid proc "$jail/proc"
/usr/bin/python3.12 -I -S -B "$stage" stage "$manifest" "$pin" "$jail" "$lock"
for archive in "$jail/archives/"*.deb; do dpkg-deb -x "$archive" "$jail"; done
while read -r digest name; do
    install -m 0555 "/usr/lib/x86_64-linux-gnu/$name" "$jail/usr/lib/x86_64-linux-gnu/$name"
done < "$jail/host.sha256"
(cd "$jail/usr/lib/x86_64-linux-gnu" && sha256sum --check --status "$jail/host.sha256")
for tool in cc gcc; do ln -s x86_64-linux-gnu-gcc-13 "$jail/usr/bin/$tool"; done
for tool in as ar ld ranlib; do ln -s "x86_64-linux-gnu-$tool" "$jail/usr/bin/$tool"; done
install -m 0555 /usr/bin/cat "$jail/bin/cat"
mkdir "$jail/sdk"
mount --bind /opt/defi-advanced-sbf-1.58 "$jail/sdk"
mount -o remount,bind,ro,nosuid,nodev "$jail/sdk"
chmod -R a-w "$jail/"{anchor-lang-0.32.1,app,bin,rust,usr,vendor,archives}
chmod 1777 "$jail/scratch"
target=sbpfv1-solana-solana
isolated() {
    /usr/bin/env -i PATH=/sdk/rust/bin:/sdk/llvm/bin:/usr/bin:/bin HOME=/scratch TMPDIR=/scratch \
        CARGO_NET_OFFLINE=true CARGO_HOME=/scratch/cargo CARGO_TARGET_DIR=/scratch/target \
        CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_BUILD_JOBS=1 CARGO_TERM_COLOR=never \
        RUSTC=/sdk/rust/bin/rustc CC=/usr/bin/gcc AR=/usr/bin/ar LANG=C.UTF-8 \
        /usr/bin/prlimit --cpu=360:360 --as=4294967296:4294967296 --nofile=256:256 \
        --fsize=134217728:134217728 --core=0:0 -- /usr/bin/setpriv --no-new-privs \
        /usr/sbin/chroot --userspec=65534:65534 --groups=65534 "$jail" "$@"
}
if [[ $3 == resolve ]]; then
    chown 65534:65534 "$jail/app" "$jail/app/Cargo.lock"
    chmod u+w "$jail/app" "$jail/app/Cargo.lock"
    isolated cargo metadata --config /app/.cargo/config.toml --manifest-path /app/Cargo.toml \
        --offline --format-version 1 --filter-platform "$target" >/dev/null
    /usr/bin/python3.12 -I -S -B "$stage" lock "$manifest" "$pin" "$jail/app/Cargo.lock"
    exit
fi
approval=''
if [[ $3 == qualify ]]; then approval=$7; fi
isolated cargo metadata --config /app/.cargo/config.toml --manifest-path /app/Cargo.toml \
    --frozen --format-version 1 --filter-platform "$target" |
    /usr/bin/python3.12 -I -S -B "$stage" review "$manifest" "$pin" "$lock" "$approval"
if [[ $3 == qualify ]]; then
    members=$(/usr/bin/python3.12 -I -S -B "$stage" members "$manifest" "$pin")
    while read -r member; do
        [[ $member =~ ^[a-z][a-z0-9-]{0,40}$ ]]
        isolated cargo build --config /app/.cargo/config.toml --manifest-path /app/Cargo.toml \
            --package "$member" --frozen --quiet --release --target "$target" --message-format json |
            /usr/bin/python3.12 -I -S -B "$stage" artifact "$manifest" "$pin" "$jail" "$member"
    done <<< "$members"
fi
