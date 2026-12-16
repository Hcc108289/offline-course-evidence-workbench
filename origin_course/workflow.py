"""Same native tools, one tangible data-and-evidence chain."""
import csv
import re
from tempfile import TemporaryDirectory
from pathlib import Path
from .io_guard import Blocked,absent,dec,directory,enc,h,need,put,raw
from .providers import PINS

INPUT=("roster.csv","column-map.json","baseline.csv","expected.json","lessons.json")
PROTO="origin.roster-exact.v1"
ID=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")


def id_(s):
    return isinstance(s,str) and bool(ID.fullmatch(s))


def rows(items,role):
    need(isinstance(items,list) and len(items)<=128,"invalid roster/lesson length")
    used=set()
    for row in items:
        need(isinstance(row,dict) and set(row)=={"id",role} and id_(row["id"])
             and row["id"] not in used and isinstance(row[role],str) and len(row[role])<=512
             and "\0" not in row[role],"invalid or duplicate original IDs/labels")
        used.add(row["id"])
    return items


def read_input(folder):
    directory(folder)
    return {name:raw(folder/name) for name in INPUT}


def projected(d,data,baseline=False):
    heads,table=d.csv_values(data)
    need("id" in heads and "name" in heads and (not baseline or heads==["id","name"]),
         "required id/name columns absent or baseline header wrong")
    i,j=heads.index("id"),heads.index("name")
    return rows([{"id":r[i],"name":r[j]} for r in table],"name")


def evaluation(expected,old,candidate):
    oracle={r["id"]:r["name"] for r in expected}
    def scores(items):
        return {"rows":[{"id":r["id"],"protocol":PROTO,
                        "score":int(r["id"] in oracle and r["name"]==oracle[r["id"]])} for r in items]}
    return {"manifest.json":{"expected":[{"id":r["id"],"protocol":PROTO,"weight":1} for r in expected]},
            "baseline.json":scores(old),"candidate.json":scores(candidate)}


def finalize(dest,report):
    b=enc(report)
    put(dest/"origin.json",b)
    digest=h(b)
    put(dest/"ORIGIN.sha256",(digest+"\n").encode())
    return {**report,"receipt_sha256":digest}


def run(data,dest,modules):
    darwin,prom,argus=modules
    expected=dec(data["expected.json"])
    need(isinstance(expected,dict) and set(expected)=={"schema","roster"} and
         expected["schema"]=="origin.roster-expected.v1","invalid locked expected roster schema")
    expected=rows(expected["roster"],"name")
    need(bool(expected),"expected roster must not be empty")
    lessons=rows(dec(data["lessons.json"]),"title")
    old=projected(darwin,data["baseline.csv"],baseline=True)
    dest.mkdir(mode=0o700)
    (dest/"input").mkdir(mode=0o700)
    for name,b in data.items():
        put(dest/"input"/name,b)
    report={"schema":"origin.course-receipt.v1","status":"STOPPED",
            "provider_source_sha256":PINS,"input_sha256":{n:h(b) for n,b in data.items()},
            "scope":"FICTIONAL_LOCAL_ROSTER_CHECK_NOT_EDUCATION_OR_AGENT_EFFECT",
            "stages":{"darwin":{"status":"NOT_RUN"},"prometheus":{"status":"NOT_RUN"},
                      "argus":{"status":"NOT_RUN"}}}
    stages=report["stages"]
    try:
        output,dr=darwin.transform(data["roster.csv"],data["column-map.json"])
        ddir=dest/"darwin"
        darwin.save(ddir,data["roster.csv"],data["column-map.json"],output,dr)
        darwin.checked(ddir)
        normalized=raw(ddir/"output.csv",1024*1024)
        normalized_roster=projected(darwin,normalized)
    except (ValueError,csv.Error):
        stages["darwin"]={"status":"BLOCKED","reason":"UNSUPPORTED_CSV_OR_REQUIRED_ROSTER_FIELDS"}
        return finalize(dest,report)
    stages["darwin"]={"status":"VERIFIED","output_sha256":h(normalized),
                      "receipt_sha256":h(enc(dr)),"records":len(normalized_roster)}
    goal={"schema":"prometheus.course-input.v1","roster":normalized_roster,"lessons":lessons}
    goal_bytes=prom.canonical(goal)
    put(dest/"course-input.json",goal_bytes)
    pdir=dest/"prometheus"
    prom.init(dest/"course-input.json",pdir,4,1)
    for task in ("roster","inventory","report","review"):
        x=prom.operate(pdir,"claim",worker="origin",task=task)
        prom.operate(pdir,"finish",worker="origin",task=task,token=x["token"])
    v=prom.operate(pdir,"verify")
    with prom.connection(pdir) as db:
        native=prom.read_state(db)
        product=native["tasks"]["review"]["value"]
        draft=prom.canonical(product)
        need(native["tasks"]["review"]["status"]=="ACCEPTED"
             and native["tasks"]["review"]["digest"]==h(draft),"native review did not cover draft")
    put(dest/"draft-course.json",draft)
    previous=dec(raw(dest/"draft-course.json",1024*1024))
    stages["prometheus"]={"status":"DRAFT_VERIFIED_NOT_EXPORTED","input_sha256":h(goal_bytes),
                          "draft_sha256":h(draft),"synthetic_claim_units":4,"events":v["events"]}
    eval_dir=dest/"checks"
    eval_dir.mkdir(mode=0o700)
    for name,doc in evaluation(expected,old,previous["roster"]).items():
        put(eval_dir/name,enc(doc))
    ab=dest/"argus"
    a=argus.audit_files(eval_dir/"manifest.json",eval_dir/"baseline.json",eval_dir/"candidate.json",bundle=ab)
    a_sha=h(raw(ab/"report.json"))
    need(argus.verify_bundle(ab,expected_sha256=a_sha)==a,"native Argus receipt could not be replayed")
    equal=previous["roster"]==expected
    accepted=a["verdict"]!="UNKNOWN" and equal
    stages["argus"]={"status":"VERIFIED_GATE_PASS" if accepted else "VERIFIED_GATE_BLOCK",
                     "verdict":a["verdict"],"receipt_sha256":a_sha,"exact":a["exact"],
                     "blocked_reasons":a["blocked_reasons"],"ordered_roster_exact":equal}
    if accepted:
        report["status"]="WAITING_APPROVAL"
    else:
        report["stop_reason"]="ARGUS_COMPARISON_INCOMPLETE" if a["verdict"]=="UNKNOWN" else "ROSTER_DIFFERS_FROM_EXPECTED"
    return finalize(dest,report)


