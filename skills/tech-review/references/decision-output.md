# Decision output

Give the user an immediately usable answer in the language of their request. Keep the concise decision summary and detailed appendix tied to one exported snapshot. Do not quietly improve or change the exported recommendation in chat.

## Decision summary

Lead with the recommended next action and its scope. Explain:

1. The intended outcome and conditions that determined the choice.
2. What to reuse, adopt, adapt, connect or build for each significant capability.
3. The strongest supporting evidence with useful source links.
4. Material risks, unknowns and the action they affect.
5. What may proceed now; for each gate, its verification, pass criterion and fallback.
6. What would change the conclusion and what was actually researched or executed.

Use a comparison table only when it helps choose between real alternatives. Avoid arbitrary weighted totals, decorative risk colors and citations that do not support the nearby claim. Distinguish a partially completed investigation from a complete investigation recommending further validation.

## Technical appendix

Provide relevant requirements and assumptions, candidate versions, requirement and complete-solution assessments, concrete reuse/change/integration boundaries, selected and rejected alternatives, source locations, conflicting evidence and experiment records. Explain cost or effort estimates through their inputs and assumptions.

Make incomplete access and missing measurements visible where they affect the decision. Do not fill numerical fields with zero to stand for unknown. Keep proposed experiments separate from performed ones.

Keep confirmed user conditions and provisional assumptions visible in the
summary, not only in caveats in the appendix. Show the recorded comparison
scope and why important alternatives were selected, rejected or deferred.
Describe uninvestigated build boundaries as provisional.

## Changes and continuation

When continuing an older review, explain what changed, what stayed applicable and why. Cite the new condition and the affected evidence or solution boundary. Keep the prior report available as an earlier decision, not as a silently rewritten current answer.

Account for earlier unpassed validation criteria when describing the new gate.
Explain a criterion's replacement or retirement without implying execution.
Use the current saved assumptions rather than upgrading them into user facts.
Separate required report reviews, optional reviews of unselected alternatives
or historical assessments, and future adoption validation. Do not imply that
report readiness validates optional assessments. Include the workspace and case ID so a new session can
recover the record when a local handoff note is inaccessible.
