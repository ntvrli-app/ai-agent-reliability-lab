# Security

## Report a vulnerability privately

If GitHub offers **Report a vulnerability** under this repository’s **Security** tab, use it. Otherwise, ask a maintainer for a private reporting channel without disclosing the issue. Keep sensitive details out of public issues, pull requests and discussions.

Include the affected version or commit, platform, Python version, likely impact and a minimal reproduction using synthetic data. Remove credentials, private paths and identifying information.

## What verification establishes

Run `verify.py` only from a trusted revision. It executes project code, tests, the top-level checker and the bundled verifier. Replay reads archived submissions as data and recomputes scores from recorded observations. Python’s `-I` flag alone provides no security boundary for untrusted code.

The evidence lock detects changes relative to the trusted revision. Anyone able to replace both the lock and the code can change what passes. A matching receipt establishes consistency with the recorded bytes and expected task and run. Producer identity, reported checks and program behaviour require separate evidence.

## Handle untrusted inputs

For **Markdown scans**, use a stable physical directory. The checker assumes files stay in place and can read through mount points. Directory exclusions only skip source discovery. Use `--json` to escape control characters in findings. See the [checker limits](docs/checker.md).

For **new submissions**, never run returned programs directly. Have an independent reviewer inspect the exact source and record its SHA-256. Follow the [isolated collection procedure](docs/method.md) on a disposable Debian Linux host without secrets. If the isolation tests or setup fail, stop collection. Never retry outside the restricted runner.
