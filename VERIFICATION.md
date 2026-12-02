# Local verification record

Verified November 29, 2026 on Windows with Python 3.13.7 and Git 2.55.0.windows.5. The freeze revision is `27058527f3e37c8829cf3d847061fecfa884da60`. The implementation, fixtures, labels, metric records and independent evidence test were checked from a fresh local bundle clone of `fdb59fa1d090e20ad779b05ce7cd89517c7906e4`.

| Acceptance check | Observed result | Evidence |
|---|---|---|
| Clean checkout and public demo | Pass. 21 tests passed in 11.317 s on this run. The demo invoked the CLI, accepted expected exit 3, and produced two matching report files. | `python -B -m unittest discover -v`, `python -B demo.py --out ../p21-demo` |
| Exact commits and changed syntax | Pass. Independent fixture reconstruction reproduced both commit pairs, every analyzed blob ID, the saved evidence lines, and the Markdown locations. | `tests/test_evidence.py`, `evidence/{dev,heldout}/commits.json` |
| Read-only boundary | Pass on the synthetic dirty checkout. The complete file-content fingerprint, including staged index bytes, matched before and after. Git argument traces included both helper-disabling flags. | `RepositoryTests.test_dirty_checkout_and_external_helpers` |
| Incomplete coverage | Pass. Dev had 4 analyzed, 1 skipped, 1 parse error. Held-out had 10 analyzed, 3 skipped, 1 parse error. Parser timeout and inventory truncation were exercised separately. | Coverage records in each saved review, plus integration tests |
| Frozen held-out metrics | Pass. The scorer reproduced four metric records. A separate test used set intersections and differences over saved locations and manual labels. | `python -B evaluate.py --verify evidence`, `tests/test_evidence.py` |
| Deterministic regeneration | Pass. All 11 evaluation artifacts from the clean checkout matched saved bytes by SHA-256. Both demo report files also matched. Checkout status was clean afterward. | `python -B evaluate.py --out ../p21-evaluation`, raw reports and totals under `evidence/` |
| Hosted CI | Pass on Ubuntu at `6c252f0`. All 21 tests passed in 2.065 s. The demo, frozen rescoring, regeneration and evidence comparison passed. | [First hosted run](https://github.com/RyanJBush/Secure-Autonomous-Code-Review-Platform/actions/runs/46337068367) |

The held-out head is `9fc7105fd6195044f629ad9dfc9f1e3bc20a8cda`. For the changed-line mode, four of four emitted findings matched changed labels, out of five expected. Full-file mode emitted the same four correct findings plus three unchanged locations. The remaining missed call and its cause are documented in the README. This was an automated local audit by the implementer using an independent calculation; the work has not received external review.

## Update, December 1, 2026

The table above records the original November 29 run and is unchanged. Since then:

- The suite has 28 tests: 21 original, 1 added with the scope-aware rules (22), and 6 in `tests/test_verify.py` for manifest selection and the post-hoc label. Local run: `python -B -m unittest discover`, 28 tests OK on Windows with Python 3.13.7.
- `evaluate.py --verify` now selects the manifest by results directory. `evidence/` is checked against `benchmark/freeze.json` and `results/scope-v2/` against `benchmark/freeze-scope-v2.json`. Before this change, every `--verify` run, including `--verify evidence`, checked the v2 manifest. Scoring inputs are enforced; producer files changed since each freeze are listed, not enforced. Local output for `evidence`: scoring inputs match `freeze.json`; `evaluate.py` and `reviewer/rules.py` differ and were not run.
- `--out` checks `benchmark/freeze-scope-v2.1.json` in full. It is the v2 manifest with only the `evaluate.py` digest updated.
- CI now runs the unittest suite, the demo, `--verify evidence`, `--verify results/scope-v2`, a fresh `--out` run and `git diff --no-index --exit-code` of that run against `results/scope-v2`. It no longer diffs against `evidence/`.
- `results/scope-v2/metrics.json` was regenerated with `python -B evaluate.py --out` and only gained a `notes.heldout` field. It labels the 5/5 as a post-hoc regression check on the known miss, not an unbiased held-out estimate. Every other regenerated file is byte-identical.

## Effort and tools

| Milestone | Planned engineering effort |
|---|---:|
| Scope and contract | 1 hour |
| Git ingestion and mapping | 2 hours |
| Rules and reports | 3 hours |
| Tests and frozen evaluation | 2 hours |
| Documentation and demo | 2 hours |
| Total estimate | 10 hours |

Observed automated-session elapsed time from initial preflight through clean-checkout byte comparison was approximately 13 minutes (around 8:21–8:34 p.m. Eastern). This is wall time, not a measurement of human engineering hours. Packaging followed verification.

| Installed skill used | Contribution |
|---|---|
| planning-with-files | Recorded the five milestones, decisions, recovery steps and observed progress separately from estimates. |
| code-review-excellence | Shaped each advisory into a specific observation, rationale and practical remediation. |
| independent-quality-auditor | Mapped claims to raw artifacts, reconstructed fixtures and checked the decisive metrics independently of the production scorer. |

The reviewer and all fixtures use Git and Python's standard library. No new skill or runtime dependency was installed. The adjacent portfolio repositories were left untouched. The only reuse from an earlier project was the lightweight unittest/CI approach.

## Issues resolved during verification

The first report round-trip test found a Markdown count-order discrepancy after JSON reload. The renderer now uses explicit count order, and the regression passes. The managed default Windows temporary directory denied fixture writes, so verification used the writable scratch setting in the README. A shell-dependent local Git transport was blocked by the environment; cloning from a self-contained Git bundle succeeded.

The optional model summary was omitted. The fixed findings already contain review-ready summaries, and local inference adds no evidence for either rule.
