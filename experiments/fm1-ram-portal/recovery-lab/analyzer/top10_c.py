"""Provisional source screens for the default builds. All ends are exclusive."""

from gap_inputs import AUDIT_CLAIMS, GLOBAL, OTA, PINS


def _links(root, *paths):
    return [f"{root}/{path}" for path in paths]


_AMB = "https://github.com/charlesvestal/fm1-amb/blob/b552bd0b62843894b737e43c90c63b323fb409ca"
_BASE = "https://github.com/charlesvestal/fm1-base/blob/97bb325e54d1f5a2187228956a350a2416f1c9f7"
_BSP = "https://github.com/hugelton/felucca-bsp/blob/7a9d4da25e966b7635b6282f6da87025a4568e7e"
_MUTABLE = "https://github.com/kidbee85-beep/mutable-dreams/blob/473862a600b3f1d115a8094817043026e14e9ac2"
_X0X = "https://github.com/charlesvestal/fm1-x0x/blob/37dbb026c7445a04f01b1c77e23fbdf8d362450e"

# Both fm1-base loaders skip the data area when clearing update records.
# Count even the fallback erase if invalidating a matching record fails.
_EDGES = [
    (0x93000, 0x97000, "erase: conditional loader record cleanup below data"),
    (0xE5000, 0xFC000, "erase: conditional loader record cleanup above staging"),
]
_PANEL = (0xDC000, 0xDE000, "write: panel A/B")
_LIMIT = "Package resources and build flags unverified. VM wipe or external restore can destroy all candidates."

EVIDENCE = {
    "amb": {
        "windows": [(0x93000, 0xE9000)],
        "claims": [
            *AUDIT_CLAIMS["amb"], *_EDGES, OTA, _PANEL, GLOBAL,
            (0xFC000, 0xFE000, "write: project A/B"),
        ],
        "refs": [
            PINS["amb"][2],
            *_links(_AMB, "app/fm1.toml#L1-L11", "app/app.c#L12-L19",
                    "app/project.c#L115-L137"),
            *_links(_BASE, "tools/build.py#L143-L161", "tools/build.py#L932-L936",
                    "tools/build.py#L1959-L1964", "device/storage.c#L100-L114",
                    "device/storage.c#L399-L405", "device/main_fm1.c#L1458-L1465",
                    "device/crashlog.c#L7-L11"),
            *_links(_BSP, "chip/ota.c#L413-L420", "chip/ota.c#L495-L505",
                    "loader/ldr_core.c#L58-L62", "loader/ldr_core.c#L230-L245",
                    "loader/ldr_core.c#L367-L380", "loader/ldr_core.c#L425-L450",
                    "loader/ldr_core.c#L494-L506"),
        ],
        "unknowns": [
            _LIMIT,
            "Default slot only. A larger previous app can trigger tail erasure on install. "
            "Optional res.bin and extra regions require package inspection.",
        ],
    },
    "mutable": {
        "windows": [(0x93000, 0xE9000)],
        "claims": [
            *AUDIT_CLAIMS["mutable"], *_EDGES, OTA, _PANEL, GLOBAL,
            (0x98000, 0xC2000, "write: 16 user, four tone and one BLE pair"),
            (0xDA000, 0xDC000, "write: preferences A/B"),
            (0xFC000, 0xFE000, "write: patch A/B"),
            (0xE1000, 0xE2000, "erase: backup restore journal"),
        ],
        "refs": [
            PINS["mutable"][2],
            *_links(_MUTABLE, "app/fm1.toml#L15-L36", "app/app.h#L60-L71",
                    "app/app.c#L1269-L1285", "app/banks.c#L81-L89",
                    "base/device/storage.c#L69-L77", "base/device/storage.c#L306-L312",
                    "base/device/backup.c#L80-L85", "base/device/backup.c#L315-L325",
                    "base/device/backup.c#L382-L390", "base/device/crashlog.c#L7-L11",
                    "base/device/main_fm1.c#L1295-L1320", "base/include/plat.h#L345-L365",
                    "base/bsp/chip/ota.c#L392-L400", "base/bsp/chip/ota.c#L487-L497",
                    "base/bsp/loader/ldr_core.c#L41-L45", "base/bsp/loader/ldr_core.c#L196-L208"),
        ],
        "unknowns": [
            _LIMIT,
            "Restore replay and first-boot writes have no package-level trace.",
        ],
    },
    "x0x": {
        "windows": [(0x93000, 0xE9000)],
        "claims": [
            *AUDIT_CLAIMS["x0x"], OTA, _PANEL, GLOBAL,
            (0x97000, 0x9F000, "write: sound, pattern banks and song A/B"),
            (0xA0000, 0xDC000, "erase: editor sample replacement"),
            (0xDE000, 0xE0000, "write: motion A/B"),
            (0xFC000, 0xFE000, "write: settings A/B"),
            (0x93000, 0xFC000, "erase: any sector with a matching OTA record, including data"),
        ],
        "refs": [
            PINS["x0x"][2],
            *_links(_X0X + "/firmware", "hal/fm1_flash.h#L38-L54",
                    "src/storage.c#L20-L25", "src/storage.c#L50-L60",
                    "src/storage.c#L138-L153", "src/app/project.c#L110-L134",
                    "src/app/editor.c#L65-L76", "src/app/editor.c#L221-L232",
                    "src/ota.c#L329-L337", "src/ota.c#L419-L429",
                    "src/app/main_fm1.c#L397-L404", "loader/ldr_core.c#L25-L28",
                    "loader/ldr_core.c#L128-L135"),
        ],
        "unknowns": [
            _LIMIT,
            "Record matches depend on sector contents. The loader skips no VM sectors during its scan.",
        ],
    },
}
