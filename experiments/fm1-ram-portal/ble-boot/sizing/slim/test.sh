export FM1B_TOOLCHAIN=open FM1B_OPEN_TC=$PWD/rust-poc/pi32v2-llvm/bin JIELI_TOOLCHAIN=open
python3 ble-boot/sizing/slim/bench/run.py "$PWD/tp/base" DE
