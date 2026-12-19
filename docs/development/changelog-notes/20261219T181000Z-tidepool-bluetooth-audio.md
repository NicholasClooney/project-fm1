---
subject: "feat(tidepool): send audio to Bluetooth speakers and headphones from the FX button"
title: "Tidepool: A2DP Bluetooth audio on the FX button"
---

- On the normal play screen, FX opens a Bluetooth audio page: it scans, OCT +/- picks a device, SAVE connects, FX leaves. SEL rescans, EDIT lists saved devices, ENV turns Bluetooth audio off.
- The firmware now builds against a newer fm1-base (Bluetooth audio stack, own BLE stack, packed RAM layout).
- Only checked in the host simulator, with a stand-in Bluetooth device. Not flashed to an FM1: sound, pairing, power use and long play are untried on hardware.
