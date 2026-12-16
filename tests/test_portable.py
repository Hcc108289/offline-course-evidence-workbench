"""Check the installed new core and, when supplied separately, the real chain."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT=Path(__file__).resolve().parents[1]


class Portable(unittest.TestCase):
    def test_installed_core_and_private_handoff(self):
        with TemporaryDirectory(prefix="fictional course rig 中文 ") as td:
            p=Path(td)
            def run(*args,rc=0):
                z=subprocess.run([sys.executable,"-B",*map(str,args)],cwd=p,capture_output=True,
                                 timeout=90,check=False)
                self.assertEqual(z.returncode,rc,z.stderr.decode(errors="replace"))
                return z.stdout
            setup=ROOT/"tools/portable.py"
            build=p/"new.pyz"; repeat=p/"repeat.pyz"; local=p/"app only"
            digest=run(setup,"build",ROOT,build).decode().strip()
            self.assertEqual(run(setup,"build",ROOT,repeat).decode().strip(),digest)
            self.assertEqual(build.read_bytes(),repeat.read_bytes())
            run(setup,"install",build,"0"*64,local,rc=2)
            self.assertFalse(local.exists())
            run(setup,"install",build,digest,local)
            run(setup,"install",build,digest,local,rc=2)
            app=local/"Origin.pyz"
            self.assertIn(b"run",run(app,"--help"))
            empty=p/"not authorized"
            empty.mkdir()
            output=p/"private run"
            run(app,"--providers",empty,"run",p/"missing",output,rc=2)
            self.assertFalse(output.exists())
            configured=os.environ.get("ORIGIN_TEST_PROVIDERS")
            if configured:
                src=p/"fictional inputs"
                src.mkdir()
                def put(n,s):
                    (src/n).write_text(s,encoding="utf-8")
                put("roster.csv","label,source_id,week\nMap reader,00123,03/04\n")
                put("baseline.csv","id,name\n00123,Map reader\n")
                instances={"column-map.json":{"schema":"darwin.csv-map.v1","columns":[{"from":"source_id","to":"id"},{"from":"label","to":"name"}]},
                           "expected.json":{"schema":"origin.roster-expected.v1","roster":[{"id":"00123","name":"Map reader"}]},
                           "lessons.json":[{"id":"frame","title":"Fictional sampling lesson"}]}
                for n,obj in instances.items():
                    put(n,json.dumps(obj))
                def call(*args,rc=0):
                    out=run(app,"--providers",Path(configured).resolve(),*args,rc=rc)
                    return json.loads(out) if rc==0 else None
                v=call("run",src,output)
                self.assertEqual(v["status"],"WAITING_APPROVAL")
                self.assertIn(b"03/04",(output/"darwin/output.csv").read_bytes())
                self.assertEqual(v["stages"]["argus"]["verdict"],"TIED")
                target=output/"prometheus/export-v1/course-package.json"
                self.assertFalse(target.exists())
                call("approve",output,"0"*64,rc=2)
                self.assertFalse(target.exists())
                self.assertEqual(call("approve",output,v["receipt_sha256"],"--interrupt","after")["effect"],"EXPORT_UNKNOWN")
                self.assertTrue(target.is_file())
                original=target.read_bytes()
                self.assertEqual(call("reconcile",output)["effect"],"COMPLETED_LOCAL")
                self.assertEqual(target.read_bytes(),original)
                moved=p/"replay"
                self.assertEqual(call("replay",output,moved)["receipt_sha256"],v["receipt_sha256"])
                self.assertFalse((moved/"approval.json").exists())
                self.assertFalse((moved/"prometheus/export-v1/course-package.json").exists())
            extra=local/"keep"
            extra.write_bytes(b"untouched")
            run(setup,"uninstall",local,digest,rc=2)
            self.assertEqual(extra.read_bytes(),b"untouched")
            extra.unlink()
            run(setup,"uninstall",local,digest)
            self.assertFalse(local.exists())


