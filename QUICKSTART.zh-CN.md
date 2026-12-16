# 上手：把一节虚构采样课交付出去

## 不安装，先看实际跑出来的两条记录

解压后双击 `lab/index.html`：

- **已另存的案例**：五条名册字面匹配，内部复核和对照检查通过。终端显式确认后，模拟中断造成“尚未知”，随后检查找到同一份本地文件、才确认完成。下载按钮给的是这次真正导出的虚构课程包。
- **为何停住**：规范与内部交接实际完成，但候选只覆盖五条中的三条。可见成绩看似上涨，同条对比反而下降；缺项导致全量未知，批准命令拒绝，不会写出课程包。

切换的是两份静态回执，不是运行中的进度。页面不会启动程序、批准或发布。可见示例不需要 Python。使用终端复算前，先取得单独授权、按版本核验过的三组件目录。为了不擅自分发他人组件，公开候选不含它们，单有源码和浏览器页不能执行完整流程。不要从网上随意找一份同名模块或更换固定摘要。如果已有三个授权候选 ZIP，可用以下固定抽取工具验证原件并创建组件目录：

```text
python -B tools/prepare_providers.py ARGUS_VERIFIED_ZIP DARWIN_VERIFIED_ZIP PROMETHEUS_VERIFIED_ZIP ../ORIGIN_PROVIDERS
```

## 真正复算与批准

在可信的解压目录，用 Python 3.12 或 3.13。下列输出路径都是源码外的新目录，便于和拟公开材料隔离。

```text
python -B examples/demo.py --providers ../ORIGIN_PROVIDERS ../OriginDemo
python -B -m origin_course --providers ../ORIGIN_PROVIDERS verify ../OriginDemo/complete-run
python -B -m origin_course --providers ../ORIGIN_PROVIDERS verify ../OriginDemo/blocked-run
```

示例脚本会在两份合成数据上实跑，并仅为合成演练在可通过的分支做本地批准。如果希望自己批准：以 demo 生成的 `input-complete` 作为输入运行下方第一条，先看明细/完整性、核对目标和允许另存的内容，再把 stdout 中的 `receipt_sha256` 填到第二条。实际项目请勿导入真实学生资料，此版本仅授权低风险合成教学场景。

```text
python -B -m origin_course --providers ../ORIGIN_PROVIDERS run ../OriginDemo/input-complete ../OriginFresh
python -B -m origin_course --providers ../ORIGIN_PROVIDERS approve ../OriginFresh <已核对 receipt_sha256>
```

批准仅在该运行内生成新的 `prometheus/export-v1/course-package.json`，不上传、不报名、不发消息。若状态为 `UNKNOWN`，先用 `reconcile ../OriginFresh`（同前缀和组件参数）核对原位置，别盲目重试。`replay ../OriginFresh ../OriginReplay` 在新目录复算，但**不会**带上批准或重复导出。备用入口 `python -B -m origin_course.plugin --providers ../ORIGIN_PROVIDERS INPUT NEW` 使用同核心，只准备和出判断，不能批准。

## 本地独立安装（可选）

```text
python -B tools/portable.py build . ../Origin.pyz
python -B tools/portable.py install ../Origin.pyz <已核对 SHA-256> ../OriginInstalled
python -B ../OriginInstalled/Origin.pyz --providers ../ORIGIN_PROVIDERS verify ../OriginDemo/complete-run
```

便携应用和单独的固定组件一起使用；安装不改路径、不装组件。更新用新安装目录并存；卸载专用目录使用 `python -B tools/portable.py uninstall ../OriginInstalled <SHA-256>`，不操作独立的保留数据。输出与收据不进源码树，不发原件、草稿和本地账本。核对摘要只能证明当前字节与记录一致，不代替实际审批或真实教学成效。
