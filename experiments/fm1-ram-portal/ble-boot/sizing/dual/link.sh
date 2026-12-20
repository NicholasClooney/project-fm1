set -eu
r=${RAM_BUILD:-../../ram/build}
b=${FM1B_OPEN_TC:-../../../rust-poc/pi32v2-llvm/bin}
o=${OBJ:-../obj}
"$b/ld.lld" -mllvm -inline-minsize-hint-threshold=50 --plugin-opt=O3 --relax --gc-sections -T "$r/fm1/wifi/app.ld" -Map ../dual.map -o ../dual.elf "$r"/fm1/start.o "$r"/fm1/wifi/wifi.o "$r"/fm1/rust/*.o "$r"/rust/core.o "$r"/rust/compiler_builtins.o --allow-multiple-definition $(for k in _rt_start _rt_end _rt_load _data_start _data_end _data_load _pool_end _bss_start; do echo --defsym=$k=0; done) -u lab_entry "$o"/unity.o "$o"/fm1_isr.o "$o"/fm1_vec.o
"$b/llvm-size" -A ../dual.elf
"$b/llvm-objcopy" -O binary ../dual.elf ../dual.bin
python3 size.py ../dual.bin
grep -E 'ble_wl82_rx_irq|ble_wl82_event_irq' ../dual.map
