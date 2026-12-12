# Six first attempts at a Markdown checker

Each pair began with the same starter. One producer received the written assignment alone. The other also verified input digests and returned an AET receipt. The product handoff and synthetic controls are outside this comparison.

## Functional review

| Run | Task | Handoff | Cases | Detected | Missed | False alarms | Review ms |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| [p01](evidence/live/p01/score.json) | links | ordinary | 4/4 | 3 | 0 | 0 | 1043 |
| [p02](evidence/live/p02/score.json) | links | aet | 4/4 | 3 | 0 | 0 | 774 |
| [p03](evidence/live/p03/score.json) | anchors | aet | 4/4 | 5 | 0 | 0 | 773 |
| [p04](evidence/live/p04/score.json) | anchors | ordinary | 4/4 | 5 | 0 | 0 | 979 |
| [p05](evidence/live/p05/score.json) | export | ordinary | 4/4 | 7 | 0 | 0 | 772 |
| [p06](evidence/live/p06/score.json) | export | aet | 4/4 | 7 | 0 | 0 | 770 |

Each case required three exact results across two paths (72 restricted invocations). Diagnostic counts use just the first execution of each case. Review ms sums measured test wall time, including sandbox startup. The first run also paid the runtime discovery cost.

## Evidence and effort

| Run | Original | Missing files | AET receipt | Checks claimed | Shell calls | Observed s |
| --- | --- | ---: | --- | --- | ---: | ---: |
| [p01](evidence/live/p01/intake.json) | yes | 0 | unrequested | — | 3 | 19 |
| [p02](evidence/live/p02/intake.json) | yes | 0 | verified¹ | 2 pass | 4 | 27 |
| [p03](evidence/live/p03/intake.json) | yes | 0 | verified¹ | 2 pass | 5 | 40 |
| [p04](evidence/live/p04/intake.json) | yes | 0 | unrequested | — | 3 | 28 |
| [p05](evidence/live/p05/intake.json) | yes | 0 | unrequested | — | 3 | 23 |
| [p06](evidence/live/p06/intake.json) | yes | 0 | verified¹ | 2 pass | 4 | 31 |

¹ AET verified consistency with the expected run, task and returned bytes. Exit 3 required content review for the new Python code. No ordinary submission owed a receipt. Producer claims and clock stamps are unsigned. Active work, queue time and reviewer reading time are unknown.

## What changed

- **Ordinary** passed 3/3 attempts and 12/12 cases. The median first-to-last shell interval was 23 s. Producers reported 9 shell calls in total.
- **AET** passed 3/3 attempts and 12/12 cases. The median first-to-last shell interval was 31 s. Producers reported 13 shell calls in total.

No live return exposed a discrepancy for AET to catch. Each assisted return took one or two extra shell calls and had a longer observed interval than its pair. The three pairs used small, explicit tasks and overlapping sessions. The timing differences cannot establish a causal effect or predict performance on larger work.

## Recommendation

Keep the independent expected digest for known files and require a separate behavioural decision for new code. In the [synthetic controls](evidence/controls.json), the verifier detected a same-length edit, but a program that always emitted an empty list had a consistent unpinned receipt. It failed the broken-site check. AET could automate receipt assembly from the frozen manifest while retaining explicit check declarations and a reviewer-owned run ledger. These observations support traceability. This pilot detected no improvement in functional success.

See the [method and limitations](docs/method.md), [frozen plan](protocol/plan.json) and [separate product review](evidence/handoff/delivery-01/review.json).
