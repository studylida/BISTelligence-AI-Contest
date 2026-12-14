---
name: tech-review
description: Review a proposed technical idea against the user's actual requirements using public implementation, operational, commercial and research evidence. Use for predevelopment feasibility checks, technology or open-source adoption, adopt/adapt/build decisions, risk reviews, and revisiting a previous technical choice after requirements change. Produce an actionable decision summary and traceable technical details using the existing host agent and the local tech-review tools; no separate model API key is required.
---

# Technical review

Turn the user's idea into a defensible next decision. Use the current host for reasoning and its available research tools; use the local core for evidence, revisions, execution observations and fixed reports. A successful tool call verifies its stated operation, not the truth of an interpretation.

## First use from a repository URL or copied Skill

Treat "use this repository/Skill to review my idea" as a request to carry out the review, including permitted preparation. Check whether `tr_runtime` is available. Otherwise use an available `tech-review` CLI, or follow [bootstrap.md](references/bootstrap.md) to prepare the full core in an isolated environment. A copied Skill folder does not by itself contain the Python core.

Continue with the CLI in this session when MCP tools are unavailable; both use the same core. Do not require MCP registration, a new session, or a host choice merely to begin. Keep the user's review workspace distinct from the tool checkout. Handle preparation yourself instead of handing the user a shell checklist. Use the host's normal permission flow for genuinely blocked actions, and describe any unresolved blocker accurately.

## Start or resume

