---
name: slate-compact
description: Summarizes conversation for context transfer
version: 1.0.0
---

# SLATE Compact Skill
# Modified: 2026-04-10T02:14:00Z | Author: Gemini (Antigravity) | Change: Initial creation

## Activation
Trigger when user says `COMPACT`.

## Behavior
Summarize conversation. Generate 5-7 key bullet points. Ensure easy copy-paste format.

## Required Information
Includes:
- Critical context.
- Major decisions made.
- Key code snippets.
- Current system state.

## Output Format
Use raw markdown block. No conversational filler.

```markdown
### SLATE Context Transfer
- **Context:** [Brief description]
- **State:** [Current status]
- **Decisions:** [List decisions]
- **Snippet:** `[Code here]`
- **Next:** [Pending action]
```
