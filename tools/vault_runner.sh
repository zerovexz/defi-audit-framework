#!/bin/sh
# Trusted launcher for the fixed, project-owned Solidity fixture.
set -eu
script=$(realpath -- "$0")
root=$(dirname "$(dirname "$script")")
case "${1-}" in
    verify|invalid|probe|delay|model|models|sequence|erc4626|lending|amm|engine-check|package) mode=$1 ;;
    *) exit 2 ;;
esac

if [ "${2-}" = '--inside' ]; then
    case "$mode" in
        models) [ "$#" -eq 5 ] || [ "$#" -eq 7 ] ;;
        package) [ "$#" -eq 5 ] ;;
        *) [ "$#" -eq 3 ] ;;
    esac
    work=$3
    jail=$work/root
    jail_size=256m
    if [ "$mode" = models ] && [ "$5" = clippy ]; then jail_size=768m; fi
    mount -t tmpfs -o size="$jail_size",nodev,nosuid tmpfs "$jail"
    mkdir -p "$jail/bin" "$jail/dev" "$jail/scratch" "$jail/fixture/src" "$jail/fixture/test" \
        "$jail/usr/lib/x86_64-linux-gnu" "$jail/usr/lib/python3.12" "$jail/lib64" "$jail/packages"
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
    install -m 0444 "$root/tools/vault_worker.py" "$jail/worker.py"
    if [ "$mode" = models ]; then
        if [ "$#" -eq 7 ]; then
            /usr/bin/python3.12 -I -S -B "$root/src/model_scope.py" "$root" "$4" "$5" "$jail/models" "$6" "$7"
        else
            /usr/bin/python3.12 -I -S -B "$root/src/model_scope.py" "$root" "$4" "$5" "$jail/models"
        fi
        install -m 0444 "$root/src/native_cases.py" "$jail/native_cases.py"
        install -m 0444 "$root/tools/model_worker.py" "$root/tools/defensive_models.py" "$root/tools/amm_worker.py" "$jail/"
        install -m 0444 "$root/tools/deep_models.py" "$root/tools/r1cs_reference.py" "$jail/"
        install -m 0444 "$root/tools/tlc_worker.py" "$root/tools/native_parity.py" "$root/tools/proof_worker.py" "$jail/"
        install -m 0444 "$root/tools/nested_layout.py" "$jail/"
        install -m 0444 "$root/tools/native_batch_worker.py" "$root/tools/receipt_worker.py" "$jail/"
        install -m 0444 "$root/tools/spec_assurance.py" "$root/tools/proof_framing_worker.py" "$jail/"
        install -m 0444 "$root/tools/scribble_worker.py" "$root/tools/receipt_restart_worker.py" "$jail/"
        install -m 0444 "$root/tools/alloy_worker.py" "$root/tools/vyper_worker.py" "$jail/"
        install -m 0444 "$root/tools/reference_proof_worker.py" "$root/tools/reserve_worker.py" "$root/tools/salib_worker.py" "$root/tools/hevm_worker.py" "$jail/"
        install -m 0444 "$root/tools/evmone_worker.py" "$root/tools/curve_fee_worker.py" "$root/tools/go_static_worker.py" "$jail/"
        install -m 0444 "$root/tools/phase26_engines.py" "$root/tools/phase26_entry.py" "$root/tools/geth_state_worker.py" "$jail/"
        install -m 0444 "$root/fixtures/layout/Layout.sol" "$jail/models/Layout.sol"
        install -m 0444 "$root/fixtures/constraints/Conservation.circom" "$root/fixtures/constraints/Assertions.sol" "$jail/models/"
        if [ -f "$jail/models/payout-mutation.selected" ]; then
            install -m 0444 "$root/tools/payout_mutation_worker.py" "$jail/payout_mutation_worker.py"
        fi
        if [ -f "$jail/models/mutmut.selected" ]; then
            install -m 0444 "$root/tools/mutmut_worker.py" "$root/tools/mutmut_entry.py" "$jail/"
            bundle=$root/tools/vault-runtime/mutmut-3.10.0.tar
            if [ -f "$bundle" ]; then
                install -m 0444 "$bundle" "$jail/runtime.tar"
                install -m 0444 "$root/tools/locks/mutmut-3.10.0.json" "$jail/runtime.json"
                printf '%s  %s\n' 2536f5745159fb6834ba20c49856ff7f9c2bc2919410ed1383d6452c952b272c "$jail/runtime.tar" \
                    0d8cb049026b6864877bf0738c93c45d0ba9bb7f04d5aee95f0db59dc3ab7014 "$jail/runtime.json" | sha256sum --check --status
                mkdir "$jail/packages/mutmut"
                tar --no-same-owner --no-same-permissions -xf "$jail/runtime.tar" -C "$jail/packages/mutmut"
                chmod -R a-w "$jail/packages/mutmut"
            fi
        fi
        pin_runtime() {
            if [ -f "$jail/models/$1.selected" ] && [ -f "$root/tools/vault-runtime/$2" ] &&
                [ ! -f "$jail/$5" ]; then
                printf '%s  %s\n' "$3" "$root/tools/vault-runtime/$2" | sha256sum --check --status
                install -m "$4" "$root/tools/vault-runtime/$2" "$jail/$5"
            fi
        }
        extract_model_bundle() {
            if [ -f "$jail/models/$1.selected" ] && [ -f "$root/tools/vault-runtime/$2" ]; then
                printf '%s  %s\n' "$3" "$root/tools/vault-runtime/$2" | sha256sum --check --status
                mkdir -p -- "$4"
                tar --no-same-owner --no-same-permissions -xzf "$root/tools/vault-runtime/$2" -C "$4"
            fi
        }
        extract_model_bundle why3 why3-1.6.0.tar.gz addc5ee4d2fcc7bdb4ed89323ae94284fcb93d54c7523b7f74b6da793ca21c55 "$jail"
        pin_runtime why3 z3 1bfaf5bbe81fd0b7800500ee08eef426aaabe18f8b9c4c4c32adffcd72f86cd5 0555 bin/z3
        extract_model_bundle ortools ortools-flow-9.15.6755.tar.gz 1f1ea37ed0aa7fc1ff83a126f268e436033566d49b3cdb9e7d33c643fffbb3ef "$jail/packages/ortools-flow"
        extract_model_bundle quint quint-node-0.35.0.tar.gz 78d8d263c8313c2444dbf25140f603c9c6cdaa07b60c386dc415476e0181a1c9 "$jail/packages/quint"
        if [ -f "$jail/models/quint.selected" ] && [ -f "$root/tools/vault-runtime/node-v24.12.0-linux-x64.tar.xz" ]; then
            node=$root/tools/vault-runtime/node-v24.12.0-linux-x64.tar.xz
            printf '%s  %s\n' bdebee276e58d0ef5448f3d5ac12c67daa963dd5e0a9bb621a53d1cefbc852fd "$node" | sha256sum --check --status
            tar -xJOf "$node" "node-v24.12.0-linux-x64/bin/node" > "$jail/bin/node"
            chmod 0555 "$jail/bin/node"
        fi
        if [ -f "$jail/models/clippy.selected" ]; then
            rust=$root/rust-download
            restore_rust() {
                component=$2
                digest=$3
                stem=$1-1.92.0-x86_64-unknown-linux-gnu
                shift 3
                archive=$rust/$stem.tar.xz
                printf '%s  %s\n' "$digest" "$archive" | sha256sum --check --status
                part=$stem/$component
                for path in "$@"; do set -- "$@" "$part/$path"; shift; done
                tar -xJf "$archive" --no-same-owner --no-same-permissions -C "$jail/rust" --strip-components=2 "$@"
            }
            if [ -f "$rust/rustc-1.92.0-x86_64-unknown-linux-gnu.tar.xz" ] &&
               [ -f "$rust/rust-std-1.92.0-x86_64-unknown-linux-gnu.tar.xz" ] &&
               [ -f "$rust/cargo-1.92.0-x86_64-unknown-linux-gnu.tar.xz" ] &&
               [ -f "$rust/clippy-1.92.0-x86_64-unknown-linux-gnu.tar.xz" ]; then
                mkdir "$jail/rust" "$jail/app" "$jail/proc"
                restore_rust rustc rustc 78b2dd9c6b1fcd2621fa81c611cf5e2d6950690775038b585c64f364422886e0 bin lib
                restore_rust rust-std rust-std-x86_64-unknown-linux-gnu 5f106805ed86ebf8df287039e53a45cf974391ef4d088c2760776b05b8e48b5d lib
                restore_rust cargo cargo e5e12be2c7126a7036c8adf573078a28b92611f5767cc9bd0a6f7c83081df103 bin
                restore_rust clippy clippy-preview 2c1bf6e7da8ec50feba03fe188fc9a744ba59e2c6ece7970c13e201d08defa9a bin
                mount -t proc -o nosuid,nodev,noexec,hidepid=2,subset=pid proc "$jail/proc"
                /usr/bin/python3.12 -I -S -B "$root/tools/clippy_policy.py" stage "$root" "$jail/app"
                install -m 0444 "$root/tools/clippy_policy.py" "$root/tools/cargo_assurance.py" "$jail/"
                chmod -R a-w "$jail/rust" "$jail/app"
            fi
        fi
        if [ -f "$jail/models/geth-evm.selected" ]; then
            pin_runtime geth-evm geth-evm-1.17.11 80059f4a313234c29efdf86b3eacb3b8abf20c432cb50a1d867f8e0f37f29ed8 0555 bin/geth-evm
            pin_runtime geth-evm forge 4f77da0810de94325734855d0ad58d70640aa8a5b2a837608ddf8c26da34355c 0555 bin/forge
            pin_runtime geth-evm solc f3e987dc6ecebd4bd350c48edcbc320b46cf9e3109bd3fc3d88f1acaf4c428f7 0555 bin/solc
            install -m 0444 "$jail/models/StateObserver.t.sol" "$jail/fixture/test/StateObserver.t.sol"
        fi
        pin_runtime layout solc f3e987dc6ecebd4bd350c48edcbc320b46cf9e3109bd3fc3d88f1acaf4c428f7 0555 bin/solc
        if [ -f "$jail/models/nested-layout.selected" ]; then
            install -m 0444 "$root/fixtures/layout/Nested.sol" "$jail/models/Nested.sol"
            pin_runtime nested-layout solc f3e987dc6ecebd4bd350c48edcbc320b46cf9e3109bd3fc3d88f1acaf4c428f7 0555 bin/solc
        fi
        pin_runtime z3 z3 1bfaf5bbe81fd0b7800500ee08eef426aaabe18f8b9c4c4c32adffcd72f86cd5 0555 bin/z3
        pin_runtime cvc5 cvc5-1.5.0 59ee687791aefec741235c5809616e81301b56f5c05077d52e29ddfbd5cced1d 0555 bin/cvc5
        pin_runtime spec-assurance z3 1bfaf5bbe81fd0b7800500ee08eef426aaabe18f8b9c4c4c32adffcd72f86cd5 0555 bin/z3
        pin_runtime spec-assurance cvc5-1.5.0 59ee687791aefec741235c5809616e81301b56f5c05077d52e29ddfbd5cced1d 0555 bin/cvc5
        pin_runtime alloy alloy-6.2.0.jar 6037cbeee0e8423c1c468447ed10f5fcf2f2743a2ffc39cb1c81f2905c0fdb9d 0444 models/alloy.jar
        pin_runtime reference-proof reference-proof 2d11e7d80cbbb9653e95414460e79e732bed0546da112445d4682503367587dc 0555 bin/reference-proof
        pin_runtime hevm hevm-0.58.0 7d6da60cfaa5cfe326cef8e4dffc1fb66595c60a325d86921f393bbf5cea275c 0555 bin/hevm
        if [ -f "$jail/models/evmone.selected" ]; then
            mkdir "$jail/evmone"
            pin_runtime evmone evmone-0.26.0 5c4979c8e4a2cfdab2245a0be0edb67a41f3f258ae57950982f7f7c5e861e051 0555 bin/evmone
            pin_runtime evmone evmone-lib-0.26 cfed744541257cb5b004cbce26aac63af2214e24be42dab77d4e473fc595bbbd 0444 evmone/libevmone.so.0.26
            pin_runtime evmone solc f3e987dc6ecebd4bd350c48edcbc320b46cf9e3109bd3fc3d88f1acaf4c428f7 0555 bin/solc
            pin_runtime evmone forge 4f77da0810de94325734855d0ad58d70640aa8a5b2a837608ddf8c26da34355c 0555 bin/forge
        fi
        pin_runtime hevm z3 1bfaf5bbe81fd0b7800500ee08eef426aaabe18f8b9c4c4c32adffcd72f86cd5 0555 bin/z3
        if [ -f "$jail/models/hevm.selected" ]; then
            mkdir -p "$jail/hevm/bin"
            install -m 0444 "$root/tools/hevm_launch.py" "$jail/hevm/launch.py"
            install -m 0555 "$root/tools/hevm_launch.py" "$jail/hevm/bin/sh"
        fi
        if [ -f "$jail/models/curvesim.selected" ]; then
            runtime=$root/tools/vault-runtime/curvesim-0.5.0.tar.gz
            if [ -f "$runtime" ]; then
                printf '%s  %s\n' 4bfde6c7d9ccfefece5ab6812c12324e045fc86b7beccb2685d50991533ff688 \
                    "$runtime" | sha256sum --check --status
                tar --no-same-owner --no-same-permissions -xzf "$runtime" -C "$jail/packages"
                chmod -R a-w "$jail/packages/curvesim"
                install -m 0444 "$root/tools/curve_fee_entry.py" "$jail/curve_fee_entry.py"
            fi
        fi
        if [ -f "$jail/models/scipy.selected" ] || [ -f "$jail/models/salib.selected" ]; then
            runtime=$root/tools/vault-runtime/scipy-1.16.3.tar.gz
            if [ -f "$runtime" ]; then
                printf '%s  %s\n' 42ce5547bf2239d8ebf507547d9ef6cd82ea4ee1277f1125f9cca015e1eb0dd2 \
                    "$runtime" | sha256sum --check --status
                tar --no-same-owner --no-same-permissions -xzf "$runtime" -C "$jail/packages"
                chmod -R a-w "$jail/packages/scipy"
                if [ -f "$jail/models/scipy.selected" ]; then
                    install -m 0444 "$root/tools/scipy_reserve.py" "$jail/scipy_reserve.py"
                fi
                if [ -f "$jail/models/salib.selected" ]; then
                    salib=$root/tools/vendor/salib-1.5.2/sobol_estimators.py
                    printf '%s  %s\n' 69acf58b206320d27cfac7a410a3656e975e023791a4dba165ee75e2351d7db6 "$salib" | sha256sum --check --status
                    mkdir "$jail/packages/salib"
                    install -m 0444 "$salib" "$jail/packages/salib/sobol_estimators.py"
                    install -m 0444 "$root/tools/salib_entry.py" "$jail/salib_entry.py"
                fi
            fi
        fi
        if [ -f "$jail/models/vyper.selected" ] || [ -f "$jail/models/vyper-admitted.selected" ]; then
            runtime=$root/tools/vault-runtime/vyper-0.4.3.tar.gz
            if [ -f "$runtime" ]; then
                printf '%s  %s\n' e8bc4d971400f6b73b8f495bda956a7ee27d386f3034124de3c31d8eecc05df2 \
                    "$runtime" | sha256sum --check --status
                tar --no-same-owner --no-same-permissions -xzf "$runtime" -C "$jail/packages"
                chmod -R a-w "$jail/packages/vyper"
                install -m 0444 "$root/tools/vyper_entry.py" "$jail/vyper_entry.py"
                if [ -f "$jail/models/AdmittedSettlement.json" ]; then
                    install -m 0444 "$root/tools/vyper_settlement_worker.py" "$jail/vyper_settlement_worker.py"
                fi
            fi
        fi
        pin_runtime vyper solc f3e987dc6ecebd4bd350c48edcbc320b46cf9e3109bd3fc3d88f1acaf4c428f7 0555 bin/solc
        pin_runtime vyper forge 4f77da0810de94325734855d0ad58d70640aa8a5b2a837608ddf8c26da34355c 0555 bin/forge
        pin_runtime vyper-admitted solc f3e987dc6ecebd4bd350c48edcbc320b46cf9e3109bd3fc3d88f1acaf4c428f7 0555 bin/solc
        pin_runtime vyper-admitted forge 4f77da0810de94325734855d0ad58d70640aa8a5b2a837608ddf8c26da34355c 0555 bin/forge
        pin_runtime simpy simpy-4.1.1.whl 7c5ae380240fd2238671160e4830956f8055830a8317edf5c05e495b3823cd88 0444 packages/simpy.whl
        pin_runtime go native-ledger-go 6138d5d0b49fd7c86ed18afd0c121eafb823b68f3ff04258ca937aa5d83e4fe4 0555 bin/native-ledger-go
        pin_runtime smtchecker solc f3e987dc6ecebd4bd350c48edcbc320b46cf9e3109bd3fc3d88f1acaf4c428f7 0555 bin/solc
        pin_runtime smtchecker z3 1bfaf5bbe81fd0b7800500ee08eef426aaabe18f8b9c4c4c32adffcd72f86cd5 0555 bin/z3
        if [ -f "$jail/models/staticcheck.selected" ]; then
            runtime=$root/tools/vault-runtime/go-analysis-1.27.5.tar.gz
            if [ -f "$runtime" ]; then
                printf '%s  %s\n' b204409fa5a3297d40a73522616ecc20eeaacdf6df219771c5f487f7d68f6bba "$runtime" | sha256sum --check --status
                tar --no-same-owner --no-same-permissions -xzf "$runtime" -C "$jail"
                chmod -R a-w "$jail/go"
                # Staticcheck salts its cache with the executable digest. Supply only that identity.
                mkdir -p "$jail/proc/self"
                ln -s /bin/staticcheck "$jail/proc/self/exe"
                install -m 0444 "$root/tools/go_static_entry.py" "$jail/go_static_entry.py"
            fi
        fi
        pin_runtime staticcheck staticcheck-2026.2.2 855f918352011bddb9f85bae7354b97ba61117c1d5d7a9eb82343f2d6d1fcb95 0555 bin/staticcheck
        pin_runtime stress mpmath.whl a0b2b9fe80bbcd81a6647ff13108738cfb482d481d826cc0e02f5b35e5c88d2c 0444 packages/mpmath.whl
        pin_runtime rust native-ledger-rust 25f8f09298ddec4d17b0d24abddc6412fe0d614d4c614ca55c6a071cf9491b8c 0555 bin/native-ledger-rust
        pin_runtime parity native-ledger-go 6138d5d0b49fd7c86ed18afd0c121eafb823b68f3ff04258ca937aa5d83e4fe4 0555 bin/native-ledger-go
        pin_runtime parity native-ledger-rust 25f8f09298ddec4d17b0d24abddc6412fe0d614d4c614ca55c6a071cf9491b8c 0555 bin/native-ledger-rust
        if [ -f "$jail/models/litesvm.selected" ]; then
            install -m 0444 "$root/tools/litesvm_worker.py" "$jail/"
            pin_runtime litesvm litesvm-system-transfer 5b6fa35a8e43c85faa7b75e124e9064bec2dd9f23a2d9ab1ccd6fde14c51e0c6 0555 bin/litesvm-system-transfer
        fi
        pin_runtime circuit circom-2.2.3 85342c7ff332d948df7c0c50ecf201e6129349aef550ce873f3c811b79fe53a3 0555 bin/circom
        if [ -f "$jail/models/circom-proof.selected" ]; then
            install -m 0444 "$root/tools/circom_proof_worker.py" "$jail/"
            pin_runtime circom-proof circom-groth16 6c056d25171b53d289aa505e8f3db105b788ebfbef644defe8eb062e7b41f4f5 0555 bin/circom-groth16
            pin_runtime circom-proof circom-replay 23d2c850ded079ff18e60d95d2439360e73c549b6abb9b08226ed646d733c970 0555 bin/circom-replay
        fi
        pin_runtime gnark gnark-proof 15b514c87ad5d1503c55ab965819eef6c863537967b6c4411feefa5be792732f 0555 bin/gnark-proof
        pin_runtime gnark-framing gnark-framing 76bff529e83fd28155760d0aeea9fbd5c0c55d76a6f5d0c6d19eb8f8a203d695 0555 bin/gnark-framing
        pin_runtime native-batch native-batch-go 444d4e56025f51562f2a7536a897324b701b9c129b1e37b66f8ddc9036b368f0 0555 bin/native-batch-go
        pin_runtime native-batch native-batch-rust 71781eacba46a55e7fd5dc8e2dcc804fd8bec635faa6c4d0ee3e8fe21ddf100c 0555 bin/native-batch-rust
        pin_runtime native-admitted native-batch-go 444d4e56025f51562f2a7536a897324b701b9c129b1e37b66f8ddc9036b368f0 0555 bin/native-batch-go
        pin_runtime native-admitted native-batch-rust 71781eacba46a55e7fd5dc8e2dcc804fd8bec635faa6c4d0ee3e8fe21ddf100c 0555 bin/native-batch-rust
        if [ -f "$jail/models/receipt-replay.selected" ] || [ -f "$jail/models/receipt-restart.selected" ]; then
            install -m 0444 "$root/tools/receipt_lab.py" "$jail/"
        fi
        if [ -f "$jail/models/scribble.selected" ]; then
            runtime=$root/tools/vault-runtime
            if [ -f "$runtime/node-v24.12.0-linux-x64.tar.xz" ] && [ -f "$runtime/scribble-0.7.10.tar.gz" ] &&
                [ -f "$runtime/solc-0.8.29" ] && [ -f "$runtime/forge" ]; then
                printf '%s  %s\n' \
                    bdebee276e58d0ef5448f3d5ac12c67daa963dd5e0a9bb621a53d1cefbc852fd "$runtime/node-v24.12.0-linux-x64.tar.xz" \
                    5769e4cefa13e61044a82c4402a18f8f0abc1b1948ab9fc255c52f0d8f58ddeb "$runtime/scribble-0.7.10.tar.gz" |
                    sha256sum --check --status
                pin_runtime scribble solc-0.8.29 18d418a40dc04d17656b1b5c8a7b35cfbab8942b51f38d005d5b59e8aa6637e0 0555 bin/solc-0.8.29
                tar -xJOf "$runtime/node-v24.12.0-linux-x64.tar.xz" "node-v24.12.0-linux-x64/bin/node" > "$jail/bin/node"
                chmod 0555 "$jail/bin/node"
                # Bind only the verified executable to keep the vetted Scribble closure within tmpfs.
                touch "$jail/bin/forge"
                mount --bind "$runtime/forge" "$jail/bin/forge"
                mount -o remount,bind,ro,nosuid,nodev "$jail/bin/forge"
                printf '%s  %s\n' 4f77da0810de94325734855d0ad58d70640aa8a5b2a837608ddf8c26da34355c \
                    "$jail/bin/forge" | sha256sum --check --status
                mkdir "$jail/packages/scribble"
                tar --no-same-owner --no-same-permissions -xzf "$runtime/scribble-0.7.10.tar.gz" -C "$jail/packages/scribble"
                cache=$jail/packages/scribble/node_modules/solc-typed-ast/.compiler_cache/linux-amd64
                mkdir -p "$cache"
                install -m 0444 "$root/tools/locks/scribble-solc-list.json" "$cache/list.json"
                ln -s /bin/solc-0.8.29 "$cache/solc-linux-amd64-v0.8.29+commit.ab55807c"
                chmod -R a-w "$jail/packages/scribble"
                install -m 0444 "$root/fixtures/scribble/Reserve.sol" "$jail/models/ScribbleReserve.sol"
                install -m 0444 "$root/fixtures/scribble/Observe.t.sol" "$jail/models/ScribbleObserve.t.sol"
            fi
        fi
        if [ -f "$jail/models/tlc.selected" ]; then
            pin_runtime tlc tla2tools-1.8.0.jar 28db9aefb82351b746c3d87cfab58a9c82ae704ebcc9ee7544b79e68462d6f1b 0444 models/tla2tools.jar
            install -m 0444 "$root/fixtures/settlement/AsyncSettlement.tla" "$root/fixtures/settlement/Verified.cfg" \
                "$root/fixtures/settlement/Incorrect.cfg" "$jail/models/"
        fi
        if [ -f "$jail/models/tlc.selected" ] || [ -f "$jail/models/alloy.selected" ]; then
            jre=$root/tools/vault-runtime/temurin-17.0.17-jre.tar.gz
            if [ -f "$jre" ]; then
                printf '%s  %s\n' 1c607fb19f153b23a7d62ff980eb55cff1a7d47ce565bbc44d14947c93bd33c9 \
                    "$jre" | sha256sum --check --status
                mkdir "$jail/jre"
                tar --no-same-owner --no-same-permissions --strip-components=1 -xzf "$jre" -C "$jail/jre"
                chmod -R a-w "$jail/jre"
            fi
        fi
        chmod -R a-w "$jail/models"
    fi
    if [ "$mode" = package ]; then
        /usr/bin/python3.12 -I -S -B "$root/src/package_gate.py" "$root" "$4" "$5" "$jail/package"
        install -m 0444 "$root/tools/package_worker.py" "$root/tools/amm_worker.py" "$jail/"
        install -m 0444 "$root/tools/nested_layout.py" "$root/tools/package_layout.py" "$jail/"
        if [ -f "$jail/package/.clock-source-policy" ]; then
            install -m 0444 "$root/tools/semgrep_worker.py" "$jail/semgrep_worker.py"
            runtime=$root/tools/vault-runtime
            if [ -f "$runtime/semgrep-core-1.189.0" ] && [ -f "$runtime/semgrep-libtree-sitter-0.26" ] && [ -f "$runtime/semgrep-libev-4" ]; then
                mkdir "$jail/semgrep"
                install -m 0555 /usr/bin/uname "$jail/bin/uname"
                # Semgrep core initializes its TLS library even for local rules.
                # Use one verified public distro certificate and preserve the network namespace.
                ca=/usr/share/ca-certificates/mozilla/ISRG_Root_X1.crt
                printf '%s  %s\n' 22b557a27055b33606b6559f37703928d3e4ad79f110b407d04986e1843543d1 \
                    "$ca" | sha256sum --check --status
                mkdir -p "$jail/etc/ssl/certs"
                install -m 0444 "$ca" "$jail/etc/ssl/certs/ca-certificates.crt"
                touch "$jail/bin/semgrep-core"
                mount --bind "$runtime/semgrep-core-1.189.0" "$jail/bin/semgrep-core"
                mount -o remount,bind,ro,nosuid,nodev "$jail/bin/semgrep-core"
                printf '%s  %s\n' \
                    08a0973339b67602aed31286d78b44106b5c55b882fc670c9af455aac1e6ee8b "$jail/bin/semgrep-core" \
                    a644bdc6e8d268dfecfa390944649f241d14c3a75f13e219652cae5195eef8cb "$runtime/semgrep-libtree-sitter-0.26" \
                    45d8ade6463eb2cf75810e01f86df23745dea47398d202c3e2d16e1948ef85cd "$runtime/semgrep-libev-4" |
                    sha256sum --check --status
                install -m 0444 "$runtime/semgrep-libtree-sitter-0.26" "$jail/semgrep/libtree-sitter.so.0.26"
                install -m 0444 "$runtime/semgrep-libev-4" "$jail/semgrep/libev.so.4"
            fi
        fi
        printf '%s  %s\n' 8e5ee8cc006ada718e0817edd51be74913bb3e2189cc1b7993745ab4f99acdfe \
            "$root/tools/vendor/pashov/entry_points.py" | sha256sum --check --status
        install -m 0444 "$root/tools/vendor/pashov/entry_points.py" "$jail/pashov_entry_points.py"
        if [ -f "$jail/package/.upgrades-core" ]; then
            runtime=$root/tools/vault-runtime
            node=v24.12.0-linux-x64
            if [ -f "$runtime/node-$node.tar.xz" ] && [ -f "$runtime/upgrades-core-1.48.0.tar.gz" ]; then
                printf '%s  %s\n' \
                    bdebee276e58d0ef5448f3d5ac12c67daa963dd5e0a9bb621a53d1cefbc852fd "$runtime/node-$node.tar.xz" \
                    692dccf57740efbb370d448b0b67b4b4e48dd8ccf6f882dc6d754181eb238f7a "$runtime/upgrades-core-1.48.0.tar.gz" |
                    sha256sum --check --status
                tar -xJOf "$runtime/node-$node.tar.xz" "node-$node/bin/node" > "$jail/bin/node"
                chmod 0555 "$jail/bin/node"
                mkdir "$jail/packages/upgrades"
                tar --no-same-owner --no-same-permissions -xzf "$runtime/upgrades-core-1.48.0.tar.gz" -C "$jail/packages/upgrades"
                chmod -R a-w "$jail/packages/upgrades"
                install -m 0444 "$root/tools/upgrades_core.cjs" "$jail/upgrades_core.cjs"
            fi
        fi
    fi
    if [ "$mode" = engine-check ]; then
        dir=$root/fixtures/engine-check
        runtime=$root/tools/vault-runtime
        mkdir -p "$jail/engine/src" "$jail/engine/test" "$jail/symbolic" "$jail/counterflow"
        install -m 0444 "$dir/src/Accounting.sol" "$jail/engine/src/"
        install -m 0444 "$dir/test/Accounting.t.sol" "$jail/engine/test/"
        install -m 0444 "$dir/foundry.toml" "$jail/engine/"
        install -m 0444 "$root/tools/amm_worker.py" "$root/tools/engine_worker.py" \
            "$root/tools/counterflow_entry.py" "$jail/"
        if [ -f "$runtime/phase8-symbolic.tar.gz" ]; then
            printf '%s  %s\n' f505a02fca18df0629a1354152bbbdab960b63737ba6a0cf6e1e5d3343906e6e \
                "$runtime/phase8-symbolic.tar.gz" | sha256sum --check --status
            tar --no-same-owner --no-same-permissions -xzf "$runtime/phase8-symbolic.tar.gz" -C "$jail/symbolic"
        fi
        if [ -f "$runtime/counterflow-solver.tar.gz" ]; then
            printf '%s  %s\n' bb647ab1c2e522d41b161d99b1d8fb1396dd2e28928aee97014fcd1e82fe4fc9 \
                "$runtime/counterflow-solver.tar.gz" | sha256sum --check --status
            tar --no-same-owner --no-same-permissions -xzf "$runtime/counterflow-solver.tar.gz" \
                --strip-components=1 -C "$jail/counterflow" solver/check.py solver/models.py
        fi
        if [ -f "$runtime/gambit-1.0.6" ]; then
            printf '%s  %s\n' 76321d84564ff4d8222bfb359f1fe67eae69f21e689dbc9c23760257a94864fa \
                "$runtime/gambit-1.0.6" | sha256sum --check --status
            install -m 0555 "$runtime/gambit-1.0.6" "$jail/bin/gambit"
        fi
        chmod -R a-w "$jail/engine" "$jail/counterflow" "$jail/symbolic"
    fi
    if [ "$mode" = amm ]; then
        dir=$root/fixtures/amm
        runtime=$root/tools/vault-runtime
        mkdir -p "$jail/amm/contracts" "$jail/amm/checks"
        install -m 0444 "$dir/contracts/PoolLedger.sol" "$jail/amm/contracts/"
        install -m 0444 "$dir/checks/Pool.t.sol" "$dir/checks/PoolProperties.sol" "$jail/amm/checks/"
        install -m 0444 "$dir/foundry.toml" "$dir/echidna.yaml" "$jail/amm/"
        install -m 0444 "$root/tools/amm_worker.py" "$jail/amm_worker.py"
        if [ -f "$runtime/echidna" ] && [ -f "$runtime/slither-packages.tar.gz" ]; then
            printf '%s  %s\n' a3f1ff5116839965524af797702c1fa4e57793ece8d9cd5365c0381fea1a6da4 \
                "$runtime/echidna" | sha256sum --check --status
            install -m 0555 "$runtime/echidna" "$jail/bin/echidna"
            install -m 0555 "$root/tools/echidna_compile.py" "$jail/bin/crytic-compile"
        fi
        chmod -R a-w "$jail/amm"
    fi
    if [ "$mode" = lending ]; then
        dir=$root/fixtures/lending
        runtime=$root/tools/vault-runtime
        mkdir -p "$jail/lending/src" "$jail/lending/test"
        install -m 0444 "$dir/LendingLedger.sol" "$jail/lending/src/"
        install -m 0444 "$dir/Lending.t.sol" "$jail/lending/test/"
        install -m 0444 "$dir/foundry.toml" "$jail/lending/"
        install -m 0444 "$root/tools/lending_worker.py" "$jail/lending_worker.py"
        printf '%s  %s\n' 8e5ee8cc006ada718e0817edd51be74913bb3e2189cc1b7993745ab4f99acdfe \
            "$root/tools/vendor/pashov/entry_points.py" | sha256sum --check --status
        install -m 0444 "$root/tools/vendor/pashov/entry_points.py" "$jail/pashov_entry_points.py"
        printf '%s  %s\n' e091cc3e99d2141a0ba2847328f5479b05d94a6635cb96148ccb3f34671bd8f5 \
            "$runtime/sympy.whl" a0b2b9fe80bbcd81a6647ff13108738cfb482d481d826cc0e02f5b35e5c88d2c \
            "$runtime/mpmath.whl" | sha256sum --check --status
        install -m 0444 "$runtime/sympy.whl" "$runtime/mpmath.whl" "$jail/packages/"
        if [ -f "$runtime/echidna" ]; then
            printf '%s  %s\n' a3f1ff5116839965524af797702c1fa4e57793ece8d9cd5365c0381fea1a6da4 \
                "$runtime/echidna" | sha256sum --check --status
            install -m 0555 "$runtime/echidna" "$jail/bin/echidna"
        fi
        chmod -R a-w "$jail/lending"
    fi
    if [ "$mode" = erc4626 ]; then
        dir=$root/fixtures/erc4626
        runtime=$root/tools/vault-runtime
        mkdir -p "$jail/erc/src" "$jail/erc/test" "$jail/erc/lib/openzeppelin"
        install -m 0444 "$dir/Vault.sol" "$jail/erc/src/"
        install -m 0444 "$dir/VaultCompliance.t.sol" "$dir/ConvertProperties.sol" "$jail/erc/test/"
        install -m 0444 "$dir/foundry.toml" "$jail/erc/"
        install -m 0444 "$root/tools/erc4626_worker.py" "$jail/erc_worker.py"
        printf '%s  %s\n' 4e4d51f18935b32f0c877bf666ac37f5e5a98e75f03e7a77eb7569f84701f680 \
            "$runtime/openzeppelin-5.4.0.tgz" | sha256sum --check --status
        tar --no-same-owner --no-same-permissions -xzf "$runtime/openzeppelin-5.4.0.tgz" \
            --strip-components=1 -C "$jail/erc/lib/openzeppelin"
        if [ -f "$runtime/hypothesis.whl" ] && [ -f "$runtime/sortedcontainers.whl" ]; then
            printf '%s  %s\n' 7b7220585c67759b1b1ef839b1e6e9e3d82ed468cfc1ece43c67184848d7edd9 \
                "$runtime/hypothesis.whl" a163dcaede0f1c021485e957a39245190e74249897e2ae4b2aa38595db237ee0 \
                "$runtime/sortedcontainers.whl" | sha256sum --check --status
            install -m 0444 "$runtime/hypothesis.whl" "$runtime/sortedcontainers.whl" "$jail/packages/"
        fi
        chmod -R a-w "$jail/erc"
    fi
    if [ "$mode" = sequence ]; then
        dir=$root/fixtures/sequence
        mkdir -p "$jail/sequence/src" "$jail/sequence/test"
        install -m 0444 "$dir/StatefulVault.sol" "$dir/vendor/Asserts.sol" \
            "$dir/vendor/CryticAsserts.sol" "$jail/sequence/src/"
        install -m 0444 "$dir/Sequence.t.sol" "$jail/sequence/test/"
        install -m 0444 "$dir/foundry.toml" "$jail/sequence/"
        install -m 0444 "$root/tools/sequence_worker.py" "$jail/sequence_worker.py"
        if [ -f "$root/tools/vault-runtime/medusa" ]; then
            printf '%s  %s\n' 86e54c586e49e6bf9676f448218e10475afacb0a8bd5ca1aea234f66db7169d6 \
                "$root/tools/vault-runtime/medusa" | sha256sum --check --status
            install -m 0555 "$root/tools/vault-runtime/medusa" "$jail/bin/medusa"
        fi
    fi
    if { [ "$mode" = model ] || [ "$mode" = engine-check ]; } && [ -f "$root/tools/vault-runtime/z3" ]; then
        printf '%s  %s\n' 1bfaf5bbe81fd0b7800500ee08eef426aaabe18f8b9c4c4c32adffcd72f86cd5 \
            "$root/tools/vault-runtime/z3" | sha256sum --check --status
        install -m 0555 "$root/tools/vault-runtime/z3" "$jail/bin/z3"
    fi
    fixture=$root/fixtures/vault
    install -m 0444 "$fixture/Vault.sol" "$jail/fixture/src/Vault.sol"
    install -m 0444 "$fixture/Vault.t.sol" "$jail/fixture/test/Vault.t.sol"
    install -m 0444 "$fixture/foundry.toml" "$jail/fixture/foundry.toml"
    if [ "$mode" = invalid ]; then
        install -m 0444 "$fixture/invalid.sol" "$jail/fixture/src/Invalid.sol"
    fi
    case "$mode" in
    verify|invalid|sequence|erc4626|lending|amm|engine-check|package)
        runtime=$root/tools/vault-runtime
        printf '%s  %s\n' f3e987dc6ecebd4bd350c48edcbc320b46cf9e3109bd3fc3d88f1acaf4c428f7 \
            "$runtime/solc" | sha256sum --check --status
        install -m 0555 "$runtime/solc" "$jail/bin/solc"
        if [ "$mode" != package ] || [ -f "$jail/package/.runtime-observations" ]; then
            printf '%s  %s\n' 4f77da0810de94325734855d0ad58d70640aa8a5b2a837608ddf8c26da34355c \
                "$runtime/forge" | sha256sum --check --status
            install -m 0555 "$runtime/forge" "$jail/bin/forge"
        fi
        if { [ "$mode" = verify ] || [ "$mode" = amm ] ||
             { [ "$mode" = package ] && [ -f "$jail/package/.static-analysis" ]; }; } &&
             [ -f "$runtime/slither-packages.tar.gz" ]; then
            printf '%s  %s\n' 71bee0b1cf529fc672d7a72fbe30b11624eb2b8f0474a342b22040d4bde1fee4 \
                "$runtime/slither-packages.tar.gz" | sha256sum --check --status
            tar --no-same-owner --no-same-permissions -xzf "$runtime/slither-packages.tar.gz" -C "$jail/packages"
            chmod -R a-w "$jail/packages"
        fi
        ;;
    esac
    exec /usr/bin/env -i /usr/bin/prlimit --cpu=10:10 --as=4294967296:4294967296 \
        --fsize=262144:262144 --nofile=64:64 --core=0:0 -- \
        /usr/bin/setpriv --no-new-privs /usr/sbin/chroot --userspec=65534:65534 \
        --groups=65534 "$jail" /bin/python3.12 -I -S -B /worker.py "$mode" "$work/canary"
