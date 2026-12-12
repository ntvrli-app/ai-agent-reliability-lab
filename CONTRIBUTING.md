# Contributing

For a checker bug, share a small Markdown example, its directory layout and the expected and actual diagnostics. Check the [supported syntax](docs/checker.md) first. For a suspected vulnerability, follow the [security policy](SECURITY.md).

## Verify a change offline

Use Python 3.11 or newer on Linux or macOS. From the root of a trusted checkout with no symlinks in its path, run

```sh
python3 -I -B verify.py
```

Expect exit code 0. This checks the evidence inventory, recomputes scores from recorded observations, compares the generated report with [RESULTS.md](RESULTS.md), runs tests and scans the documentation. It needs no network, credentials, package installation or live agent.

## Keep the pilot reproducible

- Add checker regression cases in [test_checker.py](tests/test_checker.py) using temporary files. For replay or scoring changes, exercise failure cases on disposable copies as in [test_lab.py](tests/test_lab.py).
- Preserve the frozen protocol, examples, vendor build and original evidence. If a digest differs, compare the affected file with a trusted revision. Regenerating `evidence.lock.json` can hide unintended changes.
- Keep synthetic controls, the separate product handoff and the six live attempts distinct. Label simulations explicitly and exclude them from live totals. Use a separate working copy for a new study and follow the [collection guide](docs/method.md).

## Submit a pull request

Describe the change, give a minimal way to reproduce it and include the commands you ran with their results. Mention any checks you skipped. Update the relevant guide if behaviour changes. Leave out credentials, private paths and unsanitised logs.
