# How to audit and repeat the pilot

## Two distinct questions

The [product handoff](../evidence/handoff/delivery-01/task.json) tested whether a separate producer could deliver a complete checker. An author wrote the expected broken-site output independently before implementation, pinned that digest, left new code unpinned and kept the [task digest](../evidence/handoff/delivery-01/pin.json) and [expected attempt](../evidence/handoff/delivery-01/expected-run.txt) outside the assigned copy. The producer received the assignment, fixtures, task and toolkit. The coordinator preserved the originals and verified their receipt. An independent reviewer checked the exact submitted tree, inspected it, ran six isolated behavioural groups and recommended engineering acceptance. The verifier established a pin match for the example and receipt consistency for the checker. It did not authenticate the producer or establish behaviour.

The pilot separately compared ordinary and structured returns on three narrow changes. The [starter](../protocol/starter.py) is intentionally incomplete. Each task exercises one function independently. The two other functions need only support that task's cases. The shipped checker comes from the first handoff. Pilot submissions never replace it.

## What was fixed before dispatch

The [session record](../evidence/session.json) identifies the freeze and first-return Git revisions, execution settings and deviations. Read the [plan](../protocol/plan.json), [common assignment](../protocol/common.txt) and [scoring rules](../protocol/scoring.txt). Task directories contain a requirement, four cases, frozen task and author pin. A fresh context and working copy received only its assigned materials. No producer inherited the coordinator conversation. Copies were separated by instructions and directory, on a shared host. The work was concurrent. First condition alternated ordinary, assisted, ordinary.

Return data in each run directory includes the original source, clock stamps, hashes, verifier result, independent source assessment, exact output bytes in base64, timings and a recomputable score. Assisted runs also include the original receipt. The reviewer saw anonymous directories in lexical order, with code, starter and requirement only. The coordinator saw run IDs and performed automatic testing after both source inspections. Scores use the same cases and expected exit, stderr and stdout for each pair. The source review and observed scores are separate judgments. Read [one masked assessment](../evidence/live/p03/review.json) beside its [raw observations](../evidence/live/p03/observations.json).

The six [synthetic controls](../evidence/controls.json) exercise pin agreement, removal, equal-length alteration, wrong run, blocked return and an incorrect program with a consistent receipt. The altered-file control also updates the receipt to isolate the task pin. The deliberately wrong program was run once against a disposable fixture. Replay regenerates the mutations as data, rechecks the verifier and compares the stored observation with the known prediction. It never runs a return. These controls are independent of the six live outcomes.

## Reading the archive

The six producers and the reviewers were AI agents in separate conversation contexts. The source reviewer did not see the condition labels. The contexts shared a host, with directory separation by instruction. Only the separate execution step used an operating system sandbox. The [session record](../evidence/session.json) explains what was measurable.

The downloadable source snapshot has a fresh history. Commit IDs inside historical evidence identify the original study and staging revisions. They are retained as provenance labels and may be unavailable in a public clone. Use the [file inventory](../evidence.lock.json), [handoff review](../evidence/handoff/delivery-01/review.json) and per-run hashes for offline checks. Replaying the data cannot independently establish the original order of commits or prove who ran a test.

## Replay or rebuild

Use a trusted checkout. The SHA-256 inventory covers the protocol, returns, controls, examples and verifier build. It detects changes relative to Git. A person who can replace both the lock and trusted code can forge a new history. Receipts, clocks and shell counts are producer reports. The observations are reviewer records. No signatures or independently metered active times are available.

```sh
python3 -I -B pilot.py replay p02
python3 -I -B pilot.py score p02
python3 -I -B pilot.py report > rebuilt.md
cmp RESULTS.md rebuilt.md
```

Replay validates the entire sealed pilot even when displaying one run. Score reads historical observations only. Report regenerates from those measurements without using the prior report as input. Verification compares the regenerated report to the checked-in one. In a clean copy, removing a live receipt triggers exit 3. Editing a stored observation triggers exit 1. Automated tests make these changes in temporary copies.

## Collect a fourth task

Use a separate working copy of this same repository for a new study. Leave this historical pilot intact. For example, add a task to suppress links inside tilde fences. Create `protocol/tasks/fences/requirement.txt` specifying the change to scan, and `cases.json` using the existing format. Keep the task independent of the starter's other limitations. Here is one possible case.

```json
[{"name":"ignore","files":{"page.md":"~~~\n[x](lost)\n~~~\n[y](gone)"},"expected":[["page.md",4,"gone","missing-file"]]}]
```

Use relative fixture paths. Each expected row has source, line, target and reason. Include `"args":["--json"]` to use the JSON oracle. Append two new objects in plan.json using task `fences`, with run `p07` and arm `aet` first, run `p08` and arm `ordinary` second. Freeze and commit the new inputs, pins and expectations before dispatch. No scoring code changes are needed.

```sh
python3 -I -B pilot.py freeze fences
python3 -I -B pilot.py prepare p07 ../copy-p07
python3 -I -B pilot.py prepare p08 ../copy-p08
```

Send only each new copy and the dispatch template from the session record, substituting its path. After submission record the actual reported shell count in place of 4 below. Supply physical paths for evidence. Import snapshots the first complete return. It refuses duplicate IDs, missing required files, unexpected originals and changed inputs. Preserve incomplete or blocked returns separately, with their reason, and count them as such in any new study. The importer handles complete returns only.

```sh
python3 -I -B pilot.py import p07 ../copy-p07 --calls 4
```

Obtain an independent inspection of that exact source without revealing the condition. Save the decision in `evidence/live/p07/review.json` using the existing review schema. Review the source, record its digest and approve testing only if safe. Never run submissions directly. Use the inspected SHA-256 in the following command. Collection needs a Debian Linux host with system Python 3.11+, bubblewrap, user namespaces, libseccomp, prlimit and ldd. It uses read-only disposable fixtures, a cleared environment, process isolation, a syscall allowlist that denies networking and process creation, and time, memory and output limits. It has no host fallback. Test the restrictions before new collection.

```sh
LAB_TEST_RESTRICT=1 python3 -B -m unittest discover -s tests -p test_restrict.py
python3 -I -B pilot.py observe p07 --inspected-sha256 "$INSPECTED_SHA256"
python3 -I -B pilot.py score p07
```

Repeat import, review and observation for p08. Run `python3 -I -B pilot.py report --study p07 p08` to rescore and render the new records. Archive this new study separately. The original lock, six-run roster and one-command verification are deliberately specific to this historical delivery.

## Toolkit provenance

The [upstream v0.1.0](https://github.com/ntvrli-app/agent-engineering-toolkit/tree/510e8985bf6c9151a73270dc442975f47cfe7fdc) tag resolved to commit `510e8985bf6c9151a73270dc442975f47cfe7fdc`. A separate clean checkout passed 35 upstream tests. Its unchanged build script produced [aet.pyz](../vendor/aet.pyz), SHA-256 `42aaddce79ca583b25add16f51cedba446399aa731c058bc6aa5306c2d5004b8`, including the upstream notice. Reproduce from that exact upstream checkout with `python3 -I tools/build_zipapp.py /physical/new/aet.pyz` using an unused output path. The pilot pins the build before invocation with isolated Python. The lab uses the [MIT licence](../LICENSE). The bundled toolkit retains its upstream MIT notice.
