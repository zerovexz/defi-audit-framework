#!/bin/bash
set -euo pipefail
script=$(realpath -- "$0")
root=$(dirname "$(dirname "$script")")
[[ $(id -u) == 0 ]]
if [[ $# == 0 ]]; then
    work=$(mktemp -d /tmp/defi-reserve-proof.XXXXXXXX)
    trap 'rmdir -- "$work"' EXIT
    timeout --kill-after=2s 40s unshare --mount --pid --ipc --net --uts \
        --fork --kill-child --propagation private /bin/bash "$script" "$work" </dev/null
    exit
fi
[[ $# == 1 && $1 =~ ^/tmp/defi-reserve-proof\.[a-zA-Z0-9]{8}$ ]]
jail=$1
mount -t tmpfs -o size=220m,nodev,nosuid tmpfs "$jail"
mkdir -p "$jail/"{bin,lib64,usr/lib/x86_64-linux-gnu}
ln -s usr/lib "$jail/lib"
ln -s ../lib/x86_64-linux-gnu/ld-linux-x86-64.so.2 "$jail/lib64/ld-linux-x86-64.so.2"
mount --bind /usr/lib/x86_64-linux-gnu "$jail/usr/lib/x86_64-linux-gnu"
mount -o remount,bind,ro,nosuid,nodev "$jail/usr/lib/x86_64-linux-gnu"
printf '%s  %s\n' \
    6e69cfd8fa893f8e98ed18df3679801742e1ac9ee2c830b7f696b42aa0a3eb8f "$root/fixtures/reserve-settlement/settlement.smt2" \
    1bfaf5bbe81fd0b7800500ee08eef426aaabe18f8b9c4c4c32adffcd72f86cd5 "$root/tools/vault-runtime/z3" \
    59ee687791aefec741235c5809616e81301b56f5c05077d52e29ddfbd5cced1d "$root/tools/vault-runtime/cvc5-1.5.0" |
    sha256sum --check --status
install -m 0555 "$root/tools/vault-runtime/z3" "$jail/bin/z3"
install -m 0555 "$root/tools/vault-runtime/cvc5-1.5.0" "$jail/bin/cvc5"
install -m 0444 "$root/fixtures/reserve-settlement/settlement.smt2" "$jail/settlement.smt2"
chmod a-w "$jail" "$jail/bin"
isolated() {
    env -i prlimit --cpu=10:10 --as=1073741824:1073741824 --nofile=64:64 --core=0:0 -- \
        /usr/bin/setpriv --no-new-privs /usr/sbin/chroot --userspec=65534:65534 --groups=65534 "$jail" "$@"
}
for solver in z3 cvc5; do
    if [[ $solver == z3 ]]; then
        result=$(isolated /bin/z3 -T:10 -smt2 /settlement.smt2)
    else
        result=$(isolated /bin/cvc5 --incremental --lang=smt2 --tlimit=10000 /settlement.smt2)
    fi
    printf '%s\n%s\n' "$solver" "$result"
    [[ $result == $'sat\nunsat\nsat\nunsat\nsat\nunsat\nsat\nunsat' ]]
done
