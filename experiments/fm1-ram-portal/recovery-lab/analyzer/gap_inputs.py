"""Offline physical layout evidence. Source screens never attest Hub packages."""
import csv
import json
from functools import cache
from pathlib import Path

from flashmap import PROFILES

REPORT = Path(__file__).resolve().parents[2] / "hub/report"

# Freeze identities independently of CSV order and cache updates. The first
# ten pins come from the Hub audit, the rest from the M36 release-tree review.
PINS = {
    "sloop": (
        "2.8.5", "b0446effb840740a3aa5c386ce004e79334e4f833d48d82a9eb5edbfde92ae67",
        "https://github.com/isod89/sloop-fm1/blob/bac9c05ea7627449405aa10e48da21d75b6c8c56/firmware/src/eng_sample.c#L44-L47",
    ),
    "jiant": (
        "V10.9.28", "30b85b728e735b6e807d1a487b4a2e7079038f86164467abfb4b3782eb7c8b0f",
        "https://github.com/juanjiant-bit/JIANT/blob/43e44b618348164ec59dacacb98822bc75215fe9/firmware/src/storage.c#L214-L215",
    ),
    "skiff": (
        "2.8", "a1823a4dc42b130fb7b29272fc093610a21dca7dead790c1bfa387c8852a1d8e",
        "https://github.com/illuminus5/skiff/blob/8df2d05dd7ded400a22a272ad514db3619814a8b/firmware/src/eng_sample.c#L45-L61",
    ),
    "felucca": (
        "1.8.5", "c4d82ec1a7f9fc2bfac3becaae0c871144d9143a7b79659bfce7fd8e7e95688f",
        "https://github.com/hugelton/Felucca/blob/f5b8b5d84fa322ec662f8918d78701a7366345d9/firmware/src/eng_sample.c#L45-L47",
    ),
    "amb": (
        "1.3.3", "e914a867ca9a817830cfb364d375ec5870a0edb68b542570840e8a327fe022c9",
        "https://github.com/charlesvestal/fm1-amb/blob/b552bd0b62843894b737e43c90c63b323fb409ca/app/app.h#L18-L21",
    ),
    "fmini": (
        "2.6.0", "625f315af1dcc78ee4251c1626a31b967667c4f396f1bcca454c570930979cf4",
        "https://github.com/ruppert/fmini-1/blob/02f5c53b09e85c132fba01132935218a5a737cff/firmware/src/storage.c#L200-L203",
    ),
    "obervave": (
        "4.0", "17724f28fec093f7a21a126a535b46126c6e090ed98a0b8bc83751493201f6a3",
        "https://github.com/zvenson/obervave/blob/f90e541a7748b0922be3ff7a2c43deafe7660dbf/firmware/src/platform.c#L140-L150",
    ),
    "mutable": (
        "2.5", "732081bd3a85aa4b631b1706f66cb60832e943bfd8c305108fc7dee1d077dab2",
        "https://github.com/kidbee85-beep/mutable-dreams/blob/473862a600b3f1d115a8094817043026e14e9ac2/app/target_storage.h#L20-L23",
    ),
    "x0x": (
        "1.3.1", "bf42d520804739ce298ebbfdb13176731851b85f95c4c451ce646bc31f91d07b",
        "https://github.com/charlesvestal/fm1-x0x/blob/37dbb026c7445a04f01b1c77e23fbdf8d362450e/firmware/src/app/slots.c#L15-L17",
    ),
    "coralflower": (
        "8.0.2", "73aa165f10e0340b53fe6d8b5b656b6e68ade46610bf0ef86aaabf9e91e594e1",
        "https://github.com/FicusFicusov/CoralFlower/blob/3316b0905da06ad18136d1fb33b6dd027dcef6c9/firmware/src/storage.c#L115-L124",
    ),
    "frasil": (
        "3.5", "957e9ee83e6293a7b2f85809350ab625db9e69e7602c0eb921c5436a18f05703",
        "https://github.com/styvesgoupil/frasil/blob/caf52c70cf71a96765976b0e668b9f6a3e1fbbc2/app/app.h#L84-L94",
    ),
    "clipper": (
        "1.3.1", "b29d53498a7bc40eb6d8409270b15b53576a6d116c2839217ac6210bf96e752a",
        "https://github.com/isod89/clipper-fm1/blob/7bc15a950a8b3fd51aec280514905448e4faaf1b/firmware/src/storage.c#L19-L23",
        "https://github.com/isod89/clipper-fm1/blob/7bc15a950a8b3fd51aec280514905448e4faaf1b/firmware/src/ota.c#L309",
    ),
    "grimm": (
        "3.0", "0730994764986566214bc2053512f06a88b955c1fc46412d5f4a300a9f9a8112",
        "https://github.com/GRiMMBIENT/grimm/blob/2f516c3de64ca6fe433d2b8d9a37134f9489e8a1/firmware/src/flash_map.h#L5-L13",
        "https://github.com/GRiMMBIENT/grimm/blob/2f516c3de64ca6fe433d2b8d9a37134f9489e8a1/firmware/src/ota.c#L309",
    ),
    "melodee": (
        "1.6.1", "8555dc54670a9e39b352e228cf5fb5ecc877fc2b702f19631f155dd85e58ba66",
        "https://github.com/keremimo/melodee/blob/165d177a425944f3d30b0b669255a6ed0050c3a5/firmware/src/storage.c#L40-L53",
        "https://github.com/keremimo/melodee/blob/165d177a425944f3d30b0b669255a6ed0050c3a5/firmware/src/ota.c#L317",
    ),
    "choralroot": (
        "0.47", "8d23af9e0c6634058ded1cf74c8d22cd2b593894f3962ff1c503b0262069a2b1",
        "https://github.com/Quixotic7/ChoralRootFM1/blob/173ae225efe0ccd14572d59a7b3c9988d6ab9b24/firmware/hal/fm1_flash_map.h#L145-L166",
        "https://github.com/Quixotic7/ChoralRootFM1/blob/173ae225efe0ccd14572d59a7b3c9988d6ab9b24/firmware/src/ota.c#L325",
    ),
    "h1": (
        "0.4.0", "e4c76478e8093d89a108d0f11e8ad3cae299a239ae950eb1cd2a1abafa8045a1",
        "https://github.com/jakehandy/h1/blob/d239dbf2133ad75c9c4cc6168c5a1ed64f959977/app/app.c#L251-L261",
    ),
    "ghoulbox": (
        "2.4.1", "306b95a341a49f90d17fb4b555d91c10fef8de04ef5d18a4ff8a7ab41c205886",
        "https://github.com/jasonpersinger/ghoulbox-fm1-dungeon-synth/blob/3b61f24384bcbe32b95c49c8e898c6a56ad92758/firmware/src/storage.c#L24-L33",
        "https://github.com/jasonpersinger/ghoulbox-fm1-dungeon-synth/blob/3b61f24384bcbe32b95c49c8e898c6a56ad92758/firmware/src/ota.c#L298",
    ),
    "loom": (
        "0.41", "135e3e7f57f94f0d7cae8c6ba2784fa1c828fb3692d404e83b266e5d20e7c5e3",
        "https://github.com/charlesvestal/fm1-loom/blob/53cb8182bc280b4e857ab2df4bffdac263894f34/app/app.h#L33-L61",
    ),
    "niagara": (
        "0.5", "45810215988134220278a0dcd8ef397ad580c28d1a84e925cd5d391f1b421f59",
        "https://github.com/evanyerburgh/niagara-drift/blob/f6cc8f5617609e4e23f8fef3a9a2b3cd866014d9/firmware/src/storage.c#L20-L25",
        "https://github.com/evanyerburgh/niagara-drift/blob/f6cc8f5617609e4e23f8fef3a9a2b3cd866014d9/firmware/src/ota.c#L342",
    ),
    "dub": (
        "1.6.2", "1745bbdb604654cf201bb772d71bf0903902e1c1491a442f9ea6d1849d70623f",
        "https://github.com/sbegueria/fm1-dub/blob/d6a40fdb2285069521ea5cda0a9e8c1b08286b55/firmware/src/storage.c#L175-L188",
        "https://github.com/sbegueria/fm1-dub/blob/d6a40fdb2285069521ea5cda0a9e8c1b08286b55/firmware/src/ota.c#L297",
    ),
}

