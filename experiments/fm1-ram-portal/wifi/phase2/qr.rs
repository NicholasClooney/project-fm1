// SPDX-License-Identifier: MIT
// QR version 2-L, byte mode, mask 0. One data block with 10 parity bytes.
fn mul(mut a:u8,mut b:u8)->u8{
 let mut p=0;
 while b!=0 {
  if b&1!=0{p^=a}
  a=(a<<1)^if a&128!=0{29}else{0};
  b>>=1;
 }
 p
}
pub fn encode(url:&[u8])->[u32;25]{
 assert!(url.len()<=32);
 let mut data=[0u8;45];
 data[0]=64|(url.len()>>4) as u8;
 data[1]=(url.len()<<4) as u8;
 for (i,&b) in url.iter().enumerate(){data[i+1]|=b>>4;data[i+2]=b<<4;}
 for (i,b) in data[2+url.len()..34].iter_mut().enumerate(){*b=if i%2==0{236}else{17}}
 for k in 0..34{
  let f=data[k]^data[34];
  for (i,g) in [216,194,159,111,199,94,95,113,157,193].into_iter().enumerate(){
   data[34+i]=data[35+i]^mul(f,g);
  }
 }
 let (mut rows,fixed)=include!("template.in");
 let mut bit=0;
 let mut right=24;
 let mut up=true;
 while right>0{
  if right==6{right=5}
  for j in 0..25{
   let y=if up{24-j}else{j};
   for x in [right,right-1]{
    if fixed[y]&(1u32<<x)==0{
     if (data[bit/8]>>(7-bit%8)&1!=0)^((x+y)%2==0){rows[y]|=1<<x}
     bit+=1;
    }
   }
  }
  if right==1{break}
  right-=2;
  up=!up;
 }
 rows
}
