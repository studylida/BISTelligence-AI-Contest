# Preserve conditions, alternatives and validation

Use these records when a choice depends on a provisional input, when comparing
reuse with custom development, or when changing an earlier decision. Read the
current domain schemas before forming requests. These are host declarations
with traceable references, not independent factual certification.

## Conditions and assumptions

Record the user's actual constraints as Requirements, retaining `origin`,
`value_status` and `confirmation`. A host-selected sample format, expected
deployment environment or estimated budget remains a proposed Assumption until
there is appropriate confirmation. Do not turn "start by testing PDF and XLSX"
into "the user requires PDF and XLSX" in the next answer.

For a material assumption, provide `statement`, `reason`, `verification_method`,
`status: proposed`, affected requirement references and available source
references. Keep missing values explicit. On resumption use
`data.context.confirmed_requirements`, `tentative_requirements` and `assumptions`
from `tr_case_resume`/`tr_work_next`; do not rebuild the conditions from memory.

When confirming an assumption, add `confirmation_evidence` with its actual
`kind`, the confirmation `statement` and exact `source_refs`. The kinds are
`user_statement`, `supplied_document`, `research_evidence` and
`experiment_observation`. Preserve the user statement as a user-supplied source
when it is the basis. A technical source or experiment can resolve a technical
assumption; it cannot establish that the user requested a particular scope.
Keep the confirmation claim as narrow as its supporting material.

Old reports without a confirmation record remain readable. Their omission is
not retroactively filled with an invented confirmation.

## Compare alternatives at the decision boundary

For each relevant alternative, record a `candidate_dispositions` item on the
SolutionPlan:

- `target_ref` and `target_kind`: the exact CandidateVersion (`candidate`) or
  Discovery (`discovery`).
- `capability_refs`: the capabilities whose choice it could change.
- `disposition`: `selected`, `rejected` or `deferred`.
- `reason` and `evidence_refs`: what was learned and why it affected the choice.

Record important host-discovered alternatives too. A catalog miss is not proof
that no existing implementation exists. A relevant metadata result can be
deferred because its implementation remains unread; do not describe that as a
verified rejection. No fixed candidate count establishes sufficient coverage.

Add a `comparison` to each StrategyChoice when its comparison scope is known:

```json
{
  "status": "provisional",
  "findings": "The investigated components cover extraction; a complete row-lineage workflow remains unverified.",
  "evidence_refs": [],
  "limitations": ["An integrated alternative may reduce the proposed adapter work."]
}
```

This is an illustrative declaration, not a factual result. Replace its text
and references with this review's observations. Use `investigated` only when
the stated comparison has actual supporting evidence and relevant alternative
dispositions. This status describes the recorded scope; it does not certify
exhaustive market coverage, suitability or the smallest possible build.

Before choosing `build`, look for existing implementations of the exact gap
that matters. State what the comparison covered, what could be reused, and why
the remaining boundary needs custom work. If access or time prevents that
comparison, keep the boundary provisional and make the missing check actionable.

## Gate conditions

For `validate_first` and `proceed_with_conditions`, declare actions in `next_actions` and connect them through `gate_conditions`. Keep action descriptions and conditions to one short sentence each for the summary.

- `condition` states the deciding question. For validation, identify what result would actually switch the choice.
- `verification_action_id` points to an action in `allowed_next_actions` (kind `validate`, `review` or `clarify`). For validation, describe the smallest decisive test and put inputs, comparison and method in its acceptance criteria.
- `pass_criteria` gives the observable threshold. Label proposed thresholds as proposals.
- `blocked_action_ids` points to actions in `gated_actions` that name the choice on success. Start them only after all applicable gates and prerequisites are met.
- `on_failure` names the alternative to take if the criterion fails, including keeping the current method when appropriate. “Try again” alone leaves the decision unanswered.

## Preserve earlier validation obligations

Before a revised decision, read the preceding decision and its gates. A new
OCR requirement does not resolve an earlier unanswered QA-accuracy requirement.
Retain every still-applicable criterion, including abstention or source-location
checks, unless an explicit scope change or evidence justifies its removal.

An identical gate can be carried forward unchanged. For a changed or removed
gate, add one `gate_resolutions` item to the new Decision:

- `previous_decision_ref`: the exact preceding Decision version.
- `gate_id`: the earlier gate's identifier.
- `disposition`: `carried_forward`, `replaced` or `retired`.
- `current_gate_ids`: the current gate identifiers, empty only for retirement.
- `reason` and `evidence_refs`: why this treatment is appropriate.

For `carried_forward`, keep the condition, pass criterion, failure response and
requirement scope unchanged. If these change, use `replaced` and explain the
coverage change. Use gate `requirement_refs` to show which requirements the
verification covers. Preserve both the old baseline and newly added conditions
when replacing one gate with several.

Retirement means that the gate no longer controls this decision. It does not
mean the validation passed. Link actual measurements when claiming a test
passed; otherwise describe the work as proposed, pending or unperformed.
Do not call retained text/XLSX functionality "validated" merely because the new
decision focuses on scanned documents.

The core checks reference identity and explicit accounting. The host must still
review whether a replacement criterion covers the original risk and whether a
retirement reason is supported.
