"""A read-only local report for the fictional Origin command results."""
from base64 import b64encode
from hashlib import sha256
from html import escape
from pathlib import Path

BASE = Path(__file__).resolve().parent


def b64_file(binary):
    return "data:application/json;base64," + b64encode(binary).decode("ascii")


def show_stage(number, name, outcome, line):
    return (
        '<li><span class="stepnum">' + number + ' / ' + escape(name) + '</span><h3>'
        + escape(outcome) + '</h3><p>' + escape(line) + '</p></li>'
    )


def render(facts, released, evidence, command):
    """Input facts must describe actual validated runner responses, never optimistic states."""
    css = (BASE / "workbench.css").read_text(encoding="utf-8")
    script = (BASE / "workbench.js").read_text(encoding="utf-8")
    script_sha = b64encode(sha256(script.encode()).digest()).decode("ascii")
    yes, no = facts["ready"], facts["blocked"]

    def steps(receipt):
        return "".join(
            show_stage(n, name, receipt[k]["title"], receipt[k]["description"])
            for n,name,k in (("01","Darwin · 统一格式","data"),("02","Prometheus · 课程交接","handoff"),("03","Argus · 对齐评测","gate"))
        )

    done = f"""<article id="run-ready" class="card scenario" aria-labelledby="title-ready">
    <header class="hero-state">
        <p class="tag">本地完成 · 合成回执</p>
        <h2 id="title-ready">已复核，已另存课程包</h2>
        <p>{escape(yes["summary"])}</p>
        <p class="next">下一步：<span>检查下载的学生课程包。没有替你发送、上传或公开。</span></p>
        <div class="actions"><a class="cta" download="fictional-course-package.json" href="{b64_file(released)}">下载合成课程包</a>
        <a class="receipt" download="origin-example-summary.json" href="{b64_file(evidence)}">下载合成验算凭据</a></div>
    </header>
    <ol class="timeline" aria-label="这次运行的三步">{steps(yes)}</ol>
    </article>"""
    stopped = f"""<article id="run-blocked" class="card scenario" aria-labelledby="title-blocked">
    <header class="hero-state failed">
        <p class="tag">暂停导出 · 无学生包</p>
        <h2 id="title-blocked">少了两条，分数涨了也不能出包</h2>
        <p>{escape(no["summary"])}</p>
        <p class="next">需要评测复核人：<span>找回漏项或按原协议补评，再锁定这次证据。这份旧回执不会因点按钮而放行。</span></p>
        <div class="actions"><a class="receipt" download="origin-example-summary.json" href="{b64_file(evidence)}">下载两条运行的合成验算凭据</a></div>
    </header>
    <ol class="timeline" aria-label="这次运行的三步">{steps(no)}</ol>
    </article>"""
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'sha256-{script_sha}'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>课程交付工作台｜Offline Course Evidence Workbench</title><style>{css}</style></head><body>
<header><div class="wrap"><span class="name">课程交付工作台</span><span class="kind">ORIGIN　/　离线回放</span></div></header>
<main>
<section class="hero" aria-labelledby="workbench-title">
 <p class="eyebrow">虚构信号课 · 引导案例</p>
 <h1 id="workbench-title">一节课，可以交了吗？</h1>
 <p>在同一个工作台看清：数据有没有变、课程复核走完没有、评测证据够不够。先看一条走到本地交付的记录，再看哪里必须停。</p>
</section>
<fieldset class="scenarios">
 <legend>查看实际运行记录，不会修改或批准任务。</legend>
 <div class="scen-grid">
  <label><input type="radio" name="scenario" id="select-ready" disabled checked><span>已另存的案例</span></label>
  <label><input type="radio" name="scenario" id="select-blocked" disabled><span>为何停住</span></label>
 </div>
</fieldset>
<p id="branch-readout" class="workline" role="status">当前列出两条真实合成运行记录。</p>
<noscript><p class="noscript">脚本未运行，以下同时列出两条记录；课程包仍可下载。只有终端能启动或明确确认工作。</p></noscript>
{done}
{stopped}
<p class="note">这些是程序处理原创合成输入得到的回执，不是教师审阅证明、不是真人课程测试，也不意味着有代理正在运行。</p>
<details><summary>用这个项目的源文件复跑</summary>
  <div>在解包根目录用 Python 3.12 或 3.13，把运行目录放在项目之外。两个示例都会走完整的本地检查；这条命令只使用随包虚构数据。</div>
  <pre><code>{escape(command)}</code></pre>
  <p>真正开始新任务、校验旧回执、迁移或明确同意本地另存，按包内中文快启操作。页面的切换不改变工作台、不启动网络、没有外部发布动作。</p>
</details>
<details><summary>真实接入的有哪三个？</summary>
 <dl class="integration">
   <div><dt>已调用：Darwin</dt><dd>固定 CSV 文本字段映射；不是完整能力优化模块。</dd></div>
   <div><dt>已调用：Prometheus</dt><dd>固定课程交接、记录复核；不是通用的多代理调度。</dd></div>
   <div><dt>已调用：Argus</dt><dd>检查评分范围和缺项；未接真实模型或评测平台。</dd></div>
   <div><dt>其余九个子项目独立</dt><dd>本流程未运行、未调用它们的接口，也不将前次交付当作本次证据。Origin 是调用上述三个的统一入口，不是第四个专业步骤。</dd></div>
 </dl>
</details>
</main><footer class="foot">Offline Course Evidence Workbench · 0.1.0rc1 · 本地可信目录 · 非对外发布</footer>
<script>{script}</script></body></html>
"""
