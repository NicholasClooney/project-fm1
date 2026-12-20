# BLE boot

Offline study of a RAM-only BLE boot image for the FM-1: radio start, the receiver, in-place expansion and the PLAY image, all measured as PI32v2 links against the 16,112 B slot. Nothing here has run on a device. Keep the FM-1 off.

One folder per mission, in mission order. Later missions include and run earlier missions' code, so no folder is superseded. New mission folders go here as `mNN-topic/`. Shared size probes are in [sizing/](sizing/README.md). Findings are in [docs/research/](../docs/research/README.md).

- [m50-receiver/](m50-receiver/): checked boot, radio, echo and C and Rust GATT receivers (see [comparison](../docs/research/gatt-receiver-comparison.md)). Even one unauthenticated 256 B transfer exceeds all three limits.
- [m50-profile/](m50-profile/): packed function and table ranking and relink probes (see [profile](../docs/research/packed-function-profile.md)). Best size probe saves 18 B.
- [m53-boot/](m53-boot/): independent PI32v2 boot, radio, protocol, IRQ and RF studies (see [results](../docs/research/independent-boot-results.md)). Boot leaves 12,208 B of the 16,112 B payload.
- [m59-rf/](m59-rf/README.md): offline RF study. 11,051 B raw, 8,964 B packed with tables and decoder.
- [m61-joint/](m61-joint/README.md): joint BLE sizing. Smallest full model exceeds the slot by 1,729 B.
- [m66-joint/](m66-joint/README.md): 12 complete joint links. The smallest exceeds storage by 1,596 B and private RAM by at least 9,636 B.
- [m67-expand/](m67-expand/README.md): in-place expansion layouts. Both exceed the slot and block DMA while pinned.
- [m68-peripheral/](m68-peripheral/README.md): virtual central and 90,112 B mock transfer. The packed model exceeds the slot by 3,655 B.
- [m71-play/](m71-play/README.md): PLAY, RF and in-place expansion, 12 links. The smallest needs 19,833 B in a 16,112 B slot.
- [m72-asm/](m72-asm/README.md): SHA-256 leaf relinks. Saves 55 B packed against M71 Both LTO.
- [m73-fused/](m73-fused/README.md): single-connection fused PLAY measurement (see [results](../docs/research/fused-play-image.md)).
- [m74-rf-stream/](m74-rf-stream/README.md): RF operation stream study including replay code and data. Still over the slot by 3,345 B (see [hardware evidence](../docs/research/wl82-rf-hardware.md)).

- [ble-study/](ble-study/): BLE study code moved from `rust-poc/ble-study`.
- [m78-minimal-boot/](m78-minimal-boot/README.md): variant E as tracked code, a RAM test image, a Mac sender and a flash-path audit (see [results](../docs/research/m78-minimal-boot.md)). E packs to 16,112 B, room 0. No radio backend exists yet.

The M60 transport comparison (BLE batching, compressed direct transfer, Wi-Fi second layer) is in [recovery/m60-transport/](../recovery/m60-transport/README.md).
