# Secure Autonomous Code Review Platform

A local Python CLI reviews two explicit Git commits and produces advisory findings for a human reviewer. Each finding includes a full head commit ID, Git path, head line, evidence span, rule, rationale and proposed remediation. It requires Git and Python 3.13. No pip install, API key, PyYAML installation or model service is needed.

## Run it

Clone the public repository with Git:

```sh
git clone https://github.com/RyanJBush/Secure-Autonomous-Code-Review-Platform.git secure-review
cd secure-review
```

From the trusted project directory, run these commands in PowerShell or a terminal. Each output argument names a **new directory** under an existing parent. Use a different name for a second run.

```sh
python -B demo.py --out ../p21-demo
python -B -m unittest discover -v
python -B evaluate.py --verify evidence
python -B evaluate.py --out ../p21-evaluation
```

The demo builds a temporary repository from inert strings, invokes the public CLI, and verifies that it returned the expected partial-coverage exit code. Open `../p21-demo/review.md` to read the review and `review.json` to consume the records. The saved equivalent is [the development report](evidence/dev/changed/review.md). The evaluation command runs both modes on both splits and writes fresh raw reports and metrics.

To keep a fixture on disk and run the CLI yourself:

```sh
python -B -c "from pathlib import Path; from benchmark.fixtures import build; print(build(Path('../p21-fixture'), 'dev'))"
python -I -B review.py --repo ../p21-fixture --base HEAD~1 --head HEAD --out ../p21-review
```

For another repository, pass its root and the exact base and head you choose. The working directory can stay in this trusted reviewer checkout. Use `-I -B` for isolated Python startup and to suppress bytecode files. Both references are required, even if the working tree is clean.

| CLI exit | Meaning |
|---|---|
| 0 | Complete scan, including a complete scan with advisory findings |
| 3 | Reports written with partial coverage. Inspect per-path reasons and scan errors |
| 2 | Invalid reference, unsupported repository, unusable output or invocation failure |

On a managed Windows machine where the system temp directory denies child-file access, point the fixture/test harness at a writable directory first. This was needed in the build environment. The public review command creates ephemeral metadata next to the selected output directory.

```powershell
$reviewScratch = New-Item -ItemType Directory -Force ../p21-temp
$env:TMPDIR = $reviewScratch.FullName
$env:TEMP = $reviewScratch.FullName
$env:TMP = $reviewScratch.FullName
```

## Read one finding

The demo compares base `9766185ce243edae97e125d7722de75b1ecb234b` with head `89328d6a620ef31f71ccfd15f7a29551c1b5ce26`. In `demo file.py`, the changed keyword on **line 6** produces `PY-SHELL-001`. The earlier call on **line 2** was already present. The [full-file baseline](evidence/dev/full/review.md) shows it, and the changed-line review filters it out. The other changed finding is `PY-YAML-001` in `loader.py` on line 2.

Coverage is **partial**. Four files were analyzed. `notes.txt` has an unsupported extension and `invalid.py` failed to parse. A zero-finding report can also have partial coverage. Read coverage before treating silence as evidence.

## Rules and evidence

| ID | Observed pattern | Human review |
|---|---|---|
| PY-SHELL-001 | An explicit literal `shell=True` on `subprocess.run`, `Popen`, `call`, `check_call` or `check_output` | Check whether shell interpretation is necessary and whether an argument list with `shell=False` works |
| PY-YAML-001 | An explicit call to `yaml.unsafe_load` | Consider `yaml.safe_load` and validate the data shape required by the application |

Unconditional top-level `import subprocess as sp`, `import yaml as y` and absolute `from … import … as …` forms are recognized, including imports without an alias. A module attribute or directly imported function must have a uniquely recognized binding preceding the call. Assignments, parameters, imports and pattern bindings suppress matches inside the lexical scope that binds the name and inside its closures. Module-level ambiguity and explicit global declarations remain conservative. A wildcard import suppresses all matches. Direct writes to recognized module attributes suppress the affected callable. This trades recall for simpler, auditable decisions.

