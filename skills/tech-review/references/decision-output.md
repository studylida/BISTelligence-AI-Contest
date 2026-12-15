# Decision output

Give the user an immediately usable answer in the language of their request. Keep the concise decision summary and detailed appendix tied to one exported snapshot. Do not quietly improve or change the exported recommendation in chat.

## Decision summary

Make the opening answer four questions in order (추천 경로 · 선택 이유 · 직접 만들 부분 · 지금 시작할 일). State today's scope, the evidence that changed the choice, what existing options cover and exactly what remains to implement, even if nothing. Give the first allowed action.

State the verdict for the user's objective separately from each candidate's disposition. In the rationale name the best remaining option and the evidence for advancing or ruling it out. Distinguish adoption, work that can start now, and approval for deployment. A planned task outside both action lists has no start approval. Tie each condition to only the actions it blocks.

Then show confirmed conditions and assumptions, remaining risks and what waits for each gate. Include the check, pass criterion, choices on success and failure, and what was actually researched or executed. Link the decisive sources and explain what could change the conclusion.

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
