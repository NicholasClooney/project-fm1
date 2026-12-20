# FM-1 internal recovery | Static occupancy screen

From 0xB9000, in KiB. **X** = declared conflict, **?** = unproven. No row is cleared for flashing. The final column counts the union of documented conflicts, not an exact occupancy measurement.

| Snapshot | 64 | 96 | 124 | 128 | 140 | Known overlap at 140 KiB |
|---|---|---|---|---|---|---|
| Tidepool Sleep 3 | ? | ? | ? | ? | ? | ? |
| Tidepool upstream | ? | ? | ? | ? | ? | ? |
| MOSS-1 | ? | ? | ? | X | X | 8 |
| FM1 Open V14 | X | X | X | X | X | 140 |
| fm1-dock | X | X | X | X | X | 140 |
| Felucca | X | X | X | X | X | 140 |
| SLOOP | X | X | X | X | X | 140 |
| fm-evergreen / JIANT | X | X | X | X | X | 132 |
| OG Synth (public portion) | X | X | X | X | X | 136 |

## Evidence

### Tidepool Sleep 3 

Use the exact Sleep 3 source archive. Standard pairs cross-checked with build/store_probe.ll. Loader cleanup depends on the outgoing firmware. 

firmware/app.h L13–16 · firmware/fm1.toml L1–23 · base/tools/build.py L888–907 · base/bsp/loader/ldr_core.c L220–245 · base/bsp/chip/ota.c L15–18 


### Tidepool upstream 

fm1-base default slot assumed. Build flags and installed loader version unverified. 

[firmware/app.h L13–15](https://github.com/pjh-133/tidepool-fm1/blob/3c2e5884e62fbd02b69433ccd03d47885f020646/firmware/app.h#L13-L15) · [firmware/fm1.toml L1–12](https://github.com/pjh-133/tidepool-fm1/blob/3c2e5884e62fbd02b69433ccd03d47885f020646/firmware/fm1.toml#L1-L12) 


### MOSS-1 

OBJ_SLOTS saves overlap the 128 and 140 KiB candidates. 

[app/app.h L15–16](https://github.com/theowecker/fm1-moss/blob/ee713ea74b30948b1bc19b313f953361deddc953/app/app.h#L15-L16) · [app/app.c L1558–1562](https://github.com/theowecker/fm1-moss/blob/ee713ea74b30948b1bc19b313f953361deddc953/app/app.c#L1558-L1562) · [app/fm1.toml L1–12](https://github.com/theowecker/fm1-moss/blob/ee713ea74b30948b1bc19b313f953361deddc953/app/fm1.toml#L1-L12) 

- A/B pair [0xd8000, 0xda000)

### FM1 Open V14 

Separate project from stock V15/V16. SDK implementation not audited. 

[sdk/Package.cs L13–13](https://github.com/m-vave/fm1_open/blob/1c93fc6b3cf8a121b0cd1f96c117583972779087/sdk/Package.cs#L13-L13) · [sdk/Build.ps1 L346–346](https://github.com/m-vave/fm1_open/blob/1c93fc6b3cf8a121b0cd1f96c117583972779087/sdk/Build.ps1#L346-L346) 

- Reserved user area (Package.cs lines 143–152) [0xb9000, 0xdc000)

### fm1-dock 

FM-1 branch only. Module deployments can overwrite the reserve later. 

[firmware/src/dock.c L161–170](https://github.com/joakimeriksson/fm1-dock/blob/2358f4f54eb515f7dc9096b0ee8c732c1b96ac8e/firmware/src/dock.c#L161-L170) · [firmware/loader/ldr_core.c L40–43](https://github.com/joakimeriksson/fm1-dock/blob/2358f4f54eb515f7dc9096b0ee8c732c1b96ac8e/firmware/loader/ldr_core.c#L40-L43) 

- Module deployment range [0xb9000, 0xdc000)

### Felucca 

Three 80 KiB slots, even when empty. 

[firmware/src/eng_sample.c L41–46](https://github.com/hugelton/Felucca/blob/63ab98e36e3b55c01864adb13a68d2f4107d34bd/firmware/src/eng_sample.c#L41-L46) · [firmware/src/storage.c L20–26](https://github.com/hugelton/Felucca/blob/63ab98e36e3b55c01864adb13a68d2f4107d34bd/firmware/src/storage.c#L20-L26) · [firmware/loader/ldr_core.c L32–37](https://github.com/hugelton/Felucca/blob/63ab98e36e3b55c01864adb13a68d2f4107d34bd/firmware/loader/ldr_core.c#L32-L37) 

- User samples 1–3 [0xb9000, 0xdc000)

### SLOOP 

Three 80 KiB slots, even when empty. 

[firmware/src/eng_sample.c L39–45](https://github.com/isod89/sloop-fm1/blob/bac9c05ea7627449405aa10e48da21d75b6c8c56/firmware/src/eng_sample.c#L39-L45) · [firmware/src/storage.c L20–26](https://github.com/isod89/sloop-fm1/blob/bac9c05ea7627449405aa10e48da21d75b6c8c56/firmware/src/storage.c#L20-L26) · [firmware/loader/ldr_core.c L32–37](https://github.com/isod89/sloop-fm1/blob/bac9c05ea7627449405aa10e48da21d75b6c8c56/firmware/loader/ldr_core.c#L32-L37) 

- User samples 1–3 [0xb9000, 0xdc000)

### fm-evergreen / JIANT 

Offset calculation at lines 79–82 overrides the older comment at line 21. 

[firmware/src/storage.c L79–82](https://github.com/Comradevergreen/fm-evergreen/blob/75a17b72d3bfebdcf9151dbdc88913df220960db/firmware/src/storage.c#L79-L82) · [firmware/loader/ldr_core.c L32–36](https://github.com/Comradevergreen/fm-evergreen/blob/75a17b72d3bfebdcf9151dbdc88913df220960db/firmware/loader/ldr_core.c#L32-L36) 

- 28 song objects [0xb9000, 0xd8000)
- Song index [0xd8000, 0xda000)

### OG Synth (public portion) 

Partial conflict evidence only. Extra regions and custom storage require manual review. 

[app/app.h L56–80](https://github.com/mikejohnsonbeats/OG-Synth-source/blob/246a16a5c9edbdfa213d04a7444429d371a349ae/app/app.h#L56-L80) · [app/fm1.toml L16–19](https://github.com/mikejohnsonbeats/OG-Synth-source/blob/246a16a5c9edbdfa213d04a7444429d371a349ae/app/fm1.toml#L16-L19) 

- Resource islands 9–11 [0xba000, 0xc0000)
- Spare [0xcd000, 0xce000)
- Spare [0xdb000, 0xdc000)
- Custom stores and islands [0xc0000, 0xdc000)

