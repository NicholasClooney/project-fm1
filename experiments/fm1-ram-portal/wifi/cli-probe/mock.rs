mod wire;
fn main(){
 let s=std::net::UdpSocket::bind("127.0.0.1:37111").unwrap();
 let mut state=wire::Session::new();
 let mut buf=[0;512];
 while state.next<1600 {
  let (n,peer)=s.recv_from(&mut buf).unwrap();
  if let Some(a)=state.feed((0,peer.port()),&buf[..n]){s.send_to(&a,peer).unwrap();}
 }
 println!("receiver {:08X}",state.crc());
}