def check(dest,modules):
    darwin,prom,argus=modules
    directory(dest)
    report_file=raw(dest/"origin.json")
    seal=h(report_file)
    need(raw(dest/"ORIGIN.sha256",65)==(seal+"\n").encode(),"origin receipt marker mismatch")
    original=read_input(dest/"input")
    with TemporaryDirectory(prefix="origin-replay-") as scratch:
        rebuilt=Path(scratch)/"run"
        run(original,rebuilt,modules)
        need(raw(rebuilt/"origin.json")==report_file,"origin receipt differs from reconstruction")
        report=dec(report_file)
        for name in ("course-input.json","draft-course.json"):
            counterpart=rebuilt/name
            if counterpart.exists():
                need(raw(dest/name,1024*1024)==raw(counterpart,1024*1024),"actual course bytes do not match the evidence chain")
            else:
                need(absent(dest/name),"unexpected material from an unvisited stage")
        for sub in ("darwin","prometheus","argus","checks"):
            if absent(rebuilt/sub):
                need(absent(dest/sub),"unexpected native material from an unvisited stage")
            else:
                directory(dest/sub)
        if (rebuilt/"darwin").exists():
            darwin.checked(dest/"darwin")
            for p in (rebuilt/"darwin").iterdir():
                need(raw(dest/"darwin"/p.name,1024*1024)==raw(p,1024*1024),"Darwin bytes diverge")
        if (rebuilt/"argus").exists():
            argus.verify_bundle(dest/"argus",expected_sha256=report["stages"]["argus"]["receipt_sha256"])
            for sub in ("argus","checks"):
                for p in (rebuilt/sub).iterdir():
                    need(raw(dest/sub/p.name)==raw(p),"Argus handoff bytes diverge")
    pdir=dest/"prometheus"
    approval=dest/"approval.json"
    valid_approval=not absent(approval)
    effect="NOT_READY" if report["status"]!="WAITING_APPROVAL" else "WAITING_APPROVAL"
    if valid_approval:
        need(report["status"]=="WAITING_APPROVAL","approval cannot exist for failed gate")
        want={"schema":"origin.local-approval.v1","origin_sha256":seal,
              "draft_sha256":report["stages"]["prometheus"]["draft_sha256"]}
        need(raw(approval)==enc(want),"explicit approval evidence mismatch")
    if not absent(pdir):
        verify=prom.operate(pdir,"verify")
        with prom.connection(pdir) as db:
            state=prom.read_state(db)
            digest=h(raw(dest/"draft-course.json",1024*1024))
            need(state["revision"]==1 and state["input_sha256"]==h(raw(dest/"course-input.json",1024*1024))
                 and state["tasks"]["review"]["digest"]==digest and state["budget_remaining"]==0,
                 "native review state disagrees with integrated evidence")
            ex=state["export"]
            if ex["status"]=="WAITING":
                need(verify["events"]==report["stages"]["prometheus"]["events"]
                     and absent(prom.target(pdir,state).parent),"unexpected export or native event")
                if valid_approval:
                    effect="APPROVAL_RECORDED_PENDING"
            else:
                need(valid_approval and ex["digest"]==digest and
                     ex["status"] in ("APPROVED","UNKNOWN","COMPLETED"),"native export lacks valid Origin approval")
                effect={"APPROVED":"APPROVAL_RECORDED_PENDING","UNKNOWN":"EXPORT_UNKNOWN",
                        "COMPLETED":"COMPLETED_LOCAL"}[ex["status"]]
                if ex["status"]=="APPROVED":
                    need(absent(prom.target(pdir,state).parent),"unreviewed local export conflict")
    return report,seal,effect
