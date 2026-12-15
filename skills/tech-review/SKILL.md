---
name: tech-review
description: Review a proposed technical idea against the user's actual requirements using public implementation, operational, commercial and research evidence. Use for predevelopment feasibility checks, technology or open-source adoption, adopt/adapt/build decisions, risk reviews, and revisiting a previous technical choice after requirements change. Produce an actionable decision summary and traceable technical details using the existing host agent and the local tech-review tools; no separate model API key is required.
---

# Technical review

**이 위험을 확인한 결과에 따라 지금 내릴 결정이 실제로 달라지는가?**

Work through three roles in one review with the same host and tools. Investigate rigorously and name the concrete choice that follows. Use the current host for reasoning and its available research tools; use the local core for evidence, revisions, execution observations and fixed reports. A successful tool call verifies its stated operation, not the truth of an interpretation.

## First use from a repository URL or copied Skill

Treat "use this repository/Skill to review my idea" as a request to carry out the review, including permitted preparation. Check whether `tr_runtime` is available. Otherwise use an available `tech-review` CLI, or follow [bootstrap.md](references/bootstrap.md) to prepare the full core in an isolated environment. A copied Skill folder does not by itself contain the Python core.

Continue with the CLI in this session when MCP tools are unavailable; both use the same core. Do not require MCP registration, a new session, or a host choice merely to begin. Keep the user's review workspace distinct from the tool checkout. Handle preparation yourself instead of handing the user a shell checklist. Use the host's normal permission flow for genuinely blocked actions, and describe any unresolved blocker accurately.

## Fix today's decision scope

Start with the outcome and the decision due now (기술 선택 / 시제품 착수 / 고객 배포). Record the scope and intended action in `tr_case_create.goal` and reflect them in `Decision.scope`. On resume check the saved goal and use `tr_case_update` for a changed scope. Keep later deployment obligations visible without letting them block a technology choice or prototype they cannot change.

