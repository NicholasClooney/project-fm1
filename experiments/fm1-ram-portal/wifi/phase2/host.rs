mod wire;
mod raw{
 pub fn chip()->u32{0x856014}
 pub fn read(offset:u32,b:&mut[u8])->bool{
 for(i,v) in b.iter_mut().enumerate(){*v=(offset as usize+i) as u8}
 true
 }
}
mod http;
use std::io::{Read,Write};
mod tcp{
 pub const CONNS:usize=1;
 pub trait Wire{}
 impl Wire for (){}
 #[derive(Default)]
 pub struct Tcp(pub Vec<u8>,pub Vec<u8>,pub bool);
 impl Tcp{
 pub fn conn(&self,_:usize)->u32{1}
 pub fn peek(&self,_:usize,_:usize,b:&mut[u8])->usize{let n=b.len().min(self.0.len());b[..n].copy_from_slice(&self.0[..n]);n}
 pub fn take(&mut self,_:usize,n:usize){self.0.drain(..n);}
 pub fn avail(&self,_:usize)->usize{self.0.len()}
 pub fn eof(&self,_:usize)->bool{false}
 pub fn space(&self,_:usize)->usize{4096-self.1.len()}
 pub fn write(&mut self,_:usize,d:&[u8]){self.1.extend_from_slice(d)}
 pub fn close(&mut self,_:&mut dyn Wire,_:usize){self.2=true}
 }
}
fn main(){
 for s in std::net::TcpListener::bind("127.0.0.1:18371").unwrap().incoming(){
 std::thread::spawn(move||{
 let mut s=s.unwrap();
 let mut t=tcp::Tcp::default();
 let mut r=[http::EMPTY];
 let mut b=[0;997];
 while let Ok(n)=s.read(&mut b){
 if n==0{break}
 t.0.extend_from_slice(&b[..n]);
 loop{
 http::poll(&mut t,&mut (),&mut r,&mut [0;3072],b"TEST_123");
 if t.1.is_empty(){break}
 if s.write_all(&t.1).is_err(){return}
 t.1.clear();
 if t.2{return}
 }
 }
 });
 }
}
