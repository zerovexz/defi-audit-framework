#!/bin/bash
# Separate loaded-ELF route; no network or host filesystem is exposed to the observer.
set -euo pipefail
script=$(realpath -- "$0");root=$(dirname "$(dirname "$script")")
[[ $(id -u) == 0 ]]
if [[ $# == 1 && $1 =~ ^[a-f0-9]{64}$ ]]; then
    work=$(mktemp -d /tmp/defi-advanced-sbf.XXXXXXXX)
    group=/sys/fs/cgroup/defi-advanced-sbf-${work##*.}
    cleanup() {
        if [[ -d $group ]]; then
            printf 1 > "$group/cgroup.kill"
            for attempt in 1 2 3 4 5;do if rmdir -- "$group" 2>/dev/null;then break;fi;sleep 0.1;done
        fi
        rm -f -- "$work/canary";rmdir -- "$work/root" "$work"
    }
    mkdir -m 700 "$work/root" "$group";printf 'host-only\n' > "$work/canary";trap cleanup EXIT
    printf 1073741824 > "$group/memory.max";printf 0 > "$group/memory.swap.max"
    printf 32 > "$group/pids.max";printf '100000 100000\n' > "$group/cpu.max"
    (
        printf '%s\n' "$BASHPID" > "$group/cgroup.procs"
        exec /usr/bin/timeout --kill-after=2s 60s /usr/bin/unshare --mount --pid --ipc --net --uts \
            --fork --kill-child --propagation private /bin/bash "$script" --inside "$work" "$1"
    ) </dev/null
    exit
fi
[[ $# == 3 && $1 == --inside && $2 =~ ^/tmp/defi-advanced-sbf\.[a-zA-Z0-9]{8}$ && $3 =~ ^[a-f0-9]{64}$ ]]
jail=$2/root
mount -t tmpfs -o size=256m,nodev,nosuid tmpfs "$jail"
mkdir -p "$jail/"{bin,dev,scratch,lib64,usr/lib/x86_64-linux-gnu,usr/lib/python3.12}
ln -s usr/lib "$jail/lib";ln -s ../lib/x86_64-linux-gnu/ld-linux-x86-64.so.2 "$jail/lib64/ld-linux-x86-64.so.2"
ln -s scratch "$jail/tmp";touch "$jail/dev/null";mount --bind /dev/null "$jail/dev/null"
for library in x86_64-linux-gnu python3.12;do
    mount --bind "/usr/lib/$library" "$jail/usr/lib/$library"
    mount -o remount,bind,ro,nosuid,nodev "$jail/usr/lib/$library"
done
install -m 0555 /usr/bin/python3.12 "$jail/bin/python3.12"
install -m 0444 "$root/tools/advanced_sbf_worker.py" "$jail/worker.py"
/usr/bin/python3.12 -I -S -B "$root/tools/advanced_sbf_assurance.py" stage "$jail" "$3"
chmod 1777 "$jail/scratch";chmod a-w "$jail" "$jail/bin"
exec /usr/bin/env -i /usr/bin/prlimit --cpu=35:35 --as=4294967296:4294967296 \
    --fsize=262144:262144 --nofile=64:64 --core=0:0 -- /usr/bin/setpriv --no-new-privs \
    /usr/sbin/chroot --userspec=65534:65534 --groups=65534 "$jail" \
    /bin/python3.12 -I -S -B /worker.py "$2/canary"
