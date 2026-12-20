use crate::{tcp,wire,raw};
const FLASH:usize=1048576;
const RAW:&[u8]=b"HTTP/1.1 200 OK\r\nConnection: close\r\nCache-Control: no-store\r\nContent-Type: application/octet-stream\r\nContent-Length: 1048580\r\n\r\n";
const DENY:&[u8]=b"HTTP/1.1 403 Forbidden\r\nConnection: close\r\nContent-Length: 0\r\n\r\n";
fn auth(data:&[u8],key:&[u8;8])->bool{
 key!=b"00000000" && data.split(|&c|c==10).any(|line|line.len()==16 && line[..7].eq_ignore_ascii_case(b"x-fm1: ") && line[7..15]==key[..] && line[15]==13)
}
const PAGE:&[u8]=include_bytes!("index.html");
const OK:&[u8]=b"HTTP/1.1 200 OK\r\nConnection: close\r\nCache-Control: no-store\r\nContent-Type: text/html; charset=utf-8\r\n\r\n";
const BAD:&[u8]=b"HTTP/1.1 400 Bad Request\r\nConnection: close\r\n\r\n";
#[derive(Clone,Copy)]
pub struct Request {id:u32,left:usize,sum:u32,done:bool,stream:bool}
pub const EMPTY:Request=Request{id:0,left:0,sum:!0,done:false,stream:false};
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
pub fn poll(t:&mut tcp::Tcp,w:&mut dyn tcp::Wire,requests:&mut [Request;tcp::CONNS],buf:&mut [u8],key:&[u8;8]){
 for (i,r) in requests.iter_mut().enumerate(){
  let id=t.conn(i);
  if id==0{continue}
  if r.id!=id{*r=Request{id,..EMPTY}}
  if r.done{continue}
  if r.stream {
   let space=t.space(i);
   if r.left==0 {
    if space>=4 {t.write(i,&(!r.sum).to_be_bytes()); t.close(w,i);r.done=true;}
   }else if space>=512{
    let b=&mut buf[..512];
    if !raw::read((FLASH-r.left) as u32,b){t.close(w,i);r.done=true;continue}
    r.sum=wire::update(r.sum,b);
    t.write(i,b);
    r.left-=512;
   }
   continue
  }
  let n=t.peek(i,0,buf);
  let mut result=None;
  let mut hex=[0u8;8];
  if r.left==0 {
   if let Some(j)=buf[..n].windows(4).position(|s|s==b"\r\n\r\n"){
    t.take(i,j+4);
    let req=&buf[..j+2];
    let info=req.starts_with(b"GET /info HTTP/1.1\r\n");
    if info || req.starts_with(b"GET /backup HTTP/1.1\r\n"){
     if !auth(req,key){t.write(i,DENY);}
     else{
      let chip=raw::chip();
      if chip!=0x856014 && chip!=0xb36014 {t.write(i,BAD);}
      else if info{
       t.write(i,OK);
       t.write(i,if chip==0x856014{b"856014"}else{b"B36014"});
      }else{
       t.write(i,RAW);r.stream=true;r.left=FLASH;continue
      }
     }
     t.close(w,i);r.done=true;continue
    }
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
