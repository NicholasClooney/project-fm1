# fm1-base reserved range: draft change and proposal

A draft for the fm1-base maintainers. Nothing is opened upstream. We have no fm1-base checkout here, so every name below (`fm1_flash_*`, `FM1_RESERVED_*`) is a placeholder to be matched to the real API. Cited behaviour (flash helpers in `hal/fm1_flash.h`, `APP_STORE_MAP`, `ldr_core.c` cleanup, `ota.c`) comes from the pinned source reviews listed in the [placement table](flasher-placements.md).

## Problem

A third-party flasher (ours, in the user VM) survives a firmware flash only if the new firmware never erases or programs its sectors. Today that rests on source review per firmware, and review covers 11 of 530 packages. A runtime write by the firmware, such as a preset save, can later break the flasher.

## Proposal

Build-time reserved range, enforced at the lowest flash layer:

1. `fm1.toml` gets an optional `reserved = [[start, end], ...]` (4 KiB aligned, inside the VM).
2. The generated header defines `FM1_RESERVED_RANGES`.
3. The store map generator leaves the reserved sectors out of `APP_STORE_MAP` and any pool, and fails the build if a declared store overlaps.
4. The flash erase and program functions refuse any request touching a reserved sector and return an error code (never silent success). In debug builds they also log.
5. The loader's slot-switch cleanup skips reserved sectors.

Draft check, in C (placeholder names):

```c
static int fm1_flash_reserved(uint32_t addr, uint32_t len)
{
    for (size_t i = 0; i < FM1_RESERVED_COUNT; i++)
        if (addr < FM1_RESERVED[i].end && FM1_RESERVED[i].start < addr + len)
            return 1;
    return 0;
}

int fm1_flash_erase(uint32_t addr, uint32_t len)
{
    if (fm1_flash_reserved(addr, len))
        return FM1_FLASH_ERR_RESERVED;
    /* existing erase */
}
```

The same guard goes in the program path. Apps that need more space get a smaller store map, which is the visible cost.

## Note for the maintainers

- Why: external tools such as a Wi-Fi flasher or recovery loader need a place that survives firmware updates and runtime saves.
- Default: no reserved range, so existing builds stay byte-identical.
- Cost: a few bytes of code and a build-time overlap check.
- Limits: it protects only firmware built on a new fm1-base. Older packages stay on the review table. It does not stop raw loader or OTA code that bypasses the API, which is why step 5 matters. Hardware block protection cannot replace it (firmware can clear the bits and protected writes are lost silently, see ideas).
- Open question: which sectors to reserve, so the placement table and the reserved range agree (the table's slot per version).

## Status

Draft only. Needs the real fm1-base API names, a build against two real firmwares, and a sector-trace check in the emulator before anyone proposes it.
