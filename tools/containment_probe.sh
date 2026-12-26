#!/bin/sh
# Trusted one-shot probe. Deliberately has no user-selected executable or input.
set -eu
script=$(realpath -- "$0")
if [ "${1-}" = '--inside' ] && [ "$#" -eq 2 ]; then
    work=$2
    mount -t tmpfs -o size=8m,nodev,nosuid tmpfs "$work/root"
    jail=$work/root
    mkdir -m 755 "$jail/input"
    mkdir -m 1777 "$jail/scratch"
    install -m 0555 "$(dirname "$script")/containment_probe_linux_amd64" "$jail/probe"
    printf '%s\n' '{"assets":12,"liabilities":12}' >"$jail/input/ledger.json"
    chmod 0444 "$jail/input/ledger.json"
    exec /usr/bin/env -i /usr/bin/prlimit --cpu=2:2 --as=1610612736:1610612736 \
        --fsize=65536:65536 --nofile=64:64 --nproc=32:32 --core=0:0 -- \
        /usr/bin/setpriv --no-new-privs /usr/sbin/chroot --userspec=65534:65534 \
        --groups=65534 "$jail" /probe "$work/canary"
fi

[ "$#" -eq 0 ]
[ "$(id -u)" -eq 0 ]
work=$(mktemp -d /tmp/defi-containment.XXXXXXXX)
trap 'rm -f -- "$work/canary"; rmdir -- "$work/root" "$work"' EXIT
mkdir -m 700 "$work/root"
printf 'synthetic-host-canary\n' >"$work/canary"
DEFI_TEST_HOST_CANARY=synthetic /usr/bin/timeout --kill-after=1s 8s \
    /usr/bin/unshare --mount --pid --ipc --net --uts --fork --kill-child --propagation private \
    /bin/sh "$script" --inside "$work"
