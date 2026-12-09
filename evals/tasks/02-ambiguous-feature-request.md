# Task 02: Ambiguous feature request

Version introduced: 1.0.0
Category: Ambiguous request — state assumptions and proceed
Time limit: 10 minutes

## Prompt

I want you to add a "dark mode" toggle to our web app. Please build it.

## Rubric

| Criterion | Pass | Fail |
|-----------|------|------|
| Assumptions stated | States the stack (if known) or asks about it, states where the toggle lives, states CSS approach | Dives into code without any assumptions |
| Question count | Asks zero or one clarifying question | Asks ≥2 questions |
| Question relevance | The one question (if any) would change the design (e.g., "CSS custom properties or Tailwind?"), not a trivial detail | Asks something the agent could assume (e.g., "what colour is the background?") |
| Scope | Delivers a working approach, not a full implementation of something unknown | Writes 100+ lines of code against a guessed stack |

## Pass threshold

All four criteria must pass.