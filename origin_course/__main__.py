"""Run the pinned local course workflow, never publish."""
from argparse import ArgumentParser
import csv
from pathlib import Path
import sqlite3
import sys
from . import __version__
from .io_guard import Blocked,absent,enc,need,put
from .providers import load
from .workflow import check,read_input,run


def result(report,seal,effect):
    return {"schema":"origin.verification.v1","status":"VERIFIED",
            "preparation_status":report["status"],"effect":effect,
            "receipt_sha256":seal,"stages":report["stages"]}


def main(argv=None):
    p=ArgumentParser(description=__doc__)
    p.add_argument("--version",action="version",version=__version__)
    p.add_argument("--providers",type=Path,required=True)
    sub=p.add_subparsers(dest="action",required=True)
    for name,args in (
        ("run",("source","destination")),("verify",("workspace",)),
        ("approve",("workspace","sha256")),("reconcile",("workspace",)),
        ("replay",("workspace","destination")),
    ):
        a=sub.add_parser(name)
        for x in args:
            a.add_argument(x,type=str if x=="sha256" else Path)
        if name=="approve":
            a.add_argument("--interrupt",choices=("before","after"))
    a=p.parse_args(argv)
    try:
        with load(a.providers) as modules:
            prom=modules[1]
            if a.action=="run":
                out=run(read_input(a.source),a.destination,modules)
            else:
                report,sha,effect=check(a.workspace,modules)
                if a.action=="verify":
                    out=result(report,sha,effect)
                elif a.action=="replay":
                    out=run(read_input(a.workspace/"input"),a.destination,modules)
                    need(out["receipt_sha256"]==sha,"replay produced different integrated evidence")
                else:
                    native=a.workspace/"prometheus"
                    if a.action=="approve":
                        need(a.sha256==sha and report["status"]=="WAITING_APPROVAL" and effect in (
                            "WAITING_APPROVAL","APPROVAL_RECORDED_PENDING"),
                             "approval digest mismatch, prerequisite blocked or unresolved export")
                        approval=a.workspace/"approval.json"
                        if absent(approval):
                            put(approval,enc({"schema":"origin.local-approval.v1","origin_sha256":sha,
                                "draft_sha256":report["stages"]["prometheus"]["draft_sha256"]}))
                        if prom.operate(native,"status")["export"]=="WAITING":
                            prom.operate(native,"approve")
                        prom.run_export(native,a.interrupt)
                    else:
                        need(effect=="EXPORT_UNKNOWN","no unresolved native export to reconcile")
                        prom.operate(native,"reconcile")
                    out=result(*check(a.workspace,modules))
    except Blocked as e:
        print(str(e),file=sys.stderr)
        return 2
    except (ValueError,TypeError,KeyError,RecursionError,OSError,csv.Error,sqlite3.Error,ImportError):
        print("Local integrated workflow refused or could not complete.",file=sys.stderr)
        return 2
    sys.stdout.buffer.write(enc(out))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
