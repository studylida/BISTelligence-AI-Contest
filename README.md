# <img src="docs/assets/idea-flow.svg" alt="" width="34" height="24"> Idea Flow

**Three research skills for Codex and Claude Code.** Start with a rough idea. Decide what to reuse, test, or build.

[Quick start](#quick-start) · [Comparison](examples/with-skills.md) · [Examples](examples/README.md) · [한국어](README.ko.md)

[![Idea Grill narrows a question, Open-Scout explores options, and Tech Review tests a match.](docs/assets/flow.svg)](examples/signal-lab.html)

**Would a slower signal still match?** Download [Signal lab](examples/signal-lab.html) and try it offline.

| Skill | What it does | Example |
|---|---|---|
| [Idea Grill](skills/idea-grill/SKILL.md) | Clarifies your goal | [Detect slowdowns or diagnose them?](examples/with-skills.md#idea-grill) |
| [Open-Scout](examples/with-skills.md#open-scout) | Searches across fields | [Can melody matching find sensor patterns?](examples/analysis-method.md) |
| [Tech Review](skills/tech-review/SKILL.md) | Challenges the evidence | [**0.969 F1** from random guesses?](examples/with-skills.md#tech-review) |

## Quick start

Copy `idea-flow/` from the bundle into your app’s skills folder. Open a new chat. [Build instructions](docs/SKILL_VERSIONS.md#idea-flow)

<details>
<summary><strong>Source only? Start with a single skill</strong></summary>

Copy [idea-grill/](skills/idea-grill/) or [tech-review/](skills/tech-review/) into your app’s skills folder.

| Task | Codex | Claude Code |
|---|---|---|
| Define the research question | `$idea-grill` | `/idea-grill` |
| Find existing solutions (separate repo) | `$open-scout` | `/open-scout` |
| Review a proposal | `$tech-review` | `/tech-review` |

</details>

**Codex** &nbsp; `~/.agents/skills/`

```text
$idea-flow What can our logs tell us?
```

**Claude Code** &nbsp; `~/.claude/skills/`

```text
/idea-flow What can our logs tell us?
```

[From question to decision](examples/event-history.md) (KO) · [Actual replies](examples/web-alert.md) (KO)

<details>
<summary><strong>What you need</strong></summary>

- Run all three skills with one prompt in either app, or use each skill on its own.
- Bring your own sources or use an approved web tool. The optional collector requires Python 3.10+.
- When a condition changes, share the update in the same chat. In a new chat, include the earlier decision and its evidence.
- Automatic selection varies. See [observed behavior](docs/STATUS.md), [earlier comparisons](docs/SKILL_COMPARISON.md) and the [optional local archive](docs/INSTALLATION.md).

</details>

Use public search terms only. The skill instructions cannot block sensitive data automatically.