# Historical exclusions retained by the expanded reviews. AUDIT is not a search window.
AUDIT = (0xC2000, 0xD2000)
SAMPLES = (0xA0000, 0xDC000, "User samples 1–3")
PRESETS = (0xDC000, 0xE0000, "Presets")
GLOBAL = (0xFC000, 0xFE000, "Global pair")
OTA = (0xE0000, 0xE5000, "erase: potential OTA staging only")
AUDIT_CLAIMS = {
    "sloop": [SAMPLES],
    "jiant": [(0xA0000, 0xD8000, "Song objects (HEAD only, release unconfirmed)")],
    "skiff": [SAMPLES],
    "felucca": [SAMPLES],
    "amb": [(0xFC000, 0xFD000, "Mapped project sector"),
            (0xDC000, 0xDD000, "Mapped panel sector")],
    "fmini": [(0xA0000, 0xBA000, "13 preset pairs")],
    "obervave": [],  # Only the audited window has a negative finding.
    "mutable": [(0xC0000, 0xC2000, "Last contiguous pair"),
                (0xDA000, 0xDB000, "Next mapped sector")],
    "x0x": [SAMPLES],
    "coralflower": [(*AUDIT, "Sequencer, tone and pattern storage")],
}
RELEASE_CLAIMS = {
    "frasil": [(0xCC000, 0xDE000, "Store pairs"), GLOBAL],
    "clipper": [(0x97000, 0xA0000, "Projects and autosave"), SAMPLES, PRESETS,
                (0xE5000, 0xE7000, "FM6"), (0xE7000, 0xFB000, "Fourth sample"), OTA],
    "grimm": [(0x97000, 0xDF000, "Samples"), (0xDF000, 0xE0000, "Reserved sector"),
              (0xE5000, 0xE8000, "Saves"), (0xFD000, 0xFF000, "Saves"),
              (0xFC000, 0xFD000, "Settings"), OTA],
    "melodee": [(0x93000, 0x9F000, "Presets"), (0x9F000, 0xA0000, "FM6"),
                (0xA0000, 0xC8000, "Project pool"),
                (0xC8000, 0xCB000, "Unknown shared preset allocation"),
                (0xCB000, 0xE0000, "erase: res.c sector loop overrides old comments"),
                (0xE5000, 0xFB000, "Expansion"), OTA],
    "choralroot": [(0x93000, 0x9F000, "write: FM1 resources"),
                   (0x9F000, 0xDC000, "BLE, CZ, tones and loops"),
                   (0xDC000, 0xE0000, "write: FM1 res2.bin"), OTA],
    "h1": [(0xC8000, 0xDC000, "Ring storage"), PRESETS, GLOBAL],
    "ghoulbox": [(0x97000, 0xA0000, "Projects and FM6"), SAMPLES, PRESETS,
                 (0xE5000, 0xE7000, "Autosave"), (0xE7000, 0xE8000, "Sound bank"), OTA],
    "loom": [(0x97000, 0xC1000, "Projects"), (0xC1000, 0xDC000, "Samples"),
             (0xE5000, 0xFC000, "Samples"), (0xDC000, 0xE0000, "Calibration and presets"),
             (0xE0000, 0xE5000, "OTA reservation, erase unverified")],
    "niagara": [(0x97000, 0xA0000, "Store pairs"), (0xDC000, 0xE0000, "Store pairs"),
                (0xFC000, 0xFF000, "Storage"), (0xE1000, 0xE2000, "Restore journal"), OTA],
    "dub": [(0x97000, 0xDB000, "17 frames"), (0xDC000, 0xDE000, "Calibration"),
            (0xFC000, 0xFE000, "Legacy project pair"), OTA],
}
EXTRA_REFS = {
    "clipper": ["firmware/src/eng_sample.c#L44-L45", "firmware/hal/fm1_flash.h#L39-L48"],
    "melodee": ["firmware/src/res.c#L14-L20", "firmware/src/res.c#L66"],
    "choralroot": ["firmware/src/storage.c#L31-L46"],
    "h1": ["app/app.c#L336-L340", "app/app.c#L472", "app/app.h#L19-L23"],
    "ghoulbox": ["firmware/src/eng_sample.c#L45-L47"],
    "niagara": ["firmware/src/storage.c#L55-L60", "firmware/src/storage.c#L153",
                "firmware/src/restore_core.c#L21", "firmware/src/restore_core.c#L84",
                "firmware/src/main.c#L161-L166"],
    "dub": ["firmware/src/storage.c#L23-L26", "firmware/src/storage.c#L75",
            "firmware/src/storage.c#L360", "firmware/src/storage.c#L489"],
}


