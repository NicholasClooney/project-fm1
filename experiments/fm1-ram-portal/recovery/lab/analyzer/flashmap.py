"""Offline, read-only range checks. Never authorizes installation."""
import argparse
import hashlib
import json
import re
import tomllib
from pathlib import Path

PROFILES = json.loads(Path(__file__).with_name("profiles.json").read_text())
S = 4096


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def overlap(a, b, c, d):
    return a < d and c < b


def inspect(p, start, end, previous=None):
    hits, sectors = [], set()
    for low, high, reason in p["claims"]:
        a, b = int(low, 0), int(high, 0)
        if overlap(a, b, start, end):
            hits.append([hex(max(a, start)), hex(min(b, end)), reason])
            sectors.update(range(max(a, start), min(b, end), S))
    # Upper bound only. Never infer an install is safe from app_end alone.
    target = int(p.get("install_end") or "0", 0)
    if target and overlap(0x4000, target, start, end):
        hits.append(["app", hex(target), "Application slot"])
    if target and previous and target < previous and overlap(target, previous, start, end):
        hits.append([hex(target), hex(previous), "Possible slot-shrink erase under LDR_SLOT_SWITCH"])
    return dict(name=p["name"], status="BLOCK" if hits else "UNKNOWN",
                runtime_conflict_KiB=4*len(sectors), conflicts=hits, notes=p["notes"])


def source(root):
    # Only literal maps are evaluated. Never execute a source tree.
    h = (root/"app.h").read_text()
    conf = tomllib.loads((root/"fm1.toml").read_text())
    body = re.sub(r'/\*.*?\*/|//[^\n]*', '', h, flags=re.S)
    maps = re.findall(r'^\s*#\s*define\s+APP_STORE_MAP\s*\{([^}]*)\}', body, re.M)
    if len(maps) != 1 or re.search(r'APP_STORE_(POOL|HOME|SPARE)', body):
        raise ValueError("Missing, conditional or custom map requires manual review")
    claims = []
    for word in maps[0].replace(chr(92),'').rstrip().rstrip(',').split(','):
        if not re.fullmatch(r'\s*0[xX][0-9a-fA-F]+[uU]?\s*', word):
            raise ValueError("Only literal hex pairs supported")
        a = int(word.strip().rstrip('uU'), 16)
        if a%S or a+2*S>0x100000:
            raise ValueError("Invalid store address")
        claims.append([hex(a),hex(a+2*S),"APP_STORE_MAP"])
    app_end = conf.get('app_end',0x93000)
    if not 0x93000 <= app_end <= 0xe0000 or app_end%S:
        raise ValueError("Unsupported app_end")
    return dict(name=root.name,install_end=hex(app_end),claims=claims,
                notes="Only declared A/B pairs and app_end checked. Build overrides, raw data, special erases and releases unverified.")


def package(path):
    sig=digest(path)
    return next((p for p in PROFILES if p.get('fwsc_sha256')==sig),
                dict(name=path.name,claims=[],notes="Unrecognized SHA-256 " + sig + ". No source match."))


def report():
    print("# FM-1 internal recovery | Static occupancy screen\n")
    print("From 0xB9000, in KiB. **X** = declared conflict, **?** = unproven. No row is cleared for flashing. The final column counts the union of documented conflicts, not an exact occupancy measurement.\n")
    print("| Snapshot | 64 | 96 | 124 | 128 | 140 | Known overlap at 140 KiB |")
    print("|---|---|---|---|---|---|---|")
    for p in PROFILES:
        checks=[inspect(p,0xb9000,0xb9000+n*1024) for n in (64,96,124,128,140)]
        print("|",p["name"],"|"," | ".join("X" if c["conflicts"] else "?" for c in checks),
              "|",checks[-1]["runtime_conflict_KiB"] or "?", "|")
    print("\n## Evidence\n")
    for p in PROFILES:
        links=[]
        for path,ref in p['references'].items():
            lo,hi=ref['lines'].split('-')
            label=f"{path} L{lo}–{hi}"
            links.append(f"[{label}](https://github.com/{p['repo']}/blob/{p['commit']}/{path}#L{lo}-L{hi})" if p['repo'] else label)
        print("###",p["name"],"\n")
        print(p["notes"],"\n")
        print(" · ".join(links),"\n")
        for a,b,role in inspect(p,0xb9000,0xdc000)["conflicts"]:
            print(f"- {role} [{a}, {b})")
        print()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path',type=Path,nargs='?',help='Firmware source directory with app.h and fm1.toml, or a .fwsc file')
    parser.add_argument('--start',type=lambda s:int(s,0),default=0xb9000)
    parser.add_argument('--kib',type=int,default=140)
    parser.add_argument('--previous-end',type=lambda s:int(s,0))
    parser.add_argument('--report',action='store_true',help='Fixed comparison matrix, ignores range flags')
    args=parser.parse_args()
    if args.report:
        report()
        return
    a,b=args.start,args.start+args.kib*1024
    if a%S or b%S or not 0x97000<=a<b<=0xe0000:
        parser.error("Use aligned nonempty ranges inside [0x97000,0xE0000)")
    if args.previous_end is not None and (args.previous_end%S or not 0x93000<=args.previous_end<=0xe0000):
        parser.error("Invalid previous app_end")
    profiles=PROFILES
    if args.path:
        try:
            profiles=[source(args.path) if args.path.is_dir() else package(args.path)]
        except (OSError,ValueError,TypeError) as exc:
            parser.error(str(exc))
    result=[inspect(p,a,b,args.previous_end) for p in profiles]
    print(json.dumps({"interval":[hex(a),hex(b)],"previous_end":args.previous_end,"install_authorized":False,"results":result},indent=2))
    raise SystemExit(3 if any(d['conflicts'] for d in result) else 4)


if __name__=='__main__':
    main()
