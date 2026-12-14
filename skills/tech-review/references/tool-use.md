# Tool use

Use the eighteen `tr_` tools when they are available. If neither MCP nor the CLI is ready, follow `references/bootstrap.md` from the Skill root. A newly registered MCP server does not need to appear before the current review can continue through the CLI. When the host can run the installed CLI, use the same core with:

```bash
tech-review runtime --workspace /absolute/project
tech-review schema tr_case_create
tech-review schema Claim
tech-review call tr_case_create --workspace /absolute/project --input request.json
```

Use argument arrays or safely quoted paths for spaces and non-ASCII filenames. Send multiline content in UTF-8 JSON files, not interpolated shell commands. A request file must contain one JSON object and no NaN/Infinity. The CLI's JSON result is the same response envelope used by MCP. A tool error exits nonzero.

Machine JSON stdout is UTF-8, including under a legacy Windows code page. Decode
captured bytes as UTF-8. If using a PowerShell text pipeline, configure that
pipeline's console decoder for UTF-8 as described in the installation guide;
the child cannot choose an arbitrary parent process's decoder.

## Safe CLI input

Never pass code or JSON payloads to an interpreter through a string, pipe, stdin, `python -c` or a `powershell -Command` one-liner. Endpoint protection can identify pasted-code one-liners as a ClickFix attack and block them. Save each payload as a UTF-8 `.json` file and run `tech-review call <tool> --input <file>`. Save any helper as a `.py` file and run it by path.

Do not install candidate packages on the host with npm, pip or other package managers to inspect them. Read their published metadata, source and documentation instead.

## Request and response rules

- Read `tech-review schema TOOL_NAME` for exact current fields. These schemas describe mutation inputs, not writable copies of read results.
- For a nested domain payload, call `tr_runtime` with `{"domain_schemas": ["Claim", "RequirementAssessment"]}` or use `tech-review schema Claim` (`--entity Claim` is also accepted). Read the returned descriptor's `schema` and notes. Default runtime output lists `available_domain_kinds`; it does not dump every schema. Only host-submittable kinds have writable shapes. Preserve required nested references and action identifiers.
- Reuse the same `idempotency_key` when retrying the same uncertain mutation. A different payload needs a different key. A new request ID does not make changed content an identical retry.
- Supply the current `expected_input_revision` for semantic mutations. If it conflicts, fetch current state and reconcile the user's intent; never blindly replace the expected number and resubmit old conclusions.
- Preserve `entity_revision` as a substantive content version. Interpretation review, readiness, task state and review references are core-owned projections. Do not submit them from a read object.
- References point to an exact `{id, entity_revision}`. A later revision is a different basis.
- Read `status`, `warnings`, `error`, `input_revision` and `event_seq`. `accepted` means accepted work, not successful completion. `partial` must remain visible.
- Handle `data.host_work` using existing host tools. `tr_work_next` returns a list of requests; `tr_search` with provider `host` returns a `public_search` request and `search_executed: false`. The host must actually search and import its records before claiming a search result.
- For failed or interrupted work, distinguish no results, no access, invalid input, missing resources and uncertain execution outcomes.

**Revisions**
Every tool that changes an existing case accepts `expected_input_revision`. `Mutation` tools require it. Other tools check it only when a non-null value is supplied.
To update an entity such as a Decision, reuse its ID and send `entity_revision = current + 1`. Conflicts report the current revision in `error.details.revision`.

**Reading sources**
Copy anchors from `data.anchor` in `tr_source_read`. The requested text is in `data.anchor.excerpt`, with `data.anchor.start`, `data.anchor.end`, `data.total_characters` and `data.next_offset`.

## Finalize a report using returned blockers

1. Submit the evidenced decision and read `data.readiness`. A submitted
   decision can legitimately remain unready.
2. Call `tr_work_next` or `tr_case_resume`. `data.host_work` contains current
   required work; `data.optional_work` holds pending reviews outside the current
   decision's required scope, including unselected current alternatives and
   historical assessments. Readiness does not validate those assessments.
   `data.adoption_work` lists declared validation actions and does not
   claim they ran. Read the explicit current conditions in `data.context`.
