"""FM-1 source screens only. A matching update record can cost its entire sector."""
from gap_inputs import GLOBAL, OTA, PINS, PRESETS, SAMPLES


def _screen(key, paths, extra, blocker):
    pin = PINS[key][2]
    root = pin.split("/firmware/")[0]
    # The package partition claims also matter outside VM. In particular,
    # SLOOP sample 4 crosses BTIF and Skiff reuses USR for its pattern pool.
    claims = [
        (0, 0x93000, "PRCT"),
        (0xE9000, 0xEA000, "BTIF"),
        (0xEA000, 0xFC000, "USR"),
        (0x4000, 0x93000, "write: app and configuration resources"),
        (0x97000, 0x9F000, "write: four A/B projects"),
        SAMPLES, PRESETS, GLOBAL, OTA,
        (0xE0000, 0xE5000, "erase: OTA staging, failure and stale record cleanup"),
    ]
    # Skiff and Felucca skip the store in the scan. SLOOP does not.
    scan = [(0x93000, 0xFC000)] if key == "sloop" else [
        (0x93000, 0x97000), (0xE0000, 0xFC000),
    ]
    return dict(
        windows=[(0x93000, 0xE9000)],
        claims=claims + extra + [
            (lo, hi, "erase: conditional loader cleanup if update record matches")
            for lo, hi in scan
        ],
        refs=[pin] + [f"{root}/{path}" for path in paths],
        unknowns=[
            "Source and loader builds not matched to Hub bytes. VM wipe, migration "
            "and first boot after an interrupted install remain unverified.",
            blocker,
        ],
    )


_FM6 = [
    (0x9F000, 0xA0000, "write: FM6 user patches A"),
    (0xFE000, 0xFF000, "write: FM6 user patches B"),
    (0xE5000, 0xE7000, "write: autosave pair"),
]

EVIDENCE = {
    "sloop": _screen("sloop", [
        "tools/fm1pkg_make.py#L130-L147",
        "firmware/hal/fm1_flash.h#L39-L59",
        "firmware/src/storage.c#L22-L65",
        "firmware/src/storage.c#L196-L218",
        "firmware/src/project.c#L785-L862",
        "firmware/src/project.c#L1144-L1163",
        "firmware/src/editor.c#L818-L830",
        "firmware/src/ota.c#L27-L29",
        "firmware/src/ota.c#L306-L349",
        "firmware/src/ota.c#L396-L411",
        "firmware/loader/loader.c#L20",
        "firmware/loader/ldr_core.c#L32-L34",
        "firmware/loader/ldr_core.c#L94-L101",
        "firmware/loader/ldr_core.c#L134-L148",
    ], [
        (0x9F000, 0xA0000, "write: working project A"),
        (0xFE000, 0xFF000, "write: working project B"),
        (0xE5000, 0xE7000, "write: FM6 bank pair"),
        (0xE7000, 0xFB000, "write: user sample 4"),
    ], "Sample 4 overlaps BTIF and USR. Preservation on stock restore unknown."),
    "skiff": _screen("skiff", [
        "tools/fm1pkg_make.py#L34-L53",
        "tools/fm1pkg_make.py#L164-L182",
        "firmware/hal/fm1_flash_map.h#L103-L115",
        "firmware/src/storage.c#L81-L90",
        "firmware/src/storage.c#L150-L185",
        "firmware/src/project.c#L1629-L1674",
        "firmware/src/project.c#L1992",
        "firmware/src/slice_store.c#L5-L23",
        "firmware/src/bank.c#L78-L85",
        "firmware/src/bank.c#L196-L201",
        "firmware/src/ota.c#L48-L78",
        "firmware/src/ota.c#L356-L394",
        "firmware/src/ota.c#L491-L537",
        "firmware/src/ota.c#L585-L600",
        "firmware/loader/loader.c#L30",
        "firmware/loader/ldr_core.c#L51-L55",
        "firmware/loader/ldr_core.c#L165-L215",
    ], _FM6 + [
        (0xE7000, 0xE9000, "write: pattern pool below BTIF"),
        (0xEA000, 0xFC000, "write: pattern pool and official V15 USR restore"),
        (0xE7000, 0xE9000, "erase: V15 restore clears matching SKB1 sectors"),
    ], "FM-1 only. SMK owner wipe is board-specific. V15 restore depends on package resources."),
    "felucca": _screen("felucca", [
        "tools/fm1pkg_make.py#L141-L159",
        "firmware/src/storage.c#L20-L30",
        "firmware/src/storage.c#L65-L74",
        "firmware/src/storage.c#L150-L165",
        "firmware/src/storage_hw.c#L28-L42",
        "firmware/src/project.c#L1190-L1221",
        "firmware/src/slice_store.c#L5-L21",
        "firmware/src/fm6_vbank.c#L16-L24",
        "firmware/src/fm6_vbank.c#L111-L131",
        "firmware/src/ota_hw.c#L8-L21",
        "firmware/loader/loader.c#L21",
        "firmware/loader/ldr_core.c#L34-L38",
        "firmware/loader/ldr_core.c#L137-L181",
    ], _FM6 + [
        (0xE5000, 0xE7000, "write: FM6 staging in inactive autosave copy"),
        (0xE7000, 0xE8000, "write: FM6 bank, including pending copy at boot"),
    ], "Stock update record at 0xE8F00 can trigger cleanup. Last VM sector not assured free."),
}

# firmware/bsp gitlink at the Felucca pin.
_BSP = "https://github.com/hugelton/felucca-bsp/blob/34a15b91507691be3cec026fb39f41b902e8379a/chip"
EVIDENCE["felucca"]["refs"].extend([
    f"{_BSP}/fm1_flash_policy.h#L47-L62",
    f"{_BSP}/ota.c#L37-L41",
    f"{_BSP}/ota.c#L418-L455",
    f"{_BSP}/ota.c#L493-L508",
])