fi

case "$mode" in
    models) [ "$#" -eq 3 ] || [ "$#" -eq 5 ] ;;
    package) [ "$#" -eq 3 ] ;;
    *) [ "$#" -eq 1 ] ;;
esac
shift
[ "$(id -u)" -eq 0 ]
work=$(mktemp -d /tmp/defi-vault.XXXXXXXX)
group=/sys/fs/cgroup/defi-vault-${work##*.}
watcher=
cleanup() {
    if [ -n "$watcher" ]; then
        kill "$watcher" 2>/dev/null || :
        wait "$watcher" 2>/dev/null || :
    fi
    if [ -d "$group" ]; then
        printf '1\n' >"$group/cgroup.kill"
        tries=0
        until rmdir -- "$group" 2>/dev/null; do
            tries=$((tries + 1))
            if [ "$tries" -ge 20 ]; then exit 70; fi
            sleep 0.05
        done
    fi
    rm -f -- "$work/canary" "$work/expired"
    if [ -d "$work/root" ]; then rmdir -- "$work/root"; fi
    rmdir -- "$work"
}
trap cleanup EXIT
mkdir -m 700 "$work/root" "$group"
printf 'synthetic-vault-host-canary\n' >"$work/canary"
# Fail before launching if any aggregate control cannot be installed.
printf '1073741824\n' >"$group/memory.max"
printf '0\n' >"$group/memory.swap.max"
printf '32\n' >"$group/pids.max"
printf '100000 100000\n' >"$group/cpu.max"
(
    printf '%s\n' "$(/bin/sh -c 'printf "%s" "$PPID"')" >"$group/cgroup.procs"
    exec /usr/bin/timeout --kill-after=1s 21s /usr/bin/unshare \
        --mount --pid --ipc --net --uts --fork --kill-child --propagation private \
        /bin/sh "$script" "$mode" --inside "$work" "$@"
) </dev/null &
controller=$!
exec 3<&0
/bin/bash -c '
    controller=$1
    group=$2
    work=$3
    # WSL may retain its pipe after a Windows controller is force-terminated.
    while IFS= read -r -t 4 message <&3 && [[ "$message" == alive ]]; do
        if (( SECONDS >= 18 )); then
            : >"$work/expired"
            break
        fi
    done
    kill "$controller" 2>/dev/null || :
    if [[ -d "$group" ]]; then printf "1\n" >"$group/cgroup.kill"; fi
' vault-watch "$controller" "$group" "$work" </dev/null &
watcher=$!
result=0
wait "$controller" || result=$?
if [ -f "$work/expired" ]; then result=124; fi
exit "$result"