def combine_reviews(*groups):
    reviews = {}
    for group in groups:
        for key, review in group.items():
            if key in reviews or key in RELEASE_CLAIMS or key not in PINS:
                raise ValueError(f"Unexpected or duplicate review: {key}")
            if not review["refs"]:
                raise ValueError(f"Missing source references: {key}")
            reviews[key] = review
    if reviews.keys() != PINS.keys() - RELEASE_CLAIMS.keys():
        raise ValueError("Incomplete Top 10 review")
    return reviews


@cache
def top10():
    # Two review modules reuse the pins and historical claims above.
    import top10_a
    import top10_b
    import top10_c
    return combine_reviews(top10_a.EVIDENCE, top10_b.EVIDENCE, top10_c.EVIDENCE)


def partitions(row, table):
    spans = {}
    for key in ("VM", "PRCT", "BTIF", "USR", "KOPOOL2", "KOPOOL3"):
        if key in table:
            start, length = table[key]
            if not 0 <= start < start + length <= 0x100000:
                raise ValueError(f"Invalid {key} partition")
            spans[key] = start, start + length
        if key in ("VM", "BTIF", "USR"):
            csv_span = None
            if row[key]:
                lo, hi = row[key].split("–")
                csv_span = int(lo, 16), int(hi, 16) + 1
            if csv_span != spans.get(key):
                raise ValueError(f"Inconsistent {key} partition")
    return spans


