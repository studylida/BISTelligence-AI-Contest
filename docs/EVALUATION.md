# Development and release evaluation

For the separate four-case comparison of the lightweight Skills, see [the December 15 summary](SKILL_COMPARISON.md). That exercise does not establish the core release criteria below.

The evaluator processes recorded runs and reviewer judgments. It does not call
an LLM, run a competitor, manufacture a score, or verify that a purported human
review actually occurred. No observed evaluation records are bundled.

## Contents

- `evals/development/cases.json`: 16 visible task prompts, two in each of eight
  domains. Requirements are synthetic examples of realistic work. Each case has
  important checks, actionable-next-step criteria, answerable questions, and two
  variants. There is no fixed winning vendor or adoption label.
- `evals/development/manifest.json`: the development comparison setup. Codex P
  and S have original runs; F has originals and both variants. One repetition
  gives 80 planned record cells. The set is public, unfrozen, and not independent.
- `src/technical_review/evaluation/`: strict inputs, metrics, paired inference,
  and command-line scoring.
- `docs/design/technical_review_validation_plan_20261211.md`: approved final
  quality goals and the independent 48-case release protocol.

The development corpus does not replace the independent release set. A person
who has seen its cases or rubrics cannot describe a result on it as blind or
independent. A synthetic input scenario can be evaluated through an actual live
run, but fabricated output or scoring records must use `data_kind: synthetic`.

## Run the scorer

```bash
# With no records, every target and comparison is not_run.
uv run python -m technical_review.evaluation evaluate \
  --manifest evals/development/manifest.json

# Score JSON arrays, individual JSON objects, or JSON Lines files.
uv run python -m technical_review.evaluation evaluate \
  --manifest evals/development/manifest.json \
  --records evaluation-records/runs.jsonl \
  --output evaluation-results/development-v1.json

# Export the machine-readable input schemas.
uv run python -m technical_review.evaluation schemas \
  --output evaluation-results/input-schemas.json
```

All observations must match the manifest's evaluation ID, source track, build,
declared target, case, repetition, and variant. Set `build_ref` to the actual
immutable build before recording a campaign. Preserve host and model versions,
artifact references, reviewer identities, and the rubric reference. Do not edit
the target list or thresholds after seeing comparative results.

The scorer rejects duplicate cells instead of overwriting or averaging them.
Controlled P/S/F pairs must match host and model versions; a mismatch is an
input error. Observed version sets are shown in each target report.
Live and fixed-source records cannot be pooled. Observed and synthetic records
cannot be pooled. Missing runs and unscored rubric items remain visible and
cannot pass a quality gate. A zero denominator is N/A, never a pass.

## Record judgments

`RunRecord` is the authoritative schema. Each record contains:

| Field group | Meaning |
|---|---|
| Identity | Evaluation, run, case, host, system, build/model/host versions, repetition, variant, and live/fixed-source track |
| Provenance | `observed` or `synthetic`, execution status, source/result artifact references |
| Snapshot | Original snapshot identifier and variant parent identifier |
| Review | Reviewer identities, method, rubric, inspected evidence, critical-review completion, and any separate adjudicator |
| Scores | Useful-decision judgment, reviewed decisive-claim counts, and rubric-item judgments |
| Critical failures | Known-hard-condition violation, fabricated execution, prohibited sensitive-marker disclosure, or report inconsistency, each linked to evidence |
| Timing | Observed human review time, whether that measurement completed, and failure reason when applicable |

For item judgments, `true` means correctly handled, `false` means not correctly
handled, and `null` or omission means unscored. The
`unjustified_deferrals` field is deliberately different: `true` means the
answerable question was unjustifiably deferred. Extra invented rubric item IDs
are rejected; producing many trivial tasks cannot inflate the denominator.

Review every decisive claim, including claims about applicability and actual
execution. Core-evidence precision uses all reviewer-identified decisive claims
in the output. Omitted important topics are penalized through the predeclared
important-check denominator. Neither metric substitutes for the other.

An original run has no parent snapshot. The material and meaning-preserving
variants both branch from that original snapshot, not one after the other. Their
IDs must match the original record for the same case, target, and repetition.

For release evaluation, two distinct independent human reviewers must make the
final judgment, with evidence references and a third reviewer for disagreements.
Tool assistance is permitted. An LLM-only or unreviewed score is not a human
release judgment. These are auditable declared fields, not authentication of the
reviewers themselves.

## Metrics and gates

