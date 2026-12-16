"""Fictional integrated CLI tests; requires explicitly staged pinned providers."""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT=Path(__file__).resolve().parents[1]
PROVIDERS=os.environ.get("ORIGIN_TEST_PROVIDERS")


class TestMissingProvider(unittest.TestCase):
    def test_never_runs_without_pin_sources(self):
        with TemporaryDirectory(prefix="no provider ") as p:
            f=Path(p)
            proc=subprocess.run([sys.executable,"-B","-S","-m","origin_course","--providers",
                               f/"absent","run",f/"also absent",f/"untouched"],cwd=ROOT,capture_output=True)
            self.assertEqual(proc.returncode,2)
            self.assertFalse((f/"untouched").exists())


@unittest.skipUnless(PROVIDERS,"explicit pinned provider directory required")
class CourseIntegrationTest(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory(prefix="Origin author workflow ")
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)
        self.inputs=self.root/"synthetic inputs"
        self.inputs.mkdir()
        self.roster=[{"id":"00123","name":"Sample Flower"} ,{"id":"03.04","name":"Sample Leaf"}]
        (self.inputs/"roster.csv").write_bytes(b'student,label,extra\r\n00123,Sample Flower,03/04\r\n03.04,Sample Leaf,\r\n')
        self.j("column-map.json",{"schema":"darwin.csv-map.v1","columns":[
            {"from":"student","to":"id"},{"from":"label","to":"name"}]})
        self.j("expected.json",{"schema":"origin.roster-expected.v1","roster":self.roster})
        self.j("lessons.json",[{"id":"sample-unit","title":"Fictional periodic motion"}])
        (self.inputs/"baseline.csv").write_bytes(
            b"id,name\n00123,Wrong Flower\n03.04,Sample Leaf\n")

    def j(self,name,value):
        (self.inputs/name).write_text(json.dumps(value,ensure_ascii=False),encoding="utf-8")

    def cli(self,*args,rc=0,module="origin_course",folder=ROOT,provider=PROVIDERS):
        e=dict(os.environ)
        e["PYTHONPATH"]=str(ROOT)
        p=subprocess.run([sys.executable,"-B","-S","-m",module,"--providers",provider,*map(str,args)],
                         cwd=folder,env=e,capture_output=True)
        self.assertEqual(p.returncode,rc,(args,p.stdout,p.stderr))
        if rc==0:
            return json.loads(p.stdout)
        self.assertEqual(p.stdout,b"")

    def test_shared_host_gate_approval_unknown_and_replay(self):
        ws=self.root/"waiting"
        r=self.cli("run",self.inputs,ws)
        self.assertEqual(r["status"],"WAITING_APPROVAL")
        self.assertEqual(r["stages"]["argus"]["verdict"],"IMPROVED")
        self.assertIn(b"00123,Sample Flower,03/04",(ws/"darwin"/"output.csv").read_bytes())
        self.assertEqual(json.loads((ws/"draft-course.json").read_bytes())["roster"],self.roster)
        self.assertFalse((ws/"prometheus"/"export-v1").exists())
        self.assertEqual(self.cli("verify",ws)["effect"],"WAITING_APPROVAL")
        h=r["receipt_sha256"]
        self.cli("approve",ws,"0"*64,rc=2)
        self.assertFalse((ws/"approval.json").exists())
        adapter=self.root/"second host"
        same=self.cli(self.inputs,adapter,module="origin_course.plugin",folder=self.root)
        self.assertEqual(same["receipt_sha256"],h)
        self.assertFalse((adapter/"prometheus"/"export-v1").exists())
        alternate=self.root/"called by external host"
        env={**os.environ,"PYTHONPATH":str(ROOT)}
        script=("import sys,json; from origin_course.plugin import prepare; "
                "print(json.dumps(prepare(*sys.argv[1:])))")
        called=subprocess.run([sys.executable,"-B","-S","-c",script,PROVIDERS,str(self.inputs),str(alternate)],
                              cwd=self.root,env=env,capture_output=True)
        self.assertEqual(called.returncode,0,(called.stdout,called.stderr))
        self.assertEqual(json.loads(called.stdout)["receipt_sha256"],h)
        self.assertFalse((alternate/"prometheus"/"export-v1").exists())
        self.assertEqual(self.cli("approve",ws,h,"--interrupt","after")["effect"],"EXPORT_UNKNOWN")
        export=ws/"prometheus"/"export-v1"/"course-package.json"
        before=export.read_bytes()
        self.assertEqual(before,(ws/"draft-course.json").read_bytes())
        self.cli("approve",ws,h,rc=2)
        self.assertEqual(self.cli("reconcile",ws)["effect"],"COMPLETED_LOCAL")
        self.assertEqual(export.read_bytes(),before)
        self.cli("reconcile",ws,rc=2)
        clone=self.root/"non publishing replay"
        self.assertEqual(self.cli("replay",ws,clone)["receipt_sha256"],h)
        self.assertFalse((clone/"prometheus"/"export-v1").exists())
        self.assertEqual(self.cli("verify",clone)["effect"],"WAITING_APPROVAL")
        self.assertEqual(sha256(before).hexdigest(),r["stages"]["prometheus"]["draft_sha256"])
        (clone/"draft-course.json").write_bytes(b"changed")
        self.cli("verify",clone,rc=2)

    def test_interruption_before_effect_cannot_authorize_a_repeat(self):
        ws=self.root/"before local write"
        report=self.cli("run",self.inputs,ws)
        self.assertEqual(self.cli("approve",ws,report["receipt_sha256"],"--interrupt","before")
                         ["effect"],"EXPORT_UNKNOWN")
        self.assertEqual(self.cli("reconcile",ws)["effect"],"EXPORT_UNKNOWN")
        self.assertFalse((ws/"prometheus"/"export-v1").exists())
        self.cli("approve",ws,report["receipt_sha256"],rc=2)

    def test_missing_baseline_stops_after_two_native_passes(self):
        (self.inputs/"baseline.csv").write_bytes(b"id,name\n00123,Sample Flower\n")
        ws=self.root/"lack one case"
        report=self.cli("run",self.inputs,ws)
        self.assertEqual(report["status"],"STOPPED")
        self.assertEqual(report["stop_reason"],"ARGUS_COMPARISON_INCOMPLETE")
        self.assertEqual(report["stages"]["darwin"]["status"],"VERIFIED")
        self.assertEqual(report["stages"]["prometheus"]["status"],"DRAFT_VERIFIED_NOT_EXPORTED")
        self.assertEqual(report["stages"]["argus"]["verdict"],"UNKNOWN")
        self.cli("approve",ws,report["receipt_sha256"],rc=2)
        self.assertEqual(self.cli("verify",ws)["effect"],"NOT_READY")
        self.assertFalse((ws/"approval.json").exists())
        self.assertFalse((ws/"prometheus"/"export-v1").exists())

    def test_bad_source_fails_before_scheduling_and_changed_pin_never_runs(self):
        (self.inputs/"roster.csv").write_bytes(b"student,label\nA,\nB\n")
        ws=self.root/"unsupported roster"
        bad=self.cli("run",self.inputs,ws)
        self.assertEqual(bad["stages"]["darwin"]["status"],"BLOCKED")
        self.assertEqual(bad["stages"]["prometheus"]["status"],"NOT_RUN")
        self.assertFalse((ws/"prometheus").exists())
        self.cli("verify",ws)
        fake=self.root/"fake provider"
        shutil.copytree(PROVIDERS,fake)
        pin=fake/"darwin_lab"/"csv_workflow.py"
        pin.write_bytes(pin.read_bytes()+b"\n")
        rejected=self.root/"before imports"
        self.cli("run",self.inputs,rejected,provider=fake,rc=2)
        self.assertFalse(rejected.exists())
        clean=self.root/"extra provider file"
        shutil.copytree(PROVIDERS,clean)
        (clean/"darwin_lab"/"unexpected.py").write_text("# unapproved extra source\n")
        self.cli("run",self.inputs,rejected,provider=clean,rc=2)
        self.assertFalse(rejected.exists())


if __name__=="__main__":
    unittest.main()
