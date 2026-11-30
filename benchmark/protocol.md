# Frozen evaluation protocol, version 1

Each split has one Git commit pair. All fixture text is constructed locally. Separate hand-authored labels list the expected changed findings, unchanged findings and per-path coverage states. The held-out split was reserved for scoring after the implementation and protocol were frozen. The same author designed both splits. This is synthetic regression evidence, not an independent estimate of field accuracy.

The matching key is the exact case-sensitive Git path, rule ID and 1-based head evidence line. There is at most one label per key. Every prediction spends one label at most. Unmatched or duplicate predictions are false findings. An unchanged prediction is counted as noise only when it matches a labeled unchanged location. Both noise and other false findings reduce precision. Misses are expected changed labels with no matched prediction. Precision = correct / (correct + false + noise). Recall = correct / (correct + missed). A zero denominator yields null (undefined). Skips and analysis errors are counted separately from classification. A failed coverage or commit-identity check invalidates the run.

Both modes use the same head blobs, rules, anchors and line mapping. A changed multiline anchor reports its first changed line. When no anchor line changed, the full-file baseline reports the anchor start. Only the baseline may emit unchanged findings. The baseline analyzes the same eligible touched files; it does not scan unrelated repository files.

File scope: added or modified regular lowercase .py paths. Git identifies exact-content renames. Deletions and detected renames get one skipped record each. Changed-content moves can appear as a deletion plus an addition. No copy detection. Error and skipped rows both make coverage partial.

Rule configuration: unconditional module-level imports of subprocess or yaml, and absolute from-imports, with optional aliases. For subprocess.run, Popen, call, check_call and check_output the anchor is the explicit shell keyword with a literal True value. For yaml.unsafe_load the anchor is the called selector. A unique binding must precede the use. Syntactically visible ambiguity suppresses the name file-wide. The labels represent the observed source pattern in its actual local scope, so a conservative suppression can be a labeled miss.

For the subprocess rule, a change to the resolved callable selector also qualifies. If both anchors changed, the keyword takes precedence and the call produces one finding.

The freeze manifest pins fixtures, labels, protocol, evaluator, implementation and ingestion policy using LF-normalized SHA-256 digests. Verify before producing or rescoring results. An update requires a new documented evaluation version.
