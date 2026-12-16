"""Run two fictional Origin cases and create a portable, read-only evidence page."""
from __future__ import annotations

import argparse
import csv
from hashlib import sha256
from pathlib import Path
from fractions import Fraction
import json
import os
import subprocess
import sys

from render_workbench import render


ROOT = Path(__file__).resolve().parents[1]
EXPECTED = [
    ("00123","代号·芦苇"),
    ("A17","代号·江石"),
    ("B07","代号·栎叶"),
    ("C09","代号·鱼灯"),
    ("D11","代号·隧光"),
]
LESSONS = [
    {"id":"time-grid","title":"采样课 01：先标出时间格"},
    {"id":"two-clocks","title":"采样课 02：为什么两只钟还有相同读数"},
]
OUT = Path("prometheus/export-v1/course-package.json")


def enc(obj):
    return (json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n").encode("utf-8")


def put(file,data):
    with file.open("xb") as stream:
        stream.write(data)


def table(file,names,rows):
    with file.open("x",encoding="utf-8",newline="") as stream:
        c=csv.writer(stream,lineterminator="\n")
        c.writerow(names)
        c.writerows(rows)


def fixture(path,broken=False):
    path.mkdir(mode=0o700)
    table(path/"baseline.csv",["id","name"],EXPECTED[:3]+[("C09","旧代号·竹匣"),("D11","旧代号·海尺")])
    raw = EXPECTED if not broken else [("00123","误抄·沙石"),*EXPECTED[1:3]]
    table(path/"roster.csv",["字面日期","学号","代号"],[("03/04" if i==0 else "",key,name) for i,(key,name) in enumerate(raw)])
    put(path/"column-map.json",enc({"schema":"darwin.csv-map.v1","columns":[
        {"from":"学号","to":"id"},{"from":"代号","to":"name"},{"from":"字面日期","to":"date"}
    ]}))
    put(path/"expected.json",enc({"schema":"origin.roster-expected.v1","roster":
        [{"id":key,"name":name} for key,name in EXPECTED]}))
    put(path/"lessons.json",enc(LESSONS))


def expect(condition,message):
    if not condition:
        raise RuntimeError(message)


def run(runtime,providers,*arguments,rc=0,plugin=False):
    env=os.environ.copy()
    env.pop("PYTHONPATH",None)
    args=[sys.executable,"-B","-m", "origin_course.plugin" if plugin else "origin_course",
          "--providers",str(providers),*map(str,arguments)]
    p=subprocess.run(args,cwd=runtime,encoding="utf-8",env=env,capture_output=True,timeout=100)
    if p.returncode != rc:
        raise RuntimeError(f"{arguments[0]}: expected exit {rc}, got {p.returncode}. {p.stderr.strip()}")
    return json.loads(p.stdout) if p.stdout.strip() else None


def report(path):
    r=json.loads((path/"argus/report.json").read_bytes())
    expect(r.get("schema")=="argus.audit.v1","native report schema changed")
    return r


def normalized(path):
    with (path/"darwin/output.csv").open(encoding="utf-8-sig",newline="") as stream:
        table=csv.DictReader(stream)
        expect(table.fieldnames==["id","name","date"],"mapped columns changed")
        rows=list(table)
    expect(rows[0]["id"]=="00123" and rows[0]["date"]=="03/04","literal CSV values changed")
    return rows


def safe_status(d):
    if isinstance(d,dict):
        return {k:v for k,v in d.items() if k in ("status","release","stage","receipt_sha256","export","release_state","verified","effect") and not isinstance(v,dict)}
    return {}


def model_output(runtime,providers,folder):
    okay,missing=folder/"input-complete",folder/"input-missing"
    fixture(okay)
    fixture(missing,True)
    complete,blocked=folder/"complete-run",folder/"blocked-run"
    w=run(runtime,providers,"run",okay,complete)
    s=run(runtime,providers,"run",missing,blocked)
    expect(w["status"]=="WAITING_APPROVAL" and s["status"]=="STOPPED","expected gates changed")
    expect(not (complete/OUT).exists() and not (blocked/OUT).exists(),"release must not be automatic")
    good, bad = report(complete), report(blocked)
    dates,short_dates=normalized(complete),normalized(blocked)
    expect(len(dates)==5 and len(short_dates)==3,"mapped row counts disagree")
    expect(good["verdict"]=="IMPROVED" and good["matched_count"]==5 and good["exact"]["full_delta"]=="2/5","expected 5/5 correct roster")
    expect(bad["verdict"]=="UNKNOWN" and bad["matched_count"]==3 and
           bad["exact"]["naive_delta"]=="1/15" and bad["exact"]["matched_delta"]=="-1/3"
           and bad["exact"]["bounds"]==["-1/5","1/5"],"expected missing-item contradiction changed")
    expected_ids={r["id"] for r in bad["issues"] if r["side"]=="candidate" and r["code"]=="MISSING_ID"}
    expect(expected_ids=={"C09","D11"},"wrong missing row identifiers")
    run(runtime,providers,"verify",complete)
    stopped_check=run(runtime,providers,"verify",blocked)
    run(runtime,providers,"approve",blocked,s["receipt_sha256"],rc=2)
    expect(not (blocked/OUT).exists(),"stopped scope got a release")
    held=run(runtime,providers,"approve",complete,w["receipt_sha256"],"--interrupt","after")
    expect(held.get("effect")=="EXPORT_UNKNOWN","after-write interruption was not reported unknown")
    expect((complete/OUT).is_file(),"after-write scenario did not create expected staged artifact")
    released=(complete/OUT).read_bytes()
    done=run(runtime,providers,"reconcile",complete)
    expect(done.get("effect")=="COMPLETED_LOCAL","reconciliation did not close the actual local artifact")
    final_check=run(runtime,providers,"verify",complete)
    expect(final_check["effect"]=="COMPLETED_LOCAL" and stopped_check["effect"]=="NOT_READY", "incorrect final verification states")
    finished=json.loads(released)
    expect(finished["roster"]==[{"id":i,"name":n} for i,n in EXPECTED] and finished["lessons"]==LESSONS,
           "released packet bytes have unexpected content")
    expect((complete/OUT).read_bytes()==released,"reconcile cannot modify local release bytes")
    replay_dir,plugin_dir=folder/"replayed",folder/"independent-entry"
    replay=run(runtime,providers,"replay",complete,replay_dir)
    plug=run(runtime,providers,okay,plugin_dir,plugin=True)
    for other,o in ((replay_dir,replay),(plugin_dir,plug)):
        expect(o["receipt_sha256"]==w["receipt_sha256"] and o["status"]=="WAITING_APPROVAL","entry digest/parity changed")
        expect(not (other/OUT).exists(),"replay or plugin carried prior approval")
    stage_data=lambda count: {"title":f"{count} 条规范记录","description":"00123 的前导零和文本 03/04 都保真。日期只在规范中间表，不转入学生包。"}
    p= lambda raw: format(float(Fraction(raw))*100,"+.1f")
    evidence={
        "schema":"origin.public-example-summary.v1",
        "data":"FICTIONAL_ONLY",
        "pipeline_receipts":{"ready":w["receipt_sha256"],"blocked":s["receipt_sha256"],"replay":replay["receipt_sha256"],"plugin":plug["receipt_sha256"]},
        "audit":{"ready":good["exact"],"blocked":bad["exact"],"missing_candidate_rows":sorted(expected_ids)},
        "seen":{"unknown_after_write":safe_status(held),"reconcile":safe_status(done),
                "final_verify":safe_status(final_check),"blocked_verify":safe_status(stopped_check)},
        "released_sha256":sha256(released).hexdigest(),
        "no_release_while_waiting_or_blocked":True,
        "plugin_and_replay_do_not_export":True,
    }
    reviews={
        "ready":{
            "summary":"五条名册都匹配预先锁定清单。合成演练在终端明确批准；模拟确认中断后，程序核对同一份已写入的文件，才标记已完成。",
            "data":stage_data(len(dates)),
            "handoff":{"title":"内部复核通过","description":"实际跑完名册、目录、汇总、复核；四次只是本地合成计量，不是模型调用。"},
            "gate":{"title":"5 / 5 项可比","description":f"已完整核对，配对差 {p(good['exact']['full_delta'])} 个百分点。这里只评名册文本，不评教学质量。"}
        },
        "blocked":{
            "summary":f"只看现有记录，表面 {p(bad['exact']['naive_delta'])} 个百分点；比较同三条，实际 {p(bad['exact']['matched_delta'])}。缺两条时，全量结论未知，批准命令也被拒绝。",
            "data":stage_data(len(short_dates)),
            "handoff":{"title":"只生成了私下草稿","description":"三条内部交接通过只表示本地草稿和给定输入一致，不是五条都合格。"},
            "gate":{"title":"3 / 5 项可比 · 停止","description":"C09、D11 缺少候选评分。全量差可在 −20 至 +20 个百分点之间，不能宣称改进。"}
        },
    }
    return reviews,released,enc(evidence)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--providers",required=True,type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--runtime",type=Path,default=ROOT,help=argparse.SUPPRESS)
    a=p.parse_args()
    output=a.output.resolve()
    if ROOT==output or ROOT in output.parents:
        p.error("write demo evidence in a new directory outside the checkout")
    output.mkdir(mode=0o700)
    reviews,released,evidence=model_output(a.runtime.resolve(),a.providers.resolve(),output)
    put(output/"example-summary.json",evidence)
    put(output/"index.html",render(reviews,released,evidence,
         "python -B examples/demo.py --providers ../ORIGIN_PROVIDERS ../OriginDemo").encode("utf-8"))
    print(output/"index.html")


if __name__=="__main__":
    main()
