"""Bounded data reads and non-overwriting receipts."""
from hashlib import sha256
import json
import os
import stat

CAP=256*1024
HEX=set("0123456789abcdef")


class Blocked(ValueError):
    pass


def need(ok,m):
    if not ok:
        raise Blocked(m)


def h(b):
    return sha256(b).hexdigest()


def enc(o):
    return (json.dumps(o,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def dec(b):
    def pairs(items):
        d=dict(items)
        need(len(d)==len(items),"duplicate JSON key")
        return d
    def reject(_):
        raise Blocked("invalid nonfinite number")
    return json.loads(b.decode("utf-8-sig"),object_pairs_hook=pairs,parse_constant=reject)


def raw(path,limit=CAP):
    m=path.lstat()
    need(stat.S_ISREG(m.st_mode) and not getattr(m,"st_file_attributes",0)&0x400 and m.st_size<=limit,
         "unsafe input file or size")
    with path.open("rb") as f:
        b=f.read(limit+1)
    need(len(b)==m.st_size,"file changed during reading")
    return b


def directory(path):
    m=path.lstat()
    need(stat.S_ISDIR(m.st_mode) and not getattr(m,"st_file_attributes",0)&0x400,
         "expected real local directory")


def absent(path):
    return not (path.exists() or path.is_symlink())


def put(path,b):
    with path.open("xb") as f:
        f.write(b)
        f.flush()
        os.fsync(f.fileno())
