"""Fixed host adapter for preparation only. No offer, approval or external execution."""
from argparse import ArgumentParser
import csv
from pathlib import Path
import sqlite3
import sys
from .io_guard import enc
from .providers import load
from .workflow import read_input,run


def prepare(provider_directory,input_directory,new_run):
    """Prepare a private run using synchronous code and exact pinned providers."""
    with load(Path(provider_directory)) as providers:
        return run(read_input(Path(input_directory)),Path(new_run),providers)


def main(argv=None):
    p=ArgumentParser(description=__doc__)
    p.add_argument("--providers",type=Path,required=True)
    p.add_argument("source",type=Path)
    p.add_argument("destination",type=Path)
    a=p.parse_args(argv)
    try:
        result=prepare(a.providers,a.source,a.destination)
    except (ValueError,TypeError,KeyError,RecursionError,OSError,csv.Error,sqlite3.Error,ImportError):
        print("Local adapter could not prepare the workflow.",file=sys.stderr)
        return 2
    sys.stdout.buffer.write(enc(result))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