3. For each review blocker, copy its exact `target_ref`, `input_revision`,
   `review_kind` and `submission_fields`. Inspect the relevant evidence and
   supply the actual outcome, reviewer scope, findings, evidence and resolution.
4. The decision itself requires **both** a `decision` review and a separate
   `counterevidence` review. Claims and assessments also need their applicable
   semantic reviews. A pending counterevidence rework finding must be resolved
   in its own kind; a general acceptance cannot override it.
5. Read the updated readiness after each submission. Export when its blockers
   are empty. If export fails, inspect `error.details.readiness` and its exact
   next work; do not repeatedly submit the same generic decision review.

A review request has this structure. Substitute actual IDs/revisions and
review findings; the placeholders below are not executable identifiers:

```json
{
  "case_id": "<case ID>",
  "expected_input_revision": 2,
  "idempotency_key": "<unique key for this exact submission>",
  "review": {
    "target_ref": {"id": "<exact target ID>", "entity_revision": 1},
    "reviewed_input_revision": 2,
    "kind": "counterevidence",
    "scope": "<the counterevidence and whole-solution boundaries actually checked>",
    "reviewer_kind": "host_self_review",
    "reviewer_record": "<an honest description of this reviewing context>",
    "outcome": "rework",
    "findings": ["<an actual unresolved finding>"],
    "evidence_refs": [],
    "resolution": "<what must change before this finding is resolved>"
  }
}
```

Use `accept` only for an actually completed review that supports it. Returned
submission fields deliberately do not prefill an acceptance. Complete report
readiness is distinct from completing product validation; retain those future
actions and their pass criteria in the user answer.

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

Inspect `receipt.diagnostics` and, for failures,
`error.details.diagnostics`. They expose available HTTP status, redirect count,
retry interval, acquisition stage and content status without arbitrary headers.
`html_redirect`, `html_interstitial` and `client_rendered_shell` are limited
content observations; a transport success is not evidence that the requested
document was obtained. Follow an authorized official raw/documentation route,
or import text actually read through the host. Do not execute source scripts or
follow an HTML redirect automatically. A short real document is not rejected
because of its length. `text_extracted` still requires checking its meaning.

`tr_source_read` uses zero-based character offsets into the stored normalized text. Copy returned anchors and excerpts exactly; do not calculate an anchor from a web snippet or from differently normalized text. Request additional ranges when the excerpt omits the applicable condition.

For a long source, supply a nonempty `query` to select lexical matches within that receipt. Set `hit_limit` from 1 to 12 (default 6). In this mode, `limit` bounds the actual compact JSON **response data** in characters, including canonical anchors and bundle metadata; the tool envelope is excluded. Omit `offset`. Ordinary reads without `query` retain their existing offset/limit behavior.

Copy the returned `anchors` directly into `Claim.source_anchors` when appropriate. Each `bundles` entry identifies a `match_index` and its `required_context_indices` in that anchor array. Keep the match, headings, conditions and required context together. A bundle that cannot fit is omitted whole; `no_complete_bundle` or `context_budget` means to increase the budget, not that the source supports no claim.

Declare additional dependencies with `required_ranges`, mapping an exact match passage start to `[start,end]` character ranges from the same normalized source, for example `{"125": [[40, 90], [240, 310]]}`. Use offsets actually read from that source. Keys must identify real passage starts; invalid or out-of-source ranges are rejected. At most 32 keys and 8 dependencies per key are accepted.

Selection is lexical and semantic coverage remains incomplete. `no_lexical_match_in_source` describes only this query against this receipt; it does not establish absence of evidence in the source or elsewhere. Review unreturned matches, applicable versions and unstated conditions before drawing conclusions.

## Experiments and lifecycle

Prepare a specification before starting a run. Query the returned resource state. Never claim a run began because a specification was accepted. Retry a run only with an explicit retry relationship and new execution attempt. A cancel request is not observed termination; poll the job until its recorded state settles.

During CLI execution, a foreground call owns the running work. A finished CLI process does not leave an imaginary worker. MCP is a host-started process; if it disappears, reacquire state and reconcile interrupted work before continuing.
