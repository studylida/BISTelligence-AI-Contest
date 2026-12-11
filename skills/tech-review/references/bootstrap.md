# Prepare the core and continue the review

Use this reference when the user supplies the repository URL or a copied Skill
and the `tr_` tools are not yet available. Execute the preparation with your
existing tools; the user should supply the idea and relevant conditions, not
internal JSON or installation commands. Do not install a second model client or
request a provider API key.

## Choose the workspace and executable

1. Keep the user's current project/task directory as an absolute
   `REVIEW_WORKSPACE`, unless they specified another location. Preserve this
   choice when changing directories to obtain the tool. Case state belongs in
   that workspace, not accidentally in the downloaded source checkout.
2. If MCP already exposes `tr_runtime`, use it. Otherwise check an existing
   `tech-review` executable with `version` and `runtime --workspace ...`.
   Record the observed version. This Skill's readiness and continuity guidance
   needs core 0.2.0 or newer. If an older installation is present, prepare the
   matching requested checkout in isolation; preserve the existing installation.
3. If no usable core exists, find the complete repository checkout accompanying
   this Skill: its root contains `pyproject.toml` with project name
   `tech-review-skill`, `uv.lock`, and `src/technical_review`. A Skill copied into
   a host's skills directory may contain only this guide and references; obtain
   the full repository in that case.

## Obtain the matching source when needed

Use an agent-owned writable tool/cache directory, separate from the review
workspace and other source checkouts. For this Skill's release, fetch the fixed
tag `v0.2.0` from the repository explicitly selected by the user:

```text
git clone --depth 1 --branch v0.2.0 https://github.com/studylida/BISTelligence-AI-Contest.git <absolute-core-directory>
```

Run commands as argument arrays or safely quote every substituted path. Use a
new directory or reuse a previously verified matching checkout. Do not reset,
clean, overwrite, or pull unrelated user work. When the user explicitly supplied
a full checkout or different revision, use that requested source and record its
actual revision instead of silently changing it. An approved repository/archive
download tool can supply the same complete tag if Git is unavailable; preserve
the lockfile and source layout.

If the pinned tag cannot be obtained, report that source-access failure. Do not
silently substitute moving `main` or another version for the pinned download.

## Prepare a local environment

Use an available `uv` executable. The command below creates/updates the core's
isolated project environment from `uv.lock`; `--locked` refuses metadata/lock
disagreement and `--no-dev` avoids installing development tools. Python 3.12 is
the tested runtime. uv may obtain that interpreter when permitted and needed.

```text
uv run --project <absolute-core-directory> --locked --no-dev --python 3.12 tech-review runtime --workspace <absolute-review-workspace>
```

If uv is absent but a usable Python exists, create a small virtual environment
in the agent-owned tool directory with `python -m venv <bootstrap-directory>`.
Use that environment's Python (`bin/python` on POSIX,
`Scripts/python.exe` on Windows) to run `-m pip install uv==0.13.13`. Then replace
the `uv` prefix above with `<bootstrap-python> -m uv`. This does not require
changing the user's global Python packages, PATH, or shell profile. A host that
already manages isolated dependencies can use its supported equivalent while
preserving the locked environment.

Do not assume the active shell's virtual environment is the core environment.
Do not remove `--locked` to make a failed resolution appear successful. If
Python/uv acquisition, package downloads, process execution or workspace writes
are blocked, report the exact observed blocker and the smallest required action.
Use normal host authorization if required; never bypass it. A text-only review
while blocked must be described as preliminary, without claiming durable core
records, version checks or immutable reports.

Check CLI execution and MCP access separately. If one route fails but an already
available authorized route reaches the same workspace, use that route and state
what worked. A failed host process cannot be repaired by changing its access
controls or copying credentials. If neither route works, retain the observed
blocker instead of asking a surrounding implementer to manufacture completion.

## Start work immediately through the CLI

After a successful runtime response, retain the same executable prefix and
explicit workspace for subsequent operations:

```text
uv run --project <absolute-core-directory> --locked --no-dev --python 3.12 tech-review schema tr_case_create
uv run --project <absolute-core-directory> --locked --no-dev --python 3.12 tech-review call tr_case_create --workspace <absolute-review-workspace> --input <absolute-request-json>
```

Construct the request from the returned schema and the user's actual idea. Keep
UTF-8 request files in the review workspace's `.tech-review` directory, which the
runtime call creates, and use absolute input paths. Do not put user material in
the tool source checkout. Continue the Skill's requirements, evidence, decision
and report workflow. Creating a case or returning runtime information alone is
not a completed review. For a previous case, call `tr_case_resume` instead of
creating a duplicate. Read `references/tool-use.md` from the Skill root for
operation details.

## Optional persistent host registration

If the user asks to install the Skill for repeated use, invoke the core's
`install codex`, `install claude-code`, or `install antigravity` operation using
the same command prefix and review workspace. Identify the actual host rather
than guessing. Keep the source/environment at a stable location because the
registration records its executable. Complete the current review through the
CLI even if a new MCP entry has not appeared in the current tool list. Report
configuration creation separately from an observed host connection.
