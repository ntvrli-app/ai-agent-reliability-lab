# From a task to a score

The lab separates the integrity of a return from its behaviour. You can inspect both kinds of evidence in the archive. Default replay uses only stored observations to score the original submissions.

## Collection

```mermaid
flowchart TD
    A["Freeze starter, rules and cases"] --> B["Prepare two copies"]
    B --> C["Ordinary assignment"]
    B --> D["Same assignment plus AET task"]
    C --> E["Preserve first returns"]
    D --> E
    E --> F["Inspect masked source by digest"]
    E --> G["Verify assisted receipts"]
    F --> H{"Safe to test?"}
    H -->|Yes| I["Collect restricted observations"]
    H -->|No| J["Stop execution and record the reason"]
    G --> K["Evidence assessment"]
    I --> L["Functional score"]
    K --> M["Comparison report"]
    L --> M
```

Each pair shares a [starter](../protocol/starter.py) and a set of hidden cases. A producer sees only the materials in its working copy. The importer preserves the first complete return and refuses a duplicate run ID. Incomplete returns need a separate record, as described in the [method](method.md).

The [restricted runner](../lab/restrict.py) runs only during explicit live collection. It checks one inspected submission in a disposable environment. Each case runs twice under the same directory name and once under a different name. The runner captures stdout, stderr, exit status and elapsed milliseconds.

## Offline replay

| Question | Code | Check |
| --- | --- | --- |
| Did an archived file change? | [replay.py](../lab/replay.py) | Compare paths and SHA-256 digests to the [inventory](../evidence.lock.json). |
| Does an assisted receipt agree? | [intake.py](../lab/intake.py) | Recheck the original bytes against the task, expected run and receipt using the pinned AET build. |
| Did the submission behave correctly? | [scoring.py](../lab/scoring.py) | Compare all three recorded outputs and exit codes for each case with the frozen expectations. |
| Do deliberate faults still surface? | [controls.py](../lab/controls.py) | Rebuild the six mutations as data and verify the archived wrong-program result. |
| Can a reader reproduce the report? | [report.py](../lab/report.py) | Render scores and compare the result with [RESULTS.md](../RESULTS.md). |

## What a receipt can establish

In the [product handoff](../evidence/handoff/delivery-01/verifier.json), AET matched the expected digest of the JSON example. The new checker had no predetermined digest. Its bytes matched the producer's declaration and AET returned exit 3 for content review. An [independent reviewer](../evidence/handoff/delivery-01/review.json) examined those bytes and tested the code.

Exit codes are specific to a command. The low-level AET verifier uses 3 for content review. The top-level lab command uses 3 for missing live evidence. The standalone checker uses 1 for findings and 2 for errors.
