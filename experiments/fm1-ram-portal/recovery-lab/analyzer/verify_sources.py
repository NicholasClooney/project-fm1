"""Verify local sources already downloaded at pinned commits. Reads files only."""
import argparse
from pathlib import Path
from flashmap import digest, PROFILES
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("root",type=Path,help="Parent of repo-name-main directories for public snapshots")
parser.add_argument("sleep3",type=Path,help="tp directory from Sleep 3")
args=parser.parse_args()
bad=[]
for profile in PROFILES:
    root=args.root/(profile["repo"].split("/")[-1]+"-main") if profile["repo"] else args.sleep3
    for path,ref in profile["references"].items():
        item=root/path
        if not item.is_file() or digest(item)!=ref['sha256']:
            bad.append(str(item))
    print(profile['name'],root)
if bad:
    raise SystemExit("Missing/changed files: "+", ".join(bad))
print("All reference hashes match.")
