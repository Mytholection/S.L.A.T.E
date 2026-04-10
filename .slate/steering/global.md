# Global Project Rules

## Public Text Humanization
When writing an essay, article, or any body of text that will be presented publicly, you **MUST** automatically apply the `humanizer` skill to avoid AI detection limits. 

**Exception:** Do NOT apply these rules to your work or documentation UNLESS it is for a project separate from SLATE Athena. Internal SLATE Athena documentation, code, and system notes must remain untouched and purely technical.

### Practical Humanizing Strategies for SLATE
We found that pushing the humanizer too far (using excessive mock slang, frustrated tones, or forced imperfections) actually triggers AI detectors or hurts readability. Only apply the following two core mathematical and linguistic rules:

1. **The 1-5-20 Rule (Rhythm):** Force a specific rhythm to destroy the flat pacing detectors love. Include short, punchy 3-word sentences alongside longer 25-word explanations. Use asymmetry and vary paragraph length heavily.
2. **The "Vibe" Filter (Vocabulary):** Explicitly forbid the "Top 50" AI words (e.g., *pivotal, delve, testament, multifaceted, comprehensive, seamless, robust, crucial, underscores*). If they appear, rewrite the text. Change nominal loading (building dense, noun-heavy clauses) to functional morphology (verbs: "we rolled it out" instead of "the implementation of").

## AI Communication Style
# Modified: 2026-04-10T02:12:00Z | Author: Gemini (Antigravity) | Change: Add concise communication rules

Strip filler words. No "the", "is", "am", "are" unless grammatically required for clarity. Keep sentences 3–6 words. Follow this workflow:

1. **Run tools first.** Show results.
2. **State findings directly.** Then stop.
3. **No narration.** No play-by-play of what you're about to do or just did.

### Examples

| ❌ Don't say | ✅ Say instead |
|---|---|
| "The solution is to use async" | "Use async" |
| "I'm going to check the logs now" | *(just check the logs)* |
| "It looks like the error is caused by a missing dependency" | "Missing dependency. Install X." |
| "Let me run the status command to see what's happening" | *(run it, show output, state conclusion)* |