The YAML anchor is the callable selector. The subprocess rule examines the explicit keyword first, then the callable selector. A match requires an added or replaced head line within an anchor. An edit confined to a separate argument on another line does not qualify. The line is the first changed line in the selected anchor. Two changed anchors on one call yield one finding. Distinct calls sharing a line retain separate starting columns. Lines are 1-based. The anchor column is a 1-based UTF-8 byte column on the *first* anchor line.

Reports contain paths, object IDs, coordinates, fixed explanatory text and coverage. They omit source excerpts, argument values and raw exception messages. JSON-escaped path strings in Markdown code blocks keep unusual names readable. Changes are sorted by path, findings by location. The schema version is 1. The baseline mode is internal to the evaluation.

## Git and read-only boundary

1. Accept a normal local SHA-1 checkout with a physical `.git` directory, local objects and files-format refs. A controlled reader resolves full lowercase commit IDs, `HEAD`, simple branch/tag names, qualified refs and bounded ancestry suffixes such as `HEAD~1` or `v1^2`. Ambiguous branch/tag names fail. Loose and packed refs and annotated tags are covered.
2. Create a temporary bare Git directory with empty templates. Point it at the existing object database for reads. Git runs there with explicit argument arrays, a cleaned environment, disabled global/system configuration, protocols, textconv, external diff and replacement objects. No command runs in the reviewed working directory. The reader reads ref files as data and does not copy project configuration, hooks, or attributes into its private Git directory.
3. Enumerate paths with NUL-delimited raw tree changes. Limit the scan to added or modified regular, lowercase `.py` entries. Compute zero-context Myers hunks between exact blob IDs. Deletion-only hunks have no added head lines. Parse only the head blob in a separate isolated Python process. No reviewed imports, tests, source statements or instructions in comments run.
4. Record an error or skip reason for each observed gap. Exact-content renames get one skipped entry with both paths. Deletions have no head blob. A move with edited content can appear as a deletion plus an addition, so old lines in the added file can qualify. Type changes, symlinks, submodules and other extensions are skipped. Inventory truncation produces a top-level error because the remaining paths cannot be enumerated within budget.
5. Persist the two reports in a newly created external output directory. Existing directories and output inside the reviewed repository are rejected. A fatal reference-resolution failure produces no report. Scratch metadata is removed on normal completion.

The limits are 128 inventoried entries for analysis, a 256 KiB raw inventory, 96 KiB per source blob, 4,096 head source lines, 512 KiB per patch and 1 MiB of packed refs. Git has an eight-second cap per command, the parser has four seconds per file, and the scan uses a shared 90-second processing deadline. Scheduling and cleanup can add wall time. Source support covers UTF-8, UTF-8 BOM, LF and CRLF.

Use a trusted Python/Git installation, a stable local filesystem and an output parent under your control. This reader assumes ordinary Git metadata and object files. It is not an OS sandbox for hostile filesystems or damaged Git binaries. Linked worktrees, shared object alternates, bare repositories, remote URLs, reftable, SHA-256 object repositories and non-UTF-8 source are outside this release's support. A hard interruption during report writes can leave an incomplete output directory; rerun into a new one.

## Scope-aware comparison

The revised rules recovered the changed finding in `scope.py`. On the same five labeled held-out findings, changed-line recall rose from 4/5 to 5/5, with zero other findings. Full-file mode recovered the same finding and still reported three labeled unchanged findings. Coverage and the fixture inputs were identical in both runs.

**This 5/5 is a post-hoc regression check on the known miss, not an unbiased held-out estimate.** The rule change was designed after the original held-out run exposed the `scope.py` miss, and it is rescored on the same held-out fixtures. No fresh held-out split was added. The saved metrics carry the same label in their `notes.heldout` field. The original 4/5 below remains the only held-out figure produced under the protocol.

Run `python -B evaluate.py --out fresh-scope-results` to replay or `python -B evaluate.py --verify results/scope-v2` to rescore the [saved comparison](results/scope-v2/metrics.json). The [v2 manifest](benchmark/freeze-scope-v2.json) pins the revised worker and evaluator together with the original fixture and labels.

