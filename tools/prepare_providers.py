"""Extract exact reviewed first-party provider source members from local release ZIPs.
No remote access, import or unrestricted extraction. Use trusted releases only.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import json
from zipfile import BadZipFile, ZipFile

MAX_ARCHIVE=2*1024*1024
MAX_SOURCE=256*1024
BUNDLES=(
 ("8d8e10c7a84bb3070a4139425f7c2d9202d17de4413ac68393d7267b86d8ef91",
  "skill-eval-receipts","skill_eval_receipts",("__init__.py","core.py","decision.py","files.py")),
 ("4caa092f10c700d85a653468467a867da3054b6762121bcbb25bbf72543a2c3d",
  "offline-workflow-lab","darwin_lab",("__init__.py","csv_workflow.py")),
 ("a8dd65c13f4c91d49e628440e429931f5f6fc6fa40c26bd03fb28476e8b66960",
  "offline-course-handoff","prometheus_course",("__init__.py","core.py")),
)

def extract(archives,dest):
    members={}
    for path,(digest,root,mod,parts) in zip(archives,BUNDLES,strict=True):
        if path.is_symlink() or not path.is_file() or path.stat().st_size>MAX_ARCHIVE:
            raise ValueError("expected a trusted local review ZIP")
        content=path.read_bytes()
        if len(content)>MAX_ARCHIVE or sha256(content).hexdigest()!=digest:
            raise ValueError("archive bytes did not match a reviewed provider release")
        from io import BytesIO
        with ZipFile(BytesIO(content)) as z:
            for n in parts:
                rp=f"{mod}/{n}"
                name=f"{root}/{rp}"
                if z.namelist().count(name)!=1 or z.getinfo(name).file_size>MAX_SOURCE:
                    raise ValueError("reviewed module shape differs")
                members[rp]=z.read(name)
    dest.mkdir(mode=0o700)
    for rp,data in members.items():
        path=dest/rp
        if not path.parent.exists():
            path.parent.mkdir(mode=0o700)
        with path.open("xb") as out:
            out.write(data)
    return {rp:sha256(v).hexdigest() for rp,v in sorted(members.items())}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("argus","darwin","prometheus","new_dir"):
        p.add_argument(n,type=Path)
    a=p.parse_args()
    try:
        print(json.dumps({"status":"CHECKED_LOCAL_PROVIDER_FILES",
             "hashes":extract((a.argus,a.darwin,a.prometheus),a.new_dir)},sort_keys=True))
    except (BadZipFile,OSError,ValueError,KeyError):
        p.exit(2,"Provider staging refused: use the exact local reviewed versions and a new directory.\n")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
