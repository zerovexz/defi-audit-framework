#!/bin/bash
# New source/SBF route, independent from the original native System Program identities.
set -euo pipefail
script=$(realpath -- "$0")
root=$(dirname "$(dirname "$script")")
[[ $(id -u) == 0 ]]
if [[ $# == 2 && $2 =~ ^[a-f0-9]{64}$ ]]; then
    work=$(mktemp -d /tmp/defi-sbf-build.XXXXXXXX)
    group=/sys/fs/cgroup/defi-sbf-build-${work##*.}
    cleanup() {
        if [[ -d $group ]]; then
            printf 1 > "$group/cgroup.kill"
            for attempt in 1 2 3 4 5; do if rmdir -- "$group" 2>/dev/null; then break; fi; sleep 0.1; done
        fi
        rmdir -- "$work/root" "$work"
    }
    mkdir -m 700 "$work/root" "$group";trap cleanup EXIT
    printf '2147483648\n' > "$group/memory.max";printf 0 > "$group/memory.swap.max"
    printf 32 > "$group/pids.max";printf '100000 100000\n' > "$group/cpu.max"
    (
        printf '%s\n' "$BASHPID" > "$group/cgroup.procs"
        exec /usr/bin/timeout --kill-after=3s 80s /usr/bin/unshare --mount --pid --ipc --net --uts \
            --fork --kill-child --propagation private /bin/bash "$script" --inside "$work" "$1" "$2"
    ) </dev/null
    exit
fi
[[ $# == 4 && $1 == --inside && $2 =~ ^/tmp/defi-sbf-build\.[a-zA-Z0-9]{8}$ && $4 =~ ^[a-f0-9]{64}$ ]]
jail=$2/root
mount -t tmpfs -o size=128m,nodev,nosuid tmpfs "$jail"
mkdir -p "$jail/"{app,bin,dev,proc,scratch,sdk,usr/lib/x86_64-linux-gnu,usr/lib/python3.12,lib64}
ln -s usr/lib "$jail/lib";ln -s ../lib/x86_64-linux-gnu/ld-linux-x86-64.so.2 "$jail/lib64/ld-linux-x86-64.so.2"
ln -s scratch "$jail/tmp";touch "$jail/dev/null";mount --bind /dev/null "$jail/dev/null"
mount -t proc -o nosuid,nodev,noexec,hidepid=2,subset=pid proc "$jail/proc"
for library in x86_64-linux-gnu python3.12; do
    mount --bind "/usr/lib/$library" "$jail/usr/lib/$library"
    mount -o remount,bind,ro,nosuid,nodev "$jail/usr/lib/$library"
done
mount --bind /opt/defi-advanced-sbf-1.58 "$jail/sdk"
mount -o remount,bind,ro,nosuid,nodev "$jail/sdk"
install -m 0555 /usr/bin/python3.12 "$jail/bin/python3.12"
/usr/bin/python3.12 -I -S -B "$root/tools/sbf_source_stage.py" "$3" "$4" "$jail/app"
install -m 0444 "$root/tools/sbf_compile_entry.py" "$jail/entry.py"
chmod 1777 "$jail/scratch";chmod -R a-w "$jail/app"
exec /usr/bin/env -i /usr/bin/prlimit --cpu=60:60 --as=4294967296:4294967296 --fsize=16777216:16777216 \
    --nofile=64:64 --core=0:0 -- /usr/bin/setpriv --no-new-privs \
    /usr/sbin/chroot --userspec=65534:65534 --groups=65534 "$jail" /bin/python3.12 -I -S -B /entry.py