def hub_target(row, rank, cache):
    key, sha = row["ID"], row["SHA256"]
    target = dict(id=key, version=row["版本"], sha256=sha, rank=rank,
                  installs=int(row["Hub累计安装"]) if row["Hub累计安装"] else None,
                  evidence="Hub package", windows=None, install_end=None, claims=[],
                  refs=[f"hub/report/FM1-Hub-530.csv:{rank + 1}", f"cache.json by_sha256/{sha}"],
                  unknowns=["Runtime layout, install end, VM wipe and migration unverified."],
                  provisional=None)
    if cache["by_id"].get(key) != sha or sha not in cache["by_sha256"]:
        target["unknowns"].append("Unmatched package identity.")
        return target
    spans = partitions(row, cache["by_sha256"][sha]["table"])
    target["vm"] = spans.get("VM")
    target["claims"] = [(*span, name) for name, span in spans.items() if name != "VM"]
    if "VM" in spans:
        target["refs"].append("VM [%#x,%#x) subject to wipe" % spans["VM"])
    if key not in PINS:
        return target
    version, digest, *refs = PINS[key]
    if (version, digest) != (row["版本"], sha):
        target["unknowns"].append("Source review identity mismatch.")
        return target
    blockers = []
    if key in top10():
        if row["证据链接"] != refs[0] or not row["源码依据"]:
            target["unknowns"].append("Missing or changed audit reference.")
            return target
        review = top10()[key]
        windows, claims = review["windows"], review["claims"]
        blockers = review["unknowns"]
        refs = list(dict.fromkeys([*refs, *review["refs"]]))
    else:
        windows = [(0x93000 if key in ("melodee", "choralroot") else 0x97000, 0xE0000)]
        claims = RELEASE_CLAIMS[key]
        base = "/".join(refs[0].split("/")[:7])  # through the commit
        refs.extend(f"{base}/{path}" for path in EXTRA_REFS.get(key, []))
    low, high = spans.get("VM", (0, 0))
    if any(type(a) is not int or type(b) is not int or not low <= a < b <= high
           for a, b in windows):
        target["unknowns"].append("Reviewed window outside VM.")
        return target
    target["provisional"] = {
        **{k: v for k, v in target.items() if k != "provisional"},
        "windows": windows,
        "claims": list(dict.fromkeys(target["claims"] + claims)),
        "refs": target["refs"] + refs, "evidence": "Provisional partial source review",
        "unknowns": target["unknowns"] + blockers + [
            "Source pins not independently verified offline or matched to package contents.",
            "Outside screened window unknown. Platform erases unverified.",
        ],
    }
    return target


def profile_target(profile):
    refs = []
    for path, pin in profile["references"].items():
        if profile["repo"]:
            path = f"https://github.com/{profile['repo']}/blob/{profile['commit']}/{path}"
        refs.append(f"{path}#L{pin['lines'].replace('-', '-L')} sha256={pin['sha256']}")
    end = profile.get("install_end")
    claims = [(int(a, 16), int(b, 16), reason) for a, b, reason in profile["claims"]]
    # The profile matrix audits only these 140 KiB. Sleep 3 additionally
    # documents the complete sequence of standard pairs around the gap.
    window = (0x97000, 0xE0000) if profile["name"] == "Tidepool Sleep 3" else (0xB9000, 0xDC000)
    return dict(id=profile["name"], rank=None, installs=None, version=profile["commit"],
                sha256=profile.get("fwsc_sha256"), evidence="Provisional source profile",
                refs=refs, claims=claims, install_end=int(end, 16) if end else None,
                windows=[window] if end else None,
                unknowns=[profile["notes"], "Partial source map. Verify pinned files before use."],
                provisional=None)


def targets():
    cache = json.loads((REPORT / "cache.json").read_text(encoding="utf-8"))
    with (REPORT / "FM1-Hub-530.csv").open(encoding="utf-8-sig", newline="") as stream:
        for rank, row in enumerate(csv.DictReader(stream), 1):
            yield hub_target(row, rank, cache)
    for profile in PROFILES:
        yield profile_target(profile)