1. Call `tr_runtime` through MCP or its CLI equivalent after the first-use check. Treat host-native search, source access and isolated experiments as separate capabilities. Do not infer that the core can call the host model or native search tools.
2. For an existing case, call `tr_case_resume` before changing it. Use current conditions and exact entity revisions; do not reconstruct state from a previous chat summary alone.
3. For a new case, record the idea and intended decision with `tr_case_create`. Separate confirmed requirements from assumptions and missing values. Persist each material host assumption as an `Assumption` with `status: proposed`; a caveat only in chat will not survive resumption. Preserve an explicitly mandatory condition as hard; do not silently relax it to obtain a recommendation.
4. Read [tool-use.md](references/tool-use.md) when forming tool requests or using the CLI instead of MCP. Follow [Safe CLI input](references/tool-use.md#safe-cli-input) for file-based requests, helper scripts and candidate inspection. Read operation schemas before inventing a payload. Let the core allocate identifiers and projection state where supported.

Use four user-facing concepts: start a review, read the result, change conditions, continue the review. Do not ask the user to fill in domain objects or internal status codes.

## Find the decision that needs evidence

Clarify the intended use, deployment boundary, hard constraints and what the user will do next. Ask only when an unknown could change the choice, cannot be learned from permitted material, and is better resolved by asking than by explicit conditional alternatives. Group at most three necessary questions; continue independent research while waiting.

Split the needed outcome into meaningful capabilities and integration boundaries. Include existing internal assets, configuration and doing nothing when relevant. Compare a complete solution as well as its components: authentication, data movement, deployment, total cost and end-to-end latency can fail even when each component looks suitable.

Submit a plan in which each task states the decision question, the requirement it informs, what evidence would change the decision and when investigation is sufficient. Read the relevant sections of [domain-checks.md](references/domain-checks.md); these are kinds of ideas to review, not eight engines to build.

## Investigate and preserve evidence

Follow [evidence-review.md](references/evidence-review.md). Use sources according to the question, without requiring every source category for every idea.

- **Implementation:** inspect the actual relevant code, configuration, interface and tests. Distinguish a test file's existence from relevance and from an observed passing run.
- **Operations:** connect reports and issues to the affected version, workload and environment. An issue being closed is not itself proof that the problem is fixed.
- **Use conditions:** inspect the relevant project's, model's and data's terms for the proposed usage. Record unresolved interpretation and its effect; do not pronounce legal approval from a license label.
- **Research:** use papers when they can resolve technical uncertainty. Check the tested setting and implementation. Citation counts and publication dates do not establish applicability. For each paper you rely on, anchor one claim to the paper and say in its statement why the paper was needed, the citation count with its source and date (or "인용 수 확인 못 함"), and the official implementation; anchor that claim to the implementation's repository too, or write "공식 구현 확인 못 함". The report's paper section is built from these claims.
- **Commercial alternatives:** include current products and actual plan limits when they are plausible alternatives. Do not assume that building is necessary because one repository search found nothing.

Generalize customer names, internal project labels and unnecessary confidential detail before *public* queries. Cloud reasoning input is permitted under the user's settings; public-search minimization is a separate boundary. The local core cannot intercept host tools, so before *every* host-native web search, run the query through `tech-review policy-check --workspace <workspace> --case-id <case> --query "<query>"`. Send only the query it returns. If it reports `blocked`, do not search with that text. With `--case-id`, the report appendix lists each allowed query after minimization, whether or not the host sent it.

Record source content through `tr_source_acquire` and read exact ranges with `tr_source_read`. Imported host records remain imported records. Do not label a snippet, metadata result, inaccessible page, proposed experiment or generated example as an inspected source or executed result.

Bind each material claim to exact source anchors or actual experiment runs and state its applicable conditions. Preserve the relevant heading, version and experimental conditions alongside the quoted result. For a number from a paper or benchmark, the claim's conditions must be that experiment's own (dataset and split, metric, setting, hardware or version), followed by how they differ from the user's case; do not fill them with an unrelated source's metadata. Flag numbers that disagree between, or within, sources. Check counterevidence, incompatible versions and duplicated source lineages. Record unsupported interpretations as unresolved, not as confirmed facts.

## Hunt for traps

Before assessing, look for the traps a README will not tell the user. Search each category explicitly:

- **License and use terms:** terms that block the intended commercial, internal or redistributed use, including model and data terms.
- **Real failures:** failures reported in issues, pull requests, changelogs or discussions that match the user's version, scale or environment.
- **Where it breaks under our conditions:** a stated limit, default or design choice that fails one of the user's own requirements.

Record each trap as a `Claim` with a `trap` object (`category`, `severity`, `impact` under the user's conditions, `mitigation`) and bind it to a quoted source anchor or an actual experiment run. Narrow that anchor to the sentence that states the fact, not the surrounding heading, front matter or function signature: the report quotes a single line from it. For a category with no trap, state "searched, none found" in the decision's search limitations together with what was searched. Do not invent a trap to fill a category.

## When the user gives data and an interpretation

When the user supplies a CSV with a conclusion drawn from it ("feature X predicts failures", "group A performs better"), check the interpretation before accepting it. This includes an idea review whose case rests on a data result, such as a PoC accuracy: run the check within the same case and list its traps with the others. Run `tech-review data-check --csv <file> --claim "<the user's interpretation>" [--target <col>] [--time <col>] [--group <col>] --output <dir>/<name>.json` with the output inside an allowed input root. It computes reproducible statistics for informative missingness, class imbalance and base-rate accuracy, single-feature leakage, multiple comparisons (Benjamini-Hochberg), Simpson-type reversals across groups, time drift, whether the strongest feature keeps its rank in both time halves, and small samples, and it compares the claim's wording with the data: causal wording on observational data, and a claimed accuracy at or below the majority baseline.

Import the generated `.txt` file with `tr_source_acquire` (`mode: file`) and record each triggered finding as a `Claim` with a `data_interpretation` trap anchored to its exact line. Report checks that ran without triggering as checked, not as proof that the interpretation holds. The checker does not see how the data was collected; ask about collection and labeling when a finding depends on it. It also does not see the analysis procedure: when a reported model score is involved, ask whether feature selection, scaling and imputation were fitted inside each cross-validation fold and whether the split follows time order. If features were chosen on all data before cross-validation, record a `data_interpretation` trap: that procedure can score well above chance even on random labels.

## Assess and recommend

Submit requirements, capabilities, candidates, claims, assessments and solution combinations through the corresponding core operations. Keep assessments as pass, fail, unknown or not applicable with a reason. Do not average away a hard failure with a high aggregate score.

For each capability choose `existing`, `adopt`, `adapt`, `build` or `no_change`, using these meanings:

- `adopt`: use the candidate as published; only configuration and integration work is ours.
- `adapt`: change, fork or wrap the candidate's own behavior.
- `existing`: an asset or platform feature the user already owns.
- `build`: no candidate covers the capability after a recorded search.

Integration glue around a published package is still `adopt`. State what is reused, changed, connected and verified. Record why decision-relevant candidates were selected, rejected or deferred, including alternatives found outside the core search. Before proposing `build`, investigate existing ways to fill that specific gap. Keep the build boundary provisional when that comparison is incomplete. Follow [decision-continuity.md](references/decision-continuity.md) for the small structured records that preserve these distinctions. Select one overall recommendation:

- `proceed`: a selected mature candidate meets every hard requirement, no high-severity trap is unresolved, and what remains are routine adoption steps.
- `proceed_with_conditions`: the choice is viable, but a named and cheap condition must hold, such as a contract, a configuration or a version pin.
- `validate_first`: only when a specific uncertainty that could change the choice needs an experiment or measurement. Name that experiment and its pass criterion.
- `revise_requirements`, `defer` or `stop`: no candidate can meet the hard requirements as stated.

Routine adoption checks, such as pinning a version, running a smoke test or reading the changelog before an upgrade, are adoption actions. They are never by themselves a reason for `validate_first`. A selected candidate with a failed hard requirement is rejected by the core. That holds unless you record a passing assessment of the same candidate whose `applies_when` names the changed condition, such as a purchased commercial license.

Use experiments only for uncertainty that can change the decision. Specify the target claim, fixed inputs, comparison, measurement and pass criteria before execution. Use `tr_experiment_prepare` and `tr_experiment_start`; if the isolated runner or required resource is unavailable, report that fact and give the next validation action. Do not run downloaded candidate code through an unrestricted shell to make a missing runner look available.

Before finalizing, inspect contrary evidence and check that the selected *whole solution* meets hard conditions. Use `tr_work_next` and its `readiness.blockers` to complete the exact required reviews. The decision needs separate `decision` and `counterevidence` review declarations; review its supporting claims and assessments too. Follow [tool-use.md](references/tool-use.md) for finalization and error recovery. Submit each actual outcome with `tr_review_submit`; never auto-accept a returned task merely to clear the queue. A self-review remains a self-review; do not relabel it independent validation.

Use conditional proceeding for conditions still to verify. If the selected solution or one of its components has a failed hard requirement, choose a compliant alternative or recommend changing the solution, validating a different approach, or stopping. For conditional recommendations, include the action allowed now, the action still blocked, the verification and pass criterion, and the alternative if it fails. For a bounded unknown, preserve its limit without withholding an otherwise useful decision. Write each next action's description and each gate's condition as one short sentence a non-developer can read; the report's one-page summary shows them verbatim. Put steps, thresholds and methods in the acceptance criteria, pass criteria and on-failure fields, which the appendix carries. Search access failures alone justify neither `build` nor `stop`.

## Deliver and handle change

Export through `tr_report_export` so the summary, appendix and structured data share one fixed snapshot. Use [decision-output.md](references/decision-output.md) for the chat explanation. Distinguish the review's completed/partial state from the recommendation itself: a complete review can correctly recommend deferring.

When a condition changes, call `tr_case_update`, then inspect affected and potentially omitted relationships. Read the current conditions, still-proposed assumptions and existing validation gates from the saved case. Carry forward each outstanding gate unchanged or explain its replacement or retirement; retirement never means a test passed. Reuse source observations only when their identity, freshness and applicability still hold. Review the whole proposed solution for missing dependency links. Export a new snapshot; keep prior reports unchanged.

On continuation, distinguish report blockers, optional reviews outside the current decision's required scope, and adoption validation actions. Optional work can include unselected current alternatives and historical assessments; report readiness does not validate them. A completed report can still require product experiments. Do not describe a retained candidate or a proposed test as validated functionality. Give the case ID and workspace with the report so another session can resume even if a note cannot be opened.

Report what was actually searched, read, executed and reviewed. Do not claim comprehensive market coverage, reliable commercial suitability, three-host support or competitive superiority from the presence of this Skill or from schema validation.
