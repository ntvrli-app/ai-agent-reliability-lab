# Release notes

## v0.1.0

First version of the AI Agent Reliability Lab. The release includes a standalone Markdown checker and a reproducible comparison of ordinary and AET-assisted software handoffs.

### Try it

Run `python3 -I -B verify.py` from a trusted checkout on Linux or macOS with Python 3.11+. Use `python3 -I checker.py examples/site --json` to try the checker alone.

### Included

- Six original submissions for three paired tasks, 72 recorded executions, scoring rules and a [rebuildable report](RESULTS.md).
- Six labelled fault controls, including a consistent receipt for a program that misses both expected errors.
- Offline verification with the original, digest-checked Agent Engineering Toolkit v0.1.0 build.
- Commands to prepare a new task, import a return, collect restricted observations and score an attempt.

### Interpretation and limits

Both groups passed 12 of 12 cases. The assisted group reported 13 shell calls and the ordinary group reported nine. These observations describe this small pilot only. The study used separate agent contexts on a shared host. The receipts are unsigned.

Historical replay does not execute archived submissions. Collecting fresh observations requires a separate restricted Linux setup. See the [method](docs/method.md), [security guidance](SECURITY.md) and [Markdown scope](docs/checker.md).

Distributed under the [MIT licence](LICENSE). The bundled verifier retains its upstream licence.
