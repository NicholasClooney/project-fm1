"""FM-1 source screens only. Windows describe review coverage, including exclusions."""

_VM = (0x93000, 0xE9000)
_RECORD = "erase: loader clears sectors matching update record magic and CRC"
# Both loaders skip [0x97000,0xE0000) in their record scan. Include the
# physical scan tail beyond VM even though it overlaps protected partitions.
_PAIRED = [
    (0x93000, 0x97000, _RECORD),
    (0x97000, 0x9F000, "Four project pairs"),
    (0x9F000, 0xA0000, "FM6 patches A"),
    (0xDC000, 0xE0000, "User preset banks"),
    (0xE0000, 0xFC000, _RECORD),
    (0xE5000, 0xE7000, "Autosave and FM6 staging"),
    (0xE7000, 0xE8000, "FM6 voice bank including boot completion"),
    (0xFC000, 0xFE000, "Settings pair"),
    (0xFE000, 0xFF000, "FM6 patches B"),
]


def _screen(pin, claims, refs, caveat):
    root = "https://github.com/" + pin + "/"
    return dict(
        windows=[_VM],
        claims=[
            (0x4000, 0x93000, "write: FM-1 app slot including packaged resources"),
            (0xE0000, 0xE5000, "erase: OTA staging and request"),
            *claims,
        ],
        refs=[root + path for path in refs],
        unknowns=[
            "Source only. Hub binary, build flags, first boot and migration not verified.",
            "Stock OTA, VM wipe, external installers and rollback can invalidate this screen.",
            caveat,
        ],
    )


EVIDENCE = {
    "jiant": _screen(
        "juanjiant-bit/JIANT/blob/43e44b618348164ec59dacacb98822bc75215fe9",
        [*_PAIRED,
         (0xA0000, 0xD8000, "Song objects (HEAD only, release unconfirmed)"),
         (0xD8000, 0xDA000, "Song index pair")],
        ["tools/fm1pkg_make.py#L36-L49", "firmware/hal/fm1_flash.h#L42-L63",
         "firmware/src/storage.c#L20-L37", "firmware/src/storage.c#L205-L218",
         "firmware/src/storage.c#L290-L300", "firmware/src/fm6_vbank.c#L117-L156",
         "firmware/src/upreset.c#L269", "firmware/src/ota.c#L37-L39",
         "firmware/src/ota.c#L346-L348", "firmware/loader/ldr_core.c#L45-L49",
         "firmware/loader/ldr_core.c#L193-L200"],
        "HEAD song layout unconfirmed for release. HAL permits writes in the spare pair.",
    ),
    "fmini": _screen(
        "ruppert/fmini-1/blob/02f5c53b09e85c132fba01132935218a5a737cff",
        [*_PAIRED, (0, 0xA9000, "write: accepted official V16 flash.bin"),
         (0xA0000, 0xBA000, "13 preset pairs")],
        ["tools/fm1pkg_make.py#L33-L42", "firmware/hal/fm1_flash_map.h#L96-L112",
         "firmware/src/storage.c#L20-L35", "firmware/src/storage.c#L193-L204",
         "firmware/src/storage.c#L276-L285", "firmware/src/fmini_app.c#L2311-L2320",
         "firmware/src/fm6_vbank.c#L115-L137", "firmware/src/upreset.c#L304",
         "firmware/src/ota.c#L43-L48", "firmware/src/ota.c#L308-L316",
         "firmware/src/ota.c#L322-L324",
         "firmware/loader/ldr_core.c#L48-L52", "firmware/loader/ldr_core.c#L189-L196"],
        "HAL allows the unused store range. Official V16 accepts a different app extent.",
    ),
    "obervave": _screen(
        "zvenson/obervave/blob/f90e541a7748b0922be3ff7a2c43deafe7660dbf",
        [(0x93000, 0xFC000, _RECORD),
         (0x97000, 0x99000, "Programs"),
         (0x99000, 0xB9000, "Eight four-sector pattern slots"),
         (0xF4000, 0xFC000, "Legacy patterns in USR"),
         (0xFC000, 0xFD000, "Settings")],
        ["tools/fm1pkg_make.py#L27-L36", "firmware/hal/fm1_flash_map.h#L83-L95",
         "firmware/src/platform.c#L135-L151", "firmware/src/platform.c#L325-L353",
         "firmware/src/platform.c#L654-L657", "firmware/src/ota.c#L36-L38",
         "firmware/src/ota.c#L322-L324", "firmware/loader/ldr_core.c#L41-L43",
         "firmware/loader/ldr_core.c#L101-L112"],
        "Owner reset is SMK-only. No FM-1 store exemption from loader record cleanup.",
    ),
    "coralflower": _screen(
        "FicusFicusov/CoralFlower/blob/3316b0905da06ad18136d1fb33b6dd027dcef6c9",
        [(0x93000, 0xFC000, _RECORD),
         (0x97000, 0xA0000, "VA, FM6 stores, settings and FM6 bank A"),
         (0xA0000, 0xA4000, "BLE and sequencer extension"),
         (0xB6000, 0xC2000, "Loop and sequencer pairs"),
         (0xC2000, 0xD2000, "Sequencer, tone and pattern storage"),
         (0xD2000, 0xDC000, "Remaining tweaked pattern pairs"),
         (0xDC000, 0xE0000, "User preset banks"),
         (0xFC000, 0xFF000, "Global pair and FM6 bank B")],
        ["tools/fm1pkg_make.py#L213-L227", "firmware/hal/fm1_flash.h#L39-L54",
         "firmware/src/coralflower.c#L65-L69", "firmware/src/coralflower.c#L152",
         "firmware/src/storage.c#L21-L50", "firmware/src/storage.c#L95-L128",
         "firmware/src/cf_settings.c#L180-L195", "firmware/src/cf_backup.c#L158-L190",
         "firmware/src/ota.c#L33-L35", "firmware/src/ota.c#L312-L319",
         "firmware/loader/ldr_core.c#L38-L44", "firmware/loader/ldr_core.c#L208-L214"],
        "Factory reset erases both backup copies. Loader record cleanup can span all VM.",
    ),
}