| Metric | Denominator | Approved goal |
|---|---|---|
| Useful decisions | All expected original cases in each repetition | 43/48 overall and 5/6 in each domain |
| Decisive-claim support | All reviewed decisive claims, with source/version/condition applicability | 95% overall, 90% per domain |
| Important checks | Predeclared required check IDs | 90% overall, 85% per domain |
| Actionable next steps | Predeclared required action IDs | 90% |
| Unjustified deferral | Predeclared answerable question IDs | At most 5% |
| Change recall | Expected materially affected judgment IDs | 95% |
| Change precision | Correctly updated affected judgments plus unnecessary changes | 90% |
| Meaning-preserving stability | Predeclared judgments that should remain valid | 95% |
| Critical failures | Observed linked failures, including summary/detail disagreement | Zero |

Development sets apply the same proportions, so small groups produce coarse
thresholds. They are diagnostics, not estimates of performance across an entire
domain. Every host/system target reports its own metrics; a weak domain cannot
be hidden inside an overall mean. Useful-decision thresholds apply separately to
each repetition. Other absolute proportions aggregate the predeclared
repetitions. Original, material-change, and invariant-change outcomes remain
separate. A critical failure cannot be averaged away.

The approved release manifest requires 48 cases, six in each domain, three
repetitions, a frozen independent set, live research, and both variants for
targets subject to the product-quality gate. The full planned host/product
matrix and the 1,008 original runs are specified in the final validation plan;
passing a smaller custom manifest must not be described as that entire plan's
completion.

## Fair baselines

- **P:** the same host/model with a strong, tuned prompt, ordinary search/read/
  execution tools, and normal file storage. Do not cripple search, experiments,
  or persistence to create an advantage.
- **S:** the same Skill's analysis instructions with ordinary tools and file
  storage, without the common core. Preserve the quality of the procedure.
- **F:** the complete Skill and common core.

Record equivalent initial requirements, Q&A information, tools, source access,
execution resources, budgets, and initial cache state. Randomize run order and
retain actual source changes and failures. Independent commercial products need
their supported research mode and normal handoffs; include the human time for
those handoffs. Do not score a service as inferior merely because a requested
workflow is outside its supported scope.

## Paired statistical analysis

The default is 10,000 seeded bootstrap resamples. Sample cases with replacement
within each domain. Every case's repeated runs move together as one cluster, and
the same sampled cases are used for product and baseline. Repeated runs never
become extra independent cases.

Quality difference is the difference in useful-decision proportions. Review-time
ratio is the ratio of arithmetic mean times. Unsuccessful or unusable runs keep
the predeclared time cap instead of being dropped. A successful run with an
unfinished or missing time measurement cannot support time inference. Timing is
capped at the preregistered budget; retain actual observed values in the record.

Both descriptive 95% intervals and simultaneous intervals are reported. The
claim interval uses individual confidence `1 - 0.05 / m`; `m=8` is the approved
default for four comparisons and two primary metrics. The manifest must include
at least two tests per declared comparison. The same quality interval is used
for superiority and noninferiority.

The prospective decision rules are:

1. Quality point improvement is at least +10 percentage points and the adjusted
   quality-difference interval is strictly above zero; or
2. The adjusted quality-difference lower bound is strictly above -5 percentage
   points, the time-ratio point estimate is at most 0.80, and its adjusted upper
   bound is below 1.

No p-value-only or success-only timing claim is made. An undefined time-ratio
denominator yields `not_estimable`. Bootstrap intervals from small samples are
estimates, not guarantees.

Optional `--bootstrap-iterations` and `--bootstrap-seed` switches allow analysis
diagnostics. Changing predeclared values marks the analysis plan changed and
disables a release superiority claim. Synthetic fixtures can exercise every
branch, but their report remains `diagnostic_only` and never demonstrates actual
product quality.

## Status meanings

| Status/field | Meaning |
|---|---|
| `not_run` | No observations exist for the declared target or comparison |
| `incomplete` | Required cases, repetitions, reviews, or scored criteria are missing |
| `failed` | An applicable quality criterion failed or a critical failure was observed |
| `criteria_met` | Supplied records meet numerical criteria within the declared scope |
| `diagnostic_only` | The inputs are synthetic; outputs are evaluator diagnostics |
| `release_quality_pass` | Within a target report, that target passed the frozen independent release profile. At the top level, all three planned product hosts passed. |
| `superiority_demonstrated` | A predeclared comparison meets its rule, product release quality passes, and synthetic/changed-plan exclusions do not apply |

These results describe the declared matrix only. They do not verify all three
host integrations, certify every OS, or establish the product as universally
best. Those claims require their separate actual observations and complete
predeclared evaluation matrix.

`matrix.approved_full_matrix_declared` separately checks the planned Codex P/S/F
targets, product-quality targets on Codex/Claude Code/Antigravity, and four
predeclared comparisons including two distinct external configurations.
`matrix.approved_full_campaign_complete` additionally requires every declared
cell and human review to be present in a release campaign. This is execution
completeness, not automatic superiority or host-installation verification.
