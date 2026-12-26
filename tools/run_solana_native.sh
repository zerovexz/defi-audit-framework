#!/bin/bash
# Execute a separately built educational native processor with no host files or network.
set -euo pipefail
script=$(realpath -- "$0")
root=$(dirname "$(dirname "$script")")
[[ $(id -u) == 0 ]]
if [[ $# == 2 && $2 =~ ^[a-f0-9]{64}$ ]]; then
    work=$(mktemp -d /tmp/defi-native-svm.XXXXXXXX)
    group=/sys/fs/cgroup/defi-native-svm-${work##*.}
    cleanup() {
        if [[ -d $group ]]; then
            printf 1 > "$group/cgroup.kill"
            for attempt in 1 2 3 4 5; do
                if rmdir -- "$group" 2>/dev/null; then break; fi
                sleep 0.1
            done
        fi
        rm -f -- "$work/canary"
        rmdir -- "$work/root" "$work"
    }
    mkdir -m 700 "$work/root"
    printf 'host-only-canary\n' > "$work/canary"
    trap cleanup EXIT
    mkdir "$group"
    printf '1073741824\n' > "$group/memory.max"
    printf '0\n' > "$group/memory.swap.max"
    printf '32\n' > "$group/pids.max"
    printf '100000 100000\n' > "$group/cpu.max"
    (
        printf '%s\n' "$BASHPID" > "$group/cgroup.procs"
        exec /usr/bin/timeout --kill-after=1s 20s /usr/bin/unshare --mount --pid --ipc --net --uts \
            --fork --kill-child --propagation private /bin/bash "$script" --inside "$work" "$1" "$2"
    ) </dev/null
    exit
fi
[[ $# == 4 && $1 == --inside && $2 =~ ^/tmp/defi-native-svm\.[a-zA-Z0-9]{8}$ && $4 =~ ^[a-f0-9]{64}$ ]]
work=$2
jail=$work/root
mount -t tmpfs -o size=256m,nodev,nosuid tmpfs "$jail"
mkdir -p "$jail/"{bin,dev,scratch,usr/lib/x86_64-linux-gnu,usr/lib/python3.12,lib64}
ln -s usr/lib "$jail/lib"
ln -s ../lib/x86_64-linux-gnu/ld-linux-x86-64.so.2 "$jail/lib64/ld-linux-x86-64.so.2"
ln -s scratch "$jail/tmp"
touch "$jail/dev/null"
chmod 666 "$jail/dev/null"
chmod 1777 "$jail/scratch"
for lib in x86_64-linux-gnu python3.12; do
    mount --bind "/usr/lib/$lib" "$jail/usr/lib/$lib"
    mount -o remount,bind,ro,nosuid,nodev "$jail/usr/lib/$lib"
done
install -m 0555 /usr/bin/python3.12 "$jail/bin/python3.12"
install -m 0444 "$root/tools/solana_native_worker.py" "$jail/worker.py"
/usr/bin/python3.12 -I -S -B "$root/tools/solana_native_stage.py" runtime "$jail" "$3" "$4"
exec /usr/bin/env -i /usr/bin/prlimit --cpu=10:10 --as=4294967296:4294967296 \
    --fsize=262144:262144 --nofile=64:64 --core=0:0 -- \
    /usr/bin/setpriv --no-new-privs /usr/sbin/chroot --userspec=65534:65534 \
    --groups=65534 "$jail" /bin/python3.12 -I -S -B /worker.py "$work/canary"
