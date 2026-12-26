// SPDX-License-Identifier: MIT
#![no_std]

use core::ptr;

#[cfg(not(all(target_pointer_width = "64", target_endian = "little")))]
compile_error!("This module requires the supplied 64-bit little-endian runtime ABI");

// Observed ABI: research/advanced-program/primary/ceb283a33a7c37b337de.txt:17-27,
// including "uint64_t *lamports;" and "uint64_t rent_epoch;".
#[repr(C)]
#[derive(Clone, Copy)]
struct SolPubkey { x: [u8; 32] }

#[repr(C)]
#[derive(Clone, Copy)]
struct SolAccountInfo {
    key: *mut SolPubkey,
    lamports: *mut u64,
    data_len: u64,
    data: *mut u8,
    owner: *mut SolPubkey,
    rent_epoch: u64,
    is_signer: bool,
    is_writable: bool,
    executable: bool,
}

// Observed: research/advanced-program/primary/0ce25be70f2566aaa1b4.txt:39-54,
// "bool is_writable;" precedes "bool is_signer;".
#[repr(C)]
struct SolAccountMeta {
    pubkey: *mut SolPubkey,
    is_writable: bool,
    is_signer: bool,
}

#[repr(C)]
struct SolInstruction {
    program_id: *mut SolPubkey,
    accounts: *mut SolAccountMeta,
    account_len: u64,
    data: *mut u8,
    data_len: u64,
}

// Observed: research/advanced-program/primary/b3de40bbf71967001903.txt:59-71,
// "const uint8_t *addr;" and "const SolSignerSeed *addr;".
#[repr(C)]
struct SolSignerSeed { addr: *const u8, len: u64 }
#[repr(C)]
struct SolSignerSeeds { addr: *const SolSignerSeed, len: u64 }

// Observed signatures: 0ce25be70f2566aaa1b4.txt:61-67 and
// b3de40bbf71967001903.txt:83, under research/advanced-program/primary/.
// Derived int=i32: ee90f0bb0af9ef5c4d2e.txt:31,43,
// "typedef signed int int32_t;" and "static_assert(sizeof(int32_t) == 4);".
extern "C" {
    fn sol_invoke_signed_c(
        instruction: *const SolInstruction,
        account_infos: *const SolAccountInfo,
        account_infos_len: i32,
        seeds: *const SolSignerSeeds,
        seeds_len: i32,
    ) -> u64;
    fn sol_create_program_address(
        seeds: *const SolSignerSeed,
        seeds_len: i32,
        program_id: *const SolPubkey,
        address: *mut SolPubkey,
    ) -> u64;
}

const _: [(); 32] = [(); core::mem::size_of::<SolPubkey>()];
const _: [(); 56] = [(); core::mem::size_of::<SolAccountInfo>()];
const _: [(); 16] = [(); core::mem::size_of::<SolAccountMeta>()];
const _: [(); 40] = [(); core::mem::size_of::<SolInstruction>()];
const _: [(); 16] = [(); core::mem::size_of::<SolSignerSeed>()];
const _: [(); 16] = [(); core::mem::size_of::<SolSignerSeeds>()];

const EMPTY: SolAccountInfo = SolAccountInfo {
    key: ptr::null_mut(), lamports: ptr::null_mut(), data_len: 0,
    data: ptr::null_mut(), owner: ptr::null_mut(), rent_epoch: 0,
    is_signer: false, is_writable: false, executable: false,
};
static CALLER_ID: [u8; 32] = [43; 32];
static CALLEE_ID: [u8; 32] = [42; 32];

unsafe fn u64_at(input: *const u8, offset: usize) -> u64 {
    u64::from_le(ptr::read_unaligned(input.add(offset).cast::<u64>()))
}

unsafe fn same_key(left: *const u8, right: *const u8) -> bool {
    let mut i = 0;
    while i < 32 {
        if *left.add(i) != *right.add(i) { return false; }
        i += 1;
    }
    true
}

