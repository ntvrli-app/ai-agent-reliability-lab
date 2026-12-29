# AI Agent Reliability Lab

**Author and maintainer** · [Taahir Bhamjee](https://taahirbhamjee.space/) · [Project evidence](https://taahirbhamjee.space/evidence/)

**Can a verified handoff still contain a broken program?** Yes. In one deliberately faulty example, a checker returned an empty list for every site. Its receipt agreed with the submitted code. A test against a page with two broken links exposed the error.

This repository contains a runnable experiment, six first submissions and a standalone Markdown checker. You can audit the results offline or use the checker on your own documentation.

[Results](RESULTS.md) · [Method](docs/method.md) · [Architecture](docs/architecture.md) · [Release notes](CHANGELOG.md) · [Free skill on Agensi](https://www.agensi.io/skills/ai-agent-reliability-lab)

## Start with the failure

[Can a verified AI agent still deliver broken code?](https://taahirbhamjee.space/writing/verified-handoff/) walks through the experiment. The faulty program is a separate synthetic control. All six agent submissions passed their assigned cases.

To inspect the difference, compare the [broken input](examples/broken/index.md), the [expected findings](evidence/handoff/delivery-01/originals/example.json) and the last entry in [the control records](evidence/controls.json). The verifier requested content review with exit code 3. The deliberately faulty checker itself returned 0 and printed an empty list.

## Verify the study

From a trusted, unpacked checkout on Linux or macOS with Python 3.11 or newer, run one command.

```sh
python3 -I -B verify.py
```

No package installation, account or network access is required. The command tests the integrated checker, verifies the stored evidence, rescores 72 recorded executions, reproduces six synthetic controls and compares the rebuilt report byte for byte. Archived submissions stay inert. Exit 0 means success. Exit 3 identifies missing live evidence. Other failures return a nonzero status.

## What happened in the pilot

Three pairs of fresh agents tackled nested paths, heading fragments and stable JSON. Each pair got the same code and written requirement. One agent also received an [Agent Engineering Toolkit](https://github.com/ntvrli-app/agent-engineering-toolkit) task and returned a receipt.

| First submissions | Passed | Cases passed | Reported shell calls | Median observed interval |
| --- | ---: | ---: | ---: | ---: |
| Ordinary | 3/3 | 12/12 | 9 | 23 s |
| AET-assisted | 3/3 | 12/12 | 13 | 31 s |

Both groups found all 15 expected diagnostics with zero false alarms. AET added a checkable record of what came back. It found no discrepancy in the live submissions. The deliberately wrong program belongs to the [synthetic controls](evidence/controls.json).

Three pairs are too few to establish an effect on correctness or speed. The intervals span the first and last shell calls. Sessions overlapped, and active work time is unknown.

![One archived submission follows two paths. AET checks its task, run and file hashes. An independent reviewer inspects its code and tests its behaviour. Both records feed offline replay.](docs/workflow.svg)

## Try the checker

Copy [checker.py](checker.py) on its own or run it here. It checks local file links and heading fragments without fetching URLs. Use a static folder with no symlinks in the root path.

```sh
python3 -I checker.py examples/site --json
python3 -I checker.py . --exclude examples/broken
```

The first command prints `[]`. The second is silent on success. Try `python3 -I checker.py examples/broken` for two intentional errors and exit 1.

```text
index.md:3: missing.md: missing-file
index.md:4: #welcom: missing-anchor
```

The checker returns 0 for clean scans, 1 for findings and 2 for usage or read errors. [JSON output](evidence/handoff/delivery-01/originals/example.json) is ordered by root-relative source, one-based line number and link position. See the [supported Markdown subset](docs/checker.md).

## Follow one submission

Run `python3 -I -B pilot.py replay p03` to check the full archive and display one assisted attempt. Compare its [assignment](protocol/tasks/anchors/requirement.txt), [original code](evidence/live/p03/originals/checker.py), [receipt](evidence/live/p03/receipt.json) and [score](evidence/live/p03/score.json).

```sh
python3 -I -B pilot.py score p03
python3 -I -B pilot.py report
```

Use the [fourth-task walkthrough](docs/method.md#collect-a-fourth-task) to run a new study. Live collection needs a restricted Linux environment. The [security guidance](SECURITY.md) explains the trust assumptions.

## Project information

[Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [MIT licence](LICENSE)

The bundled AET v0.1.0 verifier retains its original MIT notice. [Build provenance](docs/method.md#toolkit-provenance) includes the upstream commit and expected SHA-256.
