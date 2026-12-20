// SPDX-License-Identifier: MIT
// rustc --edition 2024 --test tests.rs -o tests && ./tests --test-threads=1
extern crate self as kit;
use std::{cell::UnsafeCell,sync::atomic::{AtomicU32, Ordering::Relaxed}};
#[repr(align(4))]
pub struct Aligned<const N:usize>([u8;N]);
pub struct Global<T>(UnsafeCell<T>);
unsafe impl<T> Sync for Global<T>{}
impl<T> Global<T>{
 pub const fn new(x:T)->Self{Self(UnsafeCell::new(x))}
 pub unsafe fn get(&self)->&mut T{unsafe{&mut *self.0.get()}}
 pub fn set(&self,v:T){unsafe{*self.0.get()=v}}
 pub fn read(&self)->T where T:Copy{unsafe{*self.0.get()}}
}
mod platform {
 use super::*;
 pub static ID:AtomicU32=AtomicU32::new(0x856014);
 pub static CAP:AtomicU32=AtomicU32::new(1<<20);
 pub static WIDTH:AtomicU32=AtomicU32::new(1);
 pub static MODE:AtomicU32=AtomicU32::new(0);
 pub static COUNT:AtomicU32=AtomicU32::new(0);
 pub fn hal_fault()->bool{MODE.load(Relaxed)==1}
 pub fn flash_read_width()->u32{WIDTH.load(Relaxed)}
 pub fn flash_jedec()->u32{ID.load(Relaxed)}
 pub fn flash_capacity()->u32{CAP.load(Relaxed)}
 pub fn pattern(a:u32)->u8{(a^(a>>7)^(a>>14)) as u8}
 pub fn read(offset:u32,out:&mut[u8])->bool{
  assert!(!out.is_empty()&&out.len()<=512);
  assert!(offset+out.len() as u32<=CAP.load(Relaxed));
  assert_eq!(out.as_ptr() as usize %4,0);
  let n=COUNT.fetch_add(1,Relaxed);
  let mode=MODE.load(Relaxed);
  if mode==2{return false}
  if n%2==1 && mode==3{return true}
  for (i,b) in out.iter_mut().enumerate(){*b=pattern(offset+i as u32)}
  if n%2==1 && mode==4{out[0]^=1}
  true
 }
}
mod raw;
#[test]
fn simulated_read(){
 use platform::*;
 assert_eq!(raw::chip(),0x856014);
 ID.store(0xb36014,Relaxed); assert_eq!(raw::chip(),0xb36014);
 ID.store(0xffffff,Relaxed); assert!(!raw::read(0,&mut[0]));
 ID.store(0x856014,Relaxed);
 CAP.store(1<<21,Relaxed); assert_eq!(raw::chip(),0);
 CAP.store(raw::SIZE,Relaxed);
 WIDTH.store(4,Relaxed); assert_eq!(raw::chip(),0);
 WIDTH.store(1,Relaxed);
 MODE.store(1,Relaxed); assert_eq!(raw::chip(),0);
 MODE.store(0,Relaxed);
 assert!(!raw::read(u32::MAX,&mut[0]));
 assert!(!raw::read(raw::SIZE-1,&mut[0,0]));
 assert!(raw::read(raw::SIZE,&mut[]));
 assert_eq!(COUNT.load(Relaxed),0);
 let mut b=vec![0;raw::SIZE as usize+1];
 let mut pos=0;
 for part in b[1..].chunks_mut(1023) {
  assert!(raw::read(pos,part));
  for &value in part.iter(){assert_eq!(value,pattern(pos));pos+=1;}
 }
 assert_eq!(pos,raw::SIZE);
 let mode=std::env::var("FAULT").unwrap_or("3".to_string()).parse::<u32>().unwrap();
 MODE.store(mode,Relaxed);
 assert!(!raw::read(0,&mut[0;32]));
 MODE.store(0,Relaxed);
 assert!(!raw::read(0,&mut[0;32]));
 assert_eq!(raw::chip(),0);
}