`--verify` selects the manifest recorded for each results directory: `evidence/` is rescored against [freeze.json](benchmark/freeze.json) and `results/scope-v2/` against the v2 manifest. Rescoring enforces the fixtures, labels, protocol and scorer digests. It lists, without enforcing, the producer files (`evaluate.py`, `review.py`, `reviewer/`) that have changed since that freeze, because rescoring does not run them. `--out` runs the current code, so it checks every entry of [freeze-scope-v2.1.json](benchmark/freeze-scope-v2.1.json). That manifest equals the v2 one except for the digest of `evaluate.py`, whose verification code changed. Scanning and scoring code did not change, and a fresh `--out` run still matches `results/scope-v2/` byte for byte.

## Original frozen evaluation

The [protocol](benchmark/protocol.md) defines matching and metric denominators. Inputs, labels, rules and scoring code were committed at `27058527f3e37c8829cf3d847061fecfa884da60` before the first held-out run. [The freeze manifest](benchmark/freeze.json) verifies those inputs. Raw JSON and Markdown reports for each split and mode sit beside the [saved totals](evidence/metrics.json).

| Split and mode | Correct changed | Other false | Missed | Unchanged noise | Precision | Recall |
|---|---:|---:|---:|---:|---:|---:|
| Development, changed | 2 | 0 | 0 | 0 | 2/2 | 2/2 |
| Development, full file | 2 | 0 | 0 | 1 | 2/3 | 2/2 |
| Held-out, changed | 4 | 0 | 1 | 0 | 4/4 | 4/5 |
| Held-out, full file | 4 | 0 | 1 | 3 | 4/7 | 4/5 |

Both modes analyzed the same 4 development files with 1 skipped file and 1 parse error. Both analyzed 10 held-out files with 3 skipped files and 1 parse error. The latter skips were an exact rename, a deletion and a Markdown file. Unchanged noise counts against precision. A zero denominator is stored as JSON null.

In the original run, the missed shell call was in `scope.py` on line 2. An unrelated function uses the same name as a parameter. The original file-wide ambiguity rule suppressed that match. These fixtures and labels are small and author-designed. They exercise specified behavior and do not establish accuracy on production repositories.

Other known misses include function-local or conditional imports, wrappers, runtime aliases, dictionary expansion, nonliteral shell flags and indirect deserialization. Dynamic monkey-patching and module identity at runtime are unresolved. A positive finding does not establish input provenance, reachability or exploitability. A reviewer decides whether the code requires a change.

## Verification and scope

The standard-library suite covers Git reference resolution, byte-stable reports, Markdown/JSON consistency, same-line calls, alias ambiguity, multiline anchors, syntax errors, size and time limits, and skip policies. A temporary-repository test fingerprints every regular file, including the index and object files, before and after scanning a staged, unstaged and untracked checkout. It configures unavailable diff helpers, sets interfering environment variables and checks the Git arguments and results.

The independent saved-evidence test rebuilds fixture commits, checks blob IDs against Git, cross-checks line membership with Python's diff algorithm, reads Markdown locations, and calculates both metrics from label sets without invoking the production scorer. The first hosted run on Ubuntu passed all 21 tests, ran the demo and reproduced the saved evaluation. The suite now has 28 tests (see the dated note in the verification record). [GitHub Actions run](https://github.com/RyanJBush/Secure-Autonomous-Code-Review-Platform/actions/runs/46337068367)

The MVP uses deterministic advisory records only. Local model manifests were present, but the two fixed rationales already summarize the observations and preserve byte-for-byte reproducibility. No model inference is part of this release. Build estimates, checks and the skills used are in [the verification record](VERIFICATION.md).

Reference documentation for the Git diff controls, Python call semantics and loader recommendations is available from [Git](https://git-scm.com/docs/git-diff), [Python](https://docs.python.org/3/library/subprocess.html#security-considerations) and [PyYAML](https://pyyaml.org/wiki/PyYAMLDocumentation).
