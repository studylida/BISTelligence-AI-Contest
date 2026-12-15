# Agent instructions

## Use this repository as a Skill

When the user asks to use this repository to review an idea, read
`skills/tech-review/SKILL.md` and perform that review. If the core is not ready,
follow `skills/tech-review/references/bootstrap.md` yourself, using available
permissions and keeping the user's original review workspace. Continue through
the CLI in the current session when MCP tools are not connected. Do not stop at
manual installation instructions, require MCP registration, or turn a usage
request into repository development. The development instructions below apply
when the user actually asks to change this project.

## Product boundary

Tech Review is a portable Skill with a local evidence/decision core. The current
host performs model inference. Do not add a required provider API key, extract
host credentials, silently weaken a hard requirement, or claim an unobserved
source read, experiment, host connection or independent review.

Keep this project independent of idea-checker. An external collector such as
open-scout is optional. DKM is a design reference for source identity, context
and calculation boundaries, not a service dependency.

## Change workflow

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
