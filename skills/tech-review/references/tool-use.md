# Tool use

Use the eighteen `tr_` tools when they are available. When the host can run the installed CLI, use the same core with:

```bash
tech-review runtime --workspace /absolute/project
tech-review schema tr_case_create
tech-review call tr_case_create --workspace /absolute/project --input request.json
```

Use argument arrays or safely quoted paths for spaces and non-ASCII filenames. Send multiline content in UTF-8 JSON files, not interpolated shell commands. A request file must contain one JSON object and no NaN/Infinity. The CLI's JSON result is the same response envelope used by MCP. A tool error exits nonzero.

## Request and response rules

- Read `tech-review schema TOOL_NAME` for exact current fields. These schemas describe mutation inputs, not writable copies of read results.
- Reuse the same `idempotency_key` when retrying the same uncertain mutation. A different payload needs a different key. A new request ID does not make changed content an identical retry.
- Supply the current `expected_input_revision` for semantic mutations. If it conflicts, fetch current state and reconcile the user's intent; never blindly replace the expected number and resubmit old conclusions.
- Preserve `entity_revision` as a substantive content version. Interpretation review, readiness, task state and review references are core-owned projections. Do not submit them from a read object.
- References point to an exact `{id, entity_revision}`. A later revision is a different basis.
- Read `status`, `warnings`, `error`, `input_revision` and `event_seq`. `accepted` means accepted work, not successful completion. `partial` must remain visible.
- Handle `data.next_action` using existing host tools. `host_search` means *the host* must search and import its records. It is not a core-native search success.
- For failed or interrupted work, distinguish no results, no access, invalid input, missing resources and uncertain execution outcomes.

## Operation map

| Work | Operations |
|---|---|
| Capability diagnosis and case state | `tr_runtime`, `tr_case_create`, `tr_case_get`, `tr_case_resume` |
| Changed goals and conditions | `tr_case_update` |
| Research tasks and host work | `tr_plan_submit`, `tr_work_next` |
| Candidate discovery and content | `tr_search`, `tr_source_acquire`, `tr_source_read` |
| Claims and complete solution choices | `tr_analysis_submit` |
| Reviewed experimental execution | `tr_experiment_prepare`, `tr_experiment_start`, `tr_job_get`, `tr_job_cancel` |
| Decision, exact-version review and report | `tr_decision_submit`, `tr_review_submit`, `tr_report_export` |

For `tr_analysis_submit`, send a batch of allowed `kind` and `payload` pairs. The allowed kinds are Capability, CandidateVersion, Discovery, Claim, RequirementAssessment and SolutionPlan. Requirements and Assumptions belong to case creation or update. Sources, experiment outcomes and report snapshots are core observations; do not fabricate them through analysis.

Complete plan tasks with explicit `completions`, referencing the task version and supporting result versions. A reason is required when waiting, failing or cancelling. Work not performed cannot be marked done merely because a plausible answer was generated.

## Source imports

For a public URL, select URL acquisition. For source text obtained through the host, select text import and declare `imported_host_record`. For text the user supplies, declare `user_supplied`. Keep the original URL and applicable version when known. The origin declaration must describe what happened.

Local file import requires the process to have an explicit allowed input root. For CLI use, add `--input-root /absolute/allowed-directory`. Do not register the whole home directory for convenience. Downloading and reading a file is different from executing it.

`tr_source_read` uses zero-based character offsets into the stored normalized text. Copy returned anchors and excerpts exactly; do not calculate an anchor from a web snippet or from differently normalized text. Request additional ranges when the excerpt omits the applicable condition.

## Experiments and lifecycle

Prepare a specification before starting a run. Query the returned resource state. Never claim a run began because a specification was accepted. Retry a run only with an explicit retry relationship and new execution attempt. A cancel request is not observed termination; poll the job until its recorded state settles.

During CLI execution, a foreground call owns the running work. A finished CLI process does not leave an imaginary worker. MCP is a host-started process; if it disappears, reacquire state and reconcile interrupted work before continuing.
