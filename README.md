# Offline Course Evidence Workbench

A fixed, local pilot that makes three independently developed tools usable as one fictional course handoff. It is not a general agent host or a learning-management system.

**Start here:** extract the archive and open [lab/index.html](lab/index.html). No account, installation, network, or providers are needed to review these two already computed examples. One is a completed, locally exported synthetic course package; the other stopped when two rows were absent and the full improvement was unknown. The browser only displays these receipts. Use the terminal to run, verify, approve or reconcile a local handoff.

[中文快速开始](QUICKSTART.zh-CN.md) · [Release notes](RELEASE_NOTES.md) · [Integration matrix](INTEGRATION-MATRIX.md) · [Commands](COMMANDS.md) · [MIT License](LICENSE)

## What is actually connected

- **Darwin:** the pinned CSV component preserves textual identifiers and dates through field mapping. Additional fields do not leave the intermediate stage. This does not execute the wider optimizer.
- **Prometheus:** native course preparation runs the four fixed tasks. A human action remains necessary for a normal local export. Its units describe synthetic work, not elapsed time or model activity.
- **Argus:** evaluates paired evidence on a frozen list and refuses incomplete results; good roster consistency is not teaching quality. No assumed values fill missing scores.

The other nine projects remain independent and are not wired in this release candidate. Origin's application and its standalone preparation adapter call the same core. The adapter emits preparation and does not approve or export.

## Reproduce the actual local example

The upload-prep source intentionally does **not** include the three providers' source, local workspaces, or private QA. Replaying requires a separately authorized, sealed directory of the exact pinned source files. The terminal refuses edited, unpinned or incomplete providers (no network fetching). Use Python 3.12 or 3.13. With the trusted provider directory and a new destination outside the source tree:

```text
python -B examples/demo.py --providers ../ORIGIN_PROVIDERS ../OriginDemo
python -B -m origin_course --providers ../ORIGIN_PROVIDERS verify ../OriginDemo/complete-run
```

Open `../OriginDemo/index.html`. These instructions only exercise the shipped fictional fixtures. A run can finish with exit 0 and still be stopped or have unconfirmed output; read its state rather than the exit code alone. Never copy an entire local workspace or assessment receipt into a publishable package. Installation and recovery commands are in the [quick start](QUICKSTART.zh-CN.md).

This is a private release candidate, not a deployed service. It does not establish higher first-success rates, human time savings, new-model compatibility or agent-host interoperability. Shared calculations and local explicit confirmation are tested narrowly; do not infer external publication or authorization from a checksum.
