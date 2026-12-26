#!/bin/bash
# Separate source compiler route; original runner identities remain untouched.
set -euo pipefail
script=$(realpath -- "$0")
root=$(dirname "$(dirname "$script")")
[[ $(id -u) == 0 ]]
if [[ $# == 2 && $2 =~ ^[a-f0-9]{64}$ ]]; then
    work=$(mktemp -d /tmp/defi-native-package.XXXXXXXX)
    group=/sys/fs/cgroup/defi-native-package-${work##*.}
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
    mkdir -m 700 "$work/root" "$group"
    trap cleanup EXIT
    printf '3221225472\n' > "$group/memory.max"
    printf '0\n' > "$group/memory.swap.max"
    printf '64\n' > "$group/pids.max"
    printf '100000 100000\n' > "$group/cpu.max"
    (
        printf '%s\n' "$BASHPID" > "$group/cgroup.procs"
        exec /usr/bin/timeout --kill-after=3s 180s /usr/bin/unshare --mount --pid --ipc --net --uts \
            --fork --kill-child --propagation private /bin/bash "$script" --inside "$work" "$1" "$2"
    ) </dev/null
    exit
fi
[[ $# == 4 && $1 == --inside && $2 =~ ^/tmp/defi-native-package\.[a-zA-Z0-9]{8}$ && $4 =~ ^[a-f0-9]{64}$ ]]
jail=$2/root
mount -t tmpfs -o size=2048m,nodev,nosuid tmpfs "$jail"
mkdir -p "$jail/"{bin,dev,scratch,proc,lib64,rust,archives,usr/lib/x86_64-linux-gnu,usr/lib/python3.12}
ln -s usr/lib "$jail/lib"
ln -s ../lib/x86_64-linux-gnu/ld-linux-x86-64.so.2 "$jail/lib64/ld-linux-x86-64.so.2"
ln -s scratch "$jail/tmp"
touch "$jail/dev/null"
mount --bind /dev/null "$jail/dev/null"
mount -t proc -o nosuid,nodev,noexec,hidepid=2,subset=pid proc "$jail/proc"
chmod 1777 "$jail/scratch"
for library in x86_64-linux-gnu python3.12; do
    mount --bind "/usr/lib/$library" "$jail/usr/lib/$library"
    mount -o remount,bind,ro,nosuid,nodev "$jail/usr/lib/$library"
done
install -m 0555 /usr/bin/python3.12 "$jail/bin/python3.12"
install -m 0444 "$root/src/native_package.py" "$root/tools/native_package_entry.py" "$jail/"
/usr/bin/python3.12 -I -S -B "$root/src/native_package.py" stage "$root" "$3" "$4" "$jail/app" >&2
language=$(/usr/bin/python3.12 -I -S -B -c 'import json,sys;print(json.load(open(sys.argv[1]))["language"])' "$jail/app/native-package.json")
# Only the recorder supervisor reads grading cases. Compiler/runtime UIDs cannot.
chmod 0400 "$jail/app/cases.json"
linker=()
if [[ $language == go ]]; then
    archive=$root/tools/vault-runtime/go-analysis-1.27.5.tar.gz
    printf '%s  %s\n' b204409fa5a3297d40a73522616ecc20eeaacdf6df219771c5f487f7d68f6bba "$archive" | sha256sum --check --status
    tar --no-same-owner --no-same-permissions -xzf "$archive" -C "$jail"
    /usr/bin/python3.12 -I -S -B "$root/tools/advanced_go_headers.py" stage "$jail"
    chmod -R a-w "$jail/go"
else
    /usr/bin/python3.12 -I -S -B "$root/tools/native_package_stage.py" "$jail"
    mkdir -p "$jail/sysroot"
    for archive in "$jail/archives/"*.deb; do dpkg-deb -x "$archive" "$jail/sysroot"; done
    printf '%s  %s\n' d65a15b10cf497d212d68617f847600fd86485b9885498bf8bec63fcde37f826 "$root/tools/locks/litesvm-host.sha256" | sha256sum --check --status
    while read -r digest name; do
        printf '%s  %s\n' "$digest" "/usr/lib/x86_64-linux-gnu/$name" | sha256sum --check --status
        install -m 0555 "/usr/lib/x86_64-linux-gnu/$name" "$jail/sysroot/usr/lib/x86_64-linux-gnu/$name"
    done < "$root/tools/locks/litesvm-host.sha256"
    ln -s usr/lib "$jail/sysroot/lib"
    mkdir -p "$jail/sysroot/lib64"
    ln -s ../usr/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2 "$jail/sysroot/lib64/ld-linux-x86-64.so.2"
    for tool in cc gcc; do ln -s x86_64-linux-gnu-gcc-13 "$jail/sysroot/usr/bin/$tool"; done
    for tool in as ar ld ranlib; do ln -s "x86_64-linux-gnu-$tool" "$jail/sysroot/usr/bin/$tool"; done
    restore() {
        local stem="$1-1.92.0-x86_64-unknown-linux-gnu" component=$2 digest=$3
        shift 3
        local paths=()
        for path in "$@"; do paths+=("$stem/$component/$path"); done
        local archive=$root/rust-download/$stem.tar.xz
        printf '%s  %s\n' "$digest" "$archive" | sha256sum --check --status
        tar -xJf "$archive" --no-same-owner --no-same-permissions -C "$jail/rust" --strip-components=2 "${paths[@]}"
    }
    restore rustc rustc 78b2dd9c6b1fcd2621fa81c611cf5e2d6950690775038b585c64f364422886e0 bin lib
    restore rust-std rust-std-x86_64-unknown-linux-gnu 5f106805ed86ebf8df287039e53a45cf974391ef4d088c2760776b05b8e48b5d lib
    chmod -R a-w "$jail/rust"
    chmod -R a-w "$jail/sysroot"
    linker=(/sysroot/usr/bin/x86_64-linux-gnu-gcc-13)
fi
chmod a-w "$jail"
exec /usr/bin/env -i /usr/bin/prlimit --cpu=120:120 --as=12884901888:12884901888 \
    --fsize=67108864:67108864 --nofile=128:128 --core=0:0 -- \
    /usr/bin/setpriv --no-new-privs /usr/sbin/chroot "$jail" \
    /bin/python3.12 -I -S -B /native_package_entry.py "$4" "${linker[@]}"