1. Call `tr_runtime` through MCP or its CLI equivalent after the first-use check. Treat host-native search, source access and isolated experiments as separate capabilities. Do not infer that the core can call the host model or native search tools.
2. For an existing case, call `tr_case_resume` before changing it. Use current conditions and exact entity revisions; do not reconstruct state from a previous chat summary alone.
3. For a new case, record the idea and intended decision with `tr_case_create`. Separate confirmed requirements from assumptions and missing values. Persist each material host assumption as an `Assumption` with `status: proposed`; a caveat only in chat will not survive resumption. Preserve an explicitly mandatory condition as hard; do not silently relax it to obtain a recommendation.
4. Read [tool-use.md](references/tool-use.md) when forming tool requests or using the CLI instead of MCP. Follow [Safe CLI input](references/tool-use.md#safe-cli-input) for file-based requests, helper scripts and candidate inspection. Read operation schemas before inventing a payload. Let the core allocate identifiers and projection state where supported.

Use four user-facing concepts: start a review, read the result, change conditions, continue the review. Do not ask the user to fill in domain objects or internal status codes.

## 1. 탐색자 — Find alternatives

Clarify the intended use, deployment boundary, hard constraints and what the user will do next. Ask only when an unknown could change the choice, cannot be learned from permitted material, and is better resolved by asking than by explicit conditional alternatives. Group at most three necessary questions; continue independent research while waiting.

Split the needed outcome into meaningful capabilities and integration boundaries. Look broadly across permitted internal assets, products, open source, papers, implementation cases and different approaches. Give the strongest case for each plausible option, including keeping the current method or omitting a feature. Drop the initially named technology if another route meets the underlying goal and that technology is not mandatory. Compare a complete solution as well as its components: authentication, data movement, deployment, total cost and end-to-end latency can fail even when each component looks suitable.

Submit a plan in which each task states the decision question, the requirement it informs, what evidence would change the decision and when investigation is sufficient. Read the relevant sections of [domain-checks.md](references/domain-checks.md); these are kinds of ideas to review, not eight engines to build.

### Research safely

Follow the source checks in [evidence-review.md](references/evidence-review.md). Use sources according to the question, without requiring every source category for every idea.

Generalize customer names, internal project labels and unnecessary confidential detail before *public* queries. Cloud reasoning input is permitted under the user's settings; public-search minimization is a separate boundary. The local core cannot intercept host tools, so before *every* host-native web search, run the query through `tech-review policy-check --workspace <workspace> --case-id <case> --query "<query>"`. Send only the query it returns. If it reports `blocked`, do not search with that text. With `--case-id`, the report appendix lists each allowed query after minimization, whether or not the host sent it.

Record source content through `tr_source_acquire` and read exact ranges with `tr_source_read`. Imported host records remain imported records. Do not label a snippet, metadata result, inaccessible page, proposed experiment or generated example as an inspected source or executed result.

Bind each material claim to exact source anchors or actual experiment runs and state its applicable conditions. Preserve the relevant heading, version and experimental conditions alongside the quoted result. For a number from a paper or benchmark, the claim's conditions must be that experiment's own (dataset and split, metric, setting, hardware or version), followed by how they differ from the user's case; do not fill them with an unrelated source's metadata. Flag numbers that disagree between, or within, sources. Check counterevidence, incompatible versions and duplicated source lineages. Record unsupported interpretations as unresolved, not as confirmed facts.

## 2. 적대적 검토자 — Challenge decisive claims

Try to disprove the strongest reasons for each choice. Compare README promises with implementation and test assertions, trace affected and fixed releases, and check use terms and paper settings. For every risk explain whether it applies here, what remedy exists and which choice would change. A failure in another language or environment is a hypothesis to test locally until applicability is established.

Investigate license restrictions, real failures and limits under the user’s conditions. Follow [trap recording](references/evidence-review.md#trap-recording). Never invent a trap to fill a category.

For numerical claims check leakage, evaluation populations, baselines and incompatible comparisons. With supporting CSV data, follow [data checks](references/evidence-review.md#data-checks) in this case. A one-line idea without data gets the full alternatives, evidence and decision review.

## 3. 의사결정자 — Challenge the critique and decide

Recheck the reviewer's objections against the whole solution and today's scope. For proceeding, confront the strongest contrary evidence. For validation or deferral, confront the strongest case for starting now. In the separate `counterevidence` review record that argument in `findings` and briefly explain in `resolution` why you accepted or rejected it and how the decision changed or held. Use `host_self_review` for this same-host pass. Claim independent review only when a separate reviewer actually performed it.

Submit requirements, capabilities, candidates, claims, assessments and solution combinations through the corresponding core operations. Keep assessments as pass, fail, unknown or not applicable with a reason. Do not average away a hard failure with a high aggregate score.

For each capability choose `existing`, `adopt`, `adapt`, `build` or `no_change`, using these meanings:

- `adopt`: use the candidate as published; only configuration and integration work is ours.
- `adapt`: change, fork or wrap the candidate's own behavior.
- `existing`: an asset or platform feature the user already owns.
- `build`: no candidate covers the capability after a recorded search.
- `no_change`: leave the current method in place without new work.

Integration glue around a published package is still `adopt`. Show which evidence added, removed or narrowed work, and what is reused, changed, connected and verified. Record why decision-relevant candidates were selected, rejected or deferred, including alternatives found outside the core search. Before proposing `build`, investigate existing ways to fill that specific gap. Keep the build boundary provisional when that comparison is incomplete. Follow [decision-continuity.md](references/decision-continuity.md) for the small structured records that preserve these distinctions. Choose one recommendation for this scope, without targeting a distribution or prescribing answers for particular cases.

- `proceed` — The whole solution meets every explicitly confirmed hard requirement in scope. No high-severity risk remains unresolved for this choice and only routine adoption work remains.
- `proceed_with_conditions` — The route is clear. Separate work allowed now from work waiting on a specific condition.
- `validate_first` — A measurement could change today's choice. Give the key question, smallest decisive experiment, pass criterion and choices on success and failure in [gate conditions](references/decision-continuity.md#gate-conditions).
- `revise_requirements` — Name the conflicting requirements and which proposed change enables which alternative. Keep requirements binding until explicitly changed.
- `defer` — Name the missing resource, access or organizational decision and the observable resume condition in `revisit_triggers`.
- `stop` — Give a confirmed reason against pursuing this scope, compare with the status quo or alternatives and record what would justify reconsideration.

Before choosing `defer` or `stop`, distinguish the user's goal from the named candidate. If the candidate is optional, check the best remaining route against the same hard requirements. Record a rejected or deferred candidate in `candidate_dispositions`. Keep the overall decision scoped to the user's goal. If the user requires a particular candidate, preserve that constraint and label any alternative as a proposed change requiring approval.

In the counterevidence review, identify which specific action each blocker prevents. Record independent work in `allowed_next_actions` only when supported and authorized. A missing specification can leave the integration undecided while the boundary between reusable tooling and domain-specific work is already clear. If all credible routes are blocked, explain the common blocker or the reason for each one. Do not invent an alternative just to avoid deferral.

Routine adoption checks, such as pinning a version, running a smoke test or reading the changelog before an upgrade, are adoption actions. They are never by themselves a reason for `validate_first`. A failed hard requirement blocks proceeding, including conditional proceeding. Choose a compliant alternative unless a supported pass for the same candidate and requirement names a genuinely changed condition in `applies_when`, such as a purchased commercial license. Resolve contradictory assessments under identical conditions.

Use experiments only for uncertainty that can change the decision. Specify the target claim, fixed inputs, comparison, measurement and pass criteria before execution. Use `tr_experiment_prepare` and `tr_experiment_start`; if the isolated runner or required resource is unavailable, report that fact and give the next validation action. Do not run downloaded candidate code through an unrestricted shell to make a missing runner look available.

Before finalizing, inspect contrary evidence and check that the selected *whole solution* meets hard conditions. Use `tr_work_next` and its `readiness.blockers` to complete the exact required reviews. The decision needs separate `decision` and `counterevidence` review declarations; review its supporting claims and assessments too. Follow [tool-use.md](references/tool-use.md) for finalization and error recovery. Submit each actual outcome with `tr_review_submit`; never auto-accept a returned task merely to clear the queue.

For conditional proceeding, also [record gates](references/decision-continuity.md#gate-conditions). Keep bounded unknowns visible without withholding a useful decision. Search access failures alone justify neither `build` nor `stop`.

## Deliver and handle change

Export through `tr_report_export` so the summary, appendix and structured data share one fixed snapshot. Use [decision-output.md](references/decision-output.md) for the chat explanation. Distinguish the review's completed/partial state from the recommendation itself: a complete review can correctly recommend deferring.

When a condition changes, call `tr_case_update`, then inspect affected and potentially omitted relationships. Read the current conditions, still-proposed assumptions and existing validation gates from the saved case. Carry forward each outstanding gate unchanged or explain its replacement or retirement; retirement never means a test passed. Reuse source observations only when their identity, freshness and applicability still hold. Review the whole proposed solution for missing dependency links. Export a new snapshot; keep prior reports unchanged.

On continuation, distinguish report blockers, optional reviews outside the current decision's required scope, and adoption validation actions. Optional work can include unselected current alternatives and historical assessments; report readiness does not validate them. A completed report can still require product experiments. Do not describe a retained candidate or a proposed test as validated functionality. Give the case ID and workspace with the report so another session can resume even if a note cannot be opened.

Report what was actually searched, read, executed and reviewed. Do not claim comprehensive market coverage, reliable commercial suitability, three-host support or competitive superiority from the presence of this Skill or from schema validation.
