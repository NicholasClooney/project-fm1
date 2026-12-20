use crate::{tcp,wire};
const PAGE:&[u8]=include_bytes!("index.html");
const OK:&[u8]=b"HTTP/1.1 200 OK\r\nConnection: close\r\nCache-Control: no-store\r\nContent-Type: text/html; charset=utf-8\r\n\r\n";
const BAD:&[u8]=b"HTTP/1.1 400 Bad Request\r\nConnection: close\r\n\r\n";
#[derive(Clone,Copy)]
pub struct Request {id:u32,left:usize,sum:u32,done:bool}
pub const EMPTY:Request=Request{id:0,left:0,sum:!0,done:false};
fn parse(b:&[u8])->Option<usize>{
 let mut lines=b.split(|&x|x==10);
 match lines.next()?{
 b"GET / HTTP/1.1\r"=>return Some(0),
 b"POST /probe HTTP/1.1\r"=>(),
 _=>return None,
 }
 let mut n=None;
 for l in lines {
  if let Some(k)=l.iter().position(|&x|x==58){
   if l[..k].eq_ignore_ascii_case(b"transfer-encoding"){return None}
   if l[..k].eq_ignore_ascii_case(b"content-length"){
    if n.is_some(){return None}
    let len=core::str::from_utf8(&l[k+1..]).ok()?.trim_ascii().parse::<usize>().ok()?;
    if len==0 || len>204800{return None}
    n=Some(len);
   }
  }
 }
 n
}
pub fn poll(t:&mut tcp::Tcp,w:&mut dyn tcp::Wire,requests:&mut [Request;tcp::CONNS],buf:&mut [u8]){
 for (i,r) in requests.iter_mut().enumerate(){
  let id=t.conn(i);
  if id==0{continue}
  if r.id!=id{*r=Request{id,..EMPTY}}
  if r.done{continue}
  let n=t.peek(i,0,buf);
  let mut result=None;
  let mut hex=[0u8;8];
  if r.left==0 {
   if let Some(j)=buf[..n].windows(4).position(|s|s==b"\r\n\r\n"){
    t.take(i,j+4);
    match parse(&buf[..j+2]){
     Some(0)=>result=Some(PAGE),
     Some(len)=>r.left=len,
     None=>result=Some(&[]),
    }
   }else if n==buf.len()||t.eof(i){result=Some(&[])}
  }
  if r.left>0 {
   let take=t.peek(i,0,buf).min(r.left);
   t.take(i,take);
   r.sum=wire::update(r.sum,&buf[..take]);
   r.left-=take;
   if r.left==0{
    for j in 0..8{hex[7-j]=b"0123456789abcdef"[((!r.sum>>(4*j))&15) as usize]}
    result=Some(&hex);
   }else if t.eof(i)&&t.avail(i)==0{result=Some(&[])}
  }
  if let Some(body)=result{
   t.write(i,if body.is_empty(){BAD}else{OK});
   t.write(i,body);
   t.close(w,i);
   r.done=true;
  }
 }
}
