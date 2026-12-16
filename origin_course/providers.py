"""Load only these exact authorized historical provider sources.

This is a fixed allowlist, not an install/run-by-path API or sandbox.
"""
from contextlib import contextmanager
from importlib import import_module
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from .io_guard import directory,h,need,put,raw

PINS={
 "darwin_lab/__init__.py":"407fcfd3a5f05c9e6ee988f28216ab4c0b0e5f49a561c155c7824db34f4171ef",
 "darwin_lab/csv_workflow.py":"f076d2c11dae5549e255bc44eb4ded945a0e92fe5c85c01915ef2f8b1f8951b5",
 "prometheus_course/__init__.py":"b636712a2024350c82125b310df23dba007b423050793eca3304dd951aaf2084",
 "prometheus_course/core.py":"39f48bd77fde83d834df0d3fe328b800562135a6505cb1ded8614c7953efc5dc",
 "skill_eval_receipts/__init__.py":"483a76a17e3bfabde82f21480d594974718c278c3e3c89dccdff61ff77766f74",
 "skill_eval_receipts/core.py":"f2f1160b079f3cb92fed1c939c76e6e57ff2c792f3a82d5ec29841512ecc2a49",
 "skill_eval_receipts/decision.py":"5a0019443c64dbe802de314743b7ebeff66b927c9876d8fb76818e9d8e718ca2",
 "skill_eval_receipts/files.py":"2a11545f7993578ac17961a3c10abe0e225726ae7b4eda25e7364c82995de705",
}
PACKAGES={n.split("/")[0] for n in PINS}


def covered(name):
    return name.split(".")[0] in PACKAGES


@contextmanager
def load(providers):
    directory(providers)
    need({p.name for p in providers.iterdir()} in (PACKAGES,PACKAGES|{"PROVIDERS.json"}),
         "unexpected provider root members")
    for n in PACKAGES:
        p=providers/n
        directory(p)
        need({x.name for x in p.iterdir()}=={Path(k).name for k in PINS if k.startswith(n+"/")},
             "unexpected provider package members")
    authorized={n:raw(providers/n) for n in PINS}
    need({n:h(b) for n,b in authorized.items()}==PINS,"pinned provider digest mismatch")
    need(not any(covered(n) for n in sys.modules),"provider namespace is already loaded")
    with TemporaryDirectory(prefix="origin-pinned-") as tmp:
        root=Path(tmp)
        for n,b in authorized.items():
            path=root/n
            path.parent.mkdir(exist_ok=True)
            put(path,b)
        old=sys.dont_write_bytecode
        sys.path.insert(0,tmp)
        sys.dont_write_bytecode=True
        try:
            darwin=import_module("darwin_lab.csv_workflow")
            prometheus=import_module("prometheus_course.core")
            argus=import_module("skill_eval_receipts")
            yield darwin,prometheus,argus
        finally:
            sys.dont_write_bytecode=old
            sys.path.remove(tmp)
            for key in list(sys.modules):
                if covered(key):
                    del sys.modules[key]