// Observed framing: assessments/advanced-sbf-ledger/src/lib.rs:29-52,
// "offset+=80+len+10240+8;" and "offset=(offset+7)&!7;".
// Runtime-created buffers only; the entrypoint ABI supplies no total buffer length.
#[no_mangle]
pub unsafe extern "C" fn entrypoint(input: *mut u8) -> u64 {
    if u64_at(input, 0) != 4 { return 1; }
    let mut accounts = [EMPTY; 4];
    let mut offset = 8usize;
    let mut i = 0;
    while i < 4 {
        let duplicate = *input.add(offset);
        let base = match offset.checked_add(8) { Some(v) => v, None => return 1 };
        if duplicate != 255 {
            if duplicate as usize >= i { return 1; }
            accounts[i] = accounts[duplicate as usize];
            offset = base;
        } else {
            let data_offset = match base.checked_add(80) {
                Some(v) => v, None => return 1,
            };
            let signer = *input.add(offset + 1);
            let writable = *input.add(offset + 2);
            let executable = *input.add(offset + 3);
            if signer > 1 || writable > 1 || executable > 1 { return 1; }
            let data_len = u64_at(input, base + 72);
            let len = match usize::try_from(data_len) {
                Ok(v) => v, Err(_) => return 1,
            };
            let rent_offset = match data_offset.checked_add(len)
                .and_then(|v| v.checked_add(10240))
                .and_then(|v| v.checked_add(7)) {
                Some(v) => v & !7, None => return 1,
            };
            let next = match rent_offset.checked_add(8) {
                Some(v) => v, None => return 1,
            };
            accounts[i] = SolAccountInfo {
                key: input.add(base).cast(),
                owner: input.add(base + 32).cast(),
                lamports: input.add(base + 64).cast(),
                data_len, data: input.add(data_offset),
                rent_epoch: u64_at(input, rent_offset),
                is_signer: signer != 0, is_writable: writable != 0,
                executable: executable != 0,
            };
            offset = next;
        }
        i += 1;
    }
    let length = u64_at(input, offset);
    offset = match offset.checked_add(8) { Some(v) => v, None => return 1 };
    if length != 9 && length != 10 { return 2; }
    let program_offset = match offset.checked_add(length as usize) {
        Some(v) if v.checked_add(32).is_some() => v, _ => return 1,
    };
    let mode = *input.add(offset);
    if !(1..=5).contains(&mode) { return 2; }
    if length != if mode == 5 { 10 } else { 9 } { return 2; }
    let program = input.add(program_offset).cast::<SolPubkey>();
    if !same_key(program.cast(), CALLER_ID.as_ptr()) { return 13; }
    if !same_key(accounts[3].key.cast(), CALLEE_ID.as_ptr())
        || !accounts[3].executable { return 12; }

    let bump = [if mode == 5 { *input.add(offset + 9) } else { 0 }];
    let seeds = [
        SolSignerSeed { addr: b"vault".as_ptr(), len: 5 },
        SolSignerSeed { addr: bump.as_ptr(), len: 1 },
    ];
    let signer = SolSignerSeeds { addr: seeds.as_ptr(), len: 2 };
    if mode == 5 {
        let mut derived = SolPubkey { x: [0; 32] };
        let result = sol_create_program_address(
            seeds.as_ptr(), 2, program, ptr::addr_of_mut!(derived),
        );
        if result != 0 { return result; }
        if !same_key(derived.x.as_ptr(), accounts[0].key.cast()) { return 14; }
    }

    let mut metas = [
        SolAccountMeta {
            pubkey: accounts[0].key,
            is_writable: accounts[0].is_writable,
            is_signer: accounts[0].is_signer || mode == 3 || mode == 5,
        },
        SolAccountMeta {
            pubkey: accounts[1].key,
            is_writable: accounts[1].is_writable || mode == 2,
            is_signer: accounts[1].is_signer,
        },
        SolAccountMeta {
            pubkey: accounts[2].key,
            is_writable: accounts[2].is_writable || mode == 2,
            is_signer: accounts[2].is_signer,
        },
    ];
    let mut data = [0u8; 9];
    data[0] = 1;
    let mut j = 1;
    while j < 9 { data[j] = *input.add(offset + j); j += 1; }
    let instruction = SolInstruction {
        program_id: accounts[3].key, accounts: metas.as_mut_ptr(), account_len: 3,
        data: data.as_mut_ptr(), data_len: 9,
    };
    let result = sol_invoke_signed_c(
        ptr::addr_of!(instruction), accounts.as_ptr(), 4,
        if mode == 5 { ptr::addr_of!(signer) } else { ptr::null() },
        if mode == 5 { 1 } else { 0 },
    );
    if result != 0 { return result; }
    if mode == 4 { 44 } else { 0 }
}

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! { loop {} }
