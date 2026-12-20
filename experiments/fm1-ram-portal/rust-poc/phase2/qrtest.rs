mod qr;
fn main(){
 for arg in std::env::args().skip(1){
 for row in qr::encode(arg.as_bytes()){print!("{} ",row)}
 println!();
 }
}
