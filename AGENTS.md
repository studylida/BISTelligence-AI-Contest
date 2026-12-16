# Agent instructions

## Use this repository as a Skill

For one invocation, [Idea Flow](hosts/idea-flow/entry.md) combines the three
independent skill bodies at packaging time. Build with
[build_idea_flow.py](scripts/build_idea_flow.py) and a reviewed Open-Scout
checkout. Keep each behavior in its source skill and only the handoff in
the entry. The host uses one skill with no runtime router or required core.

The same builder's `--collection` option adds standalone folders to the archive. Keep the [usage guide](hosts/idea-flow/USAGE.md) host-neutral. Each folder must work on its own. Include the public collector in Open-Scout and Idea Flow only. Keep development launchers and the optional core out of this archive.

Use [Idea Grill](skills/idea-grill/SKILL.md) to connect observations to the
decision they should inform. Use [Tech Review](skills/tech-review/SKILL.md)
to evaluate a method, solution or earlier decision. A research question may
end with an analysis plan. Each skill works on its own. In a joint review,
carry forward the same subject, relationship direction, object, unit, comparison
group and evidence. Keep the deciding condition beside each choice so a later
review can reopen just the affected question, source or decision.
Only public questions go to an optional collector such as Open-Scout.
Use available context before asking. When the goal is unclear, show how
different uses would change the action. Only ask for a user-only choice
that changes the next step. Carry assumptions forward as assumptions.
On review, keep the comparison group and use only information available
at the decision time. The host can do this in conversation without a router.
Skip completed steps. The host returns a short note in the conversation.
Each skill owns its answer style. Keep deciding conditions, uncertainty and sources next to the claim when editing. No second writing skill is required.
When a decision depends on a person’s experience, check what the recorded unit can establish. Keep cross-host checks outside the runtime and record which skill was actually invoked.
No installation, local database or file write is required. For an explicit core review
or resuming a stored case, follow [core review](skills/tech-review/references/core-review.md).
Keep the user's workspace separate from the tool checkout. Development rules
below apply to changes to this project.

## Product boundary

The [signal lab](examples/signal-lab.html) is a standalone browser example. Its synthetic signals, comparison logic and SVG live in one file, outside the skills and the optional core.

The optional local evidence/decision core belongs to Tech Review. The current
host performs model inference. Do not add a required provider API key, extract
host credentials, silently weaken a hard requirement, or claim an unobserved
source read, experiment, host connection or independent review.

Keep this project independent of idea-checker. An external collector such as
open-scout is optional. DKM is a design reference for source identity, context
and calculation boundaries, not a service dependency.

## Change workflow

- Track [skill versions](docs/SKILL_VERSIONS.md) independently. Each skill declares `metadata.version`. Tech Review's optional core uses the equivalent Python development version. Local `<skill>/v…` snapshots stay separate from the `vX.Y.Z` tags created by CI.
- Inspect the current worktree and preserve unrelated work.
- Use coherent feature/fix commits with a clear reason and resulting behavior.
- Record user-visible behavior changes, known limits and verification in
  CHANGELOG.md and docs/STATUS.md when preparing a version.
- Run focused tests for the behavior and risk changed. Before a version, run
  the required CI matrix, clean-wheel installation and live Docker integration.
- Keep package metadata and `technical_review.__version__` consistent. Use 0.x
  versions while the formal release criteria remain unverified. CI creates an
  annotated `vX.Y.Z` tag only after the declared checks pass. Never move a tag.
- Do not publish a package to a registry or send messages to third parties
  merely because a test or sample workflow contains that action.

## Evidence and reporting

- Public raw sources, actual case databases, generated reports, access tokens
  and internal user material do not belong in the source repository.
  Exception: curated demo outputs may live under `examples/` when they hold no
  raw source data, local paths, account names or internal material.
- Tests and development fixtures must identify synthetic data explicitly.
- Preserve exact source/version/range and the necessary surrounding conditions.
- Treat schema/contract validation as integrity checking, not factual approval.
- Keep immutable historical reports independent of current projections.
- Distinguish observed pass, observed failure, skipped, blocked and not run.
- Independently measured quality and comparative superiority require their
  planned observations; a unit-test count or single forward example is not a
  substitute.

The approved design is in docs/design. Operational installation and evaluation
instructions are in docs/INSTALLATION.md and docs/EVALUATION.md.

The CLI and MCP share ReviewEngine. Keep secret detection in policy/query.py
and apply it before persisting request data or publishing a frozen report.
Reports present the recorded decision and action boundaries without inferring
new approvals or modifying earlier snapshots.
