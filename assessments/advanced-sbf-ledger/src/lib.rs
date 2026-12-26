// SPDX-License-Identifier: MIT
#![no_std]
// Fixed runtime ABI from solana-program-entrypoint 3.1.1, retained with provenance.
// Only runtime-created buffers and the three-account ledger instruction are admitted.
use core::ptr;

#[derive(Clone,Copy)]
struct Account {
    key:*const u8, owner:*const u8, data:*mut u8, len:usize,
    signer:bool, writable:bool, executable:bool,
}
const EMPTY:Account=Account{key:ptr::null(),owner:ptr::null(),data:ptr::null_mut(),len:0,
    signer:false,writable:false,executable:false};

unsafe fn u64_at(input:*const u8,offset:usize)->u64 {
    u64::from_le(ptr::read_unaligned(input.add(offset) as *const u64))
}
unsafe fn equal(left:*const u8,right:*const u8,size:usize)->bool {
    let mut i=0;
    while i<size {if *left.add(i)!=*right.add(i){return false;}i+=1;}
    true
}
unsafe fn typed(account:Account)->bool {
    account.len==48 && !account.executable && equal(account.data,b"LEDGER01".as_ptr(),8)
}

#[no_mangle]
pub unsafe extern "C" fn entrypoint(input:*mut u8)->u64 {
    if u64_at(input,0)!=3 {return 1;}
    let mut accounts=[EMPTY;3];let mut offset=8usize;let mut i=0;
    while i<3 {
        let duplicate=*input.add(offset);offset+=1;
        if duplicate!=255 {
            if duplicate as usize>=i {return 1;}
            accounts[i]=accounts[duplicate as usize];offset+=7;
        } else {
            let signer=*input.add(offset)!=0;
            let writable=*input.add(offset+1)!=0;
            let executable=*input.add(offset+2)!=0;
            offset+=7;
            let key=input.add(offset);let owner=input.add(offset+32);
            let len=u64_at(input,offset+72) as usize;
            let data=input.add(offset+80);
            accounts[i]=Account{key,owner,data,len,signer,writable,executable};
            offset+=80+len+10240+8;
            offset=(offset+7)&!7;
        }
        i+=1;
    }
    let length=u64_at(input,offset);offset+=8;
    if length!=9 || *input.add(offset)!=1 {return 2;}
    let amount=u64_at(input,offset+1);let program=input.add(offset+length as usize);
    let authority=accounts[0];let from=accounts[1];let to=accounts[2];
    if !authority.signer {return 3;}
    if !from.writable || !to.writable {return 4;}
    if equal(from.key,to.key,32) {return 5;}
    if !equal(from.owner,program,32) || !equal(to.owner,program,32) {return 6;}
    if !typed(from) || !typed(to) {return 7;}
    if !equal(from.data.add(8),authority.key,32) {return 8;}
    if amount==0 {return 9;}
    let debit=u64_at(from.data,40);let credit=u64_at(to.data,40);
    let next_from=match debit.checked_sub(amount){Some(value)=>value,None=>return 10};
    let next_to=match credit.checked_add(amount){Some(value)=>value,None=>return 11};
    ptr::write_unaligned(from.data.add(40) as *mut u64,next_from.to_le());
    ptr::write_unaligned(to.data.add(40) as *mut u64,next_to.to_le());
    0
}

#[panic_handler]
fn panic(_: &core::panic::PanicInfo)->! {loop{}}
