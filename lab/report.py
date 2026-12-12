"""Render observed values from the scored rows, never remeasure during replay."""
from statistics import median


def render(rows):
    historical = [r["run"] for r in rows] == ["p01", "p02", "p03", "p04", "p05", "p06"]
    lines = [
        "# Six first attempts at a Markdown checker" if historical else
        f"# Markdown checker study ({len(rows)} runs)",
        "",
        "Each pair began with the same starter. One producer received the written assignment alone. "
        "The other also verified input digests and returned an AET receipt. "
        "The product handoff and synthetic controls are outside this comparison." if historical else
        "This report includes only the explicitly selected run IDs. Each row represents one submission.",
        "",
        "## Functional review",
        "",
        "| Run | Task | Handoff | Cases | Detected | Missed | False alarms | Review ms |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for r in rows:
        run = r["run"]
        lines.append(
            f"| [{run}](evidence/live/{run}/score.json) | {r['task']} | {r['arm']} "
            f"| {r['passed']}/{len(r['cases'])} | {r['detected']} | {r['missed']} "
            f"| {r['false_alarms']} | {r['review_ms']} |")
    n = sum(r["invocations"] for r in rows)
    lines.extend([
        "",
        f"Each case required three exact results across two paths ({n} restricted invocations). "
        "Diagnostic counts use just the first execution of each case. Review ms sums measured "
        "test wall time, including sandbox startup. The first run also paid the runtime discovery cost."
        if historical else
        f"Review time covers {n} restricted invocations. Diagnostic counts use the first execution of each case.",
        "",
        "## Evidence and effort",
        "",
        "| Run | Original | Missing files | AET receipt | Checks claimed | Shell calls | Observed s |",
        "| --- | --- | ---: | --- | --- | ---: | ---: |",
    ])
    for r in rows:
        e = r["evidence"]
        status = {True: "verified¹", False: "invalid", None: "unrequested"}[e["receipt_verified"]]
        claims = e["reported_checks"]
        checks = "—" if claims is None else str(sum(x == "pass" for x in claims.values())) + " pass"
        lines.append(
            f"| [{r['run']}](evidence/live/{r['run']}/intake.json) "
            f"| {'yes' if e['original_received'] else 'no'} | {len(e['missing_files'])} | {status} "
            f"| {checks} | {r['shell_calls']} | {r['observed_seconds']} |")
    lines.extend([
        "",
        "¹ AET verified consistency with the expected run, task and returned bytes. "
        "Exit 3 required content review for the new Python code. "
        "No ordinary submission owed a receipt. Producer claims and clock stamps are unsigned. "
        "Active work, queue time and reviewer reading time are unknown." if historical else
        "¹ Verified means the receipt agreed with the expected run, task and original bytes. "
        "A dash means no checks were requested. Times and check declarations are producer reports.",
        "",
        "## What changed",
        "",
    ])
    for arm in ("ordinary", "aet"):
        group = [r for r in rows if r["arm"] == arm]
        if not group:
            continue
        label = "AET" if arm == "aet" else "Ordinary"
        calls = sum(r["shell_calls"] for r in group)
        unit = "call" if calls == 1 else "calls"
        lines.append(
            f"- **{label}** passed {sum(r['functional_pass'] for r in group)}/{len(group)} attempts "
            f"and {sum(r['passed'] for r in group)}/{sum(len(r['cases']) for r in group)} cases. "
            f"The median first-to-last shell interval was "
            f"{median(r['observed_seconds'] for r in group):g} s. "
            f"Producers reported {calls} shell {unit} in total.")
    if historical:
        lines.extend([
            "",
            "No live return exposed a discrepancy for AET to catch. Each assisted return took "
            "one or two extra shell calls and had a longer observed interval than its pair. "
            "The three pairs used small, explicit tasks and overlapping sessions. "
            "The timing differences cannot establish a causal effect or predict performance on larger work.",
            "",
            "## Recommendation",
            "",
            "Keep the independent expected digest for known files and require a separate behavioural "
            "decision for new code. In the [synthetic controls](evidence/controls.json), the verifier "
            "detected a same-length edit, but a program that always emitted an empty list had a "
            "consistent unpinned receipt. It failed the broken-site check. AET could automate receipt "
            "assembly from the frozen manifest while retaining explicit check declarations and a "
            "reviewer-owned run ledger. These observations support traceability. This pilot detected "
            "no improvement in functional success.",
            "",
            "See the [method and limitations](docs/method.md), [frozen plan](protocol/plan.json) "
            "and [separate product review](evidence/handoff/delivery-01/review.json).",
        ])
    return "\n".join(lines) + "\n"
