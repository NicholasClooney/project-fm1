set -eu
mkdir -p scratch/m50
cc -std=c11 -Wall -Wextra -Werror -Dreceive=c_receive -c ble-boot/m50-receiver/control.c -o scratch/m50/control.o
rustc --edition 2024 --test --cfg compare_c -C link-arg=scratch/m50/control.o ble-boot/m50-receiver/receiver.rs -o scratch/m50/test
scratch/m50/test
