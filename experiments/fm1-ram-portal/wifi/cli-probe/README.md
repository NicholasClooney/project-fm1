# FM-1 Rust UDP probe

只依赖 Rust 标准库，使用支持 edition 2024 的 rustc。仅在 Linux 回环测试过。先在当前目录编译，再开两个终端，分别运行 ./mock 和 ./probe。Windows 使用 .\\mock.exe 和 .\\probe.exe。

    rustc --edition=2024 -O mock.rs -o mock
    rustc --edition=2024 -O probe.rs -o probe

默认 UDP 127.0.0.1 端口 37111。未来真机运行兼容 RAM 接收器时，可在同一局域网用 ./probe 后接屏幕上的 IPv4 地址。一次传输后重新启动接收器。只在隔离测试网络使用，协议无认证。

只发送固定 200 KiB 测试数据。验证 ping、乱序、损坏帧静默、重复 ACK 和 1600 个分块。每次等待 400 ms，最多发送 6 次。损坏帧静默也可能是丢包。双方应各自显示 765F51AE，需要人工比对，ACK 没有携带完整 CRC。程序不接收固件文件，也不写设备 Flash。

mock.rs 和 wire.rs 来自配套 Rust RAM 原型。回环测试没有覆盖 FM-1 无线栈、BLE 或浏览器。参见 results.txt。
