---
name: how
description: "Use for \"how does X work\", code walkthroughs before changing something, and placement / ownership / layering questions (\"where should this live\", \"which package owns this\", \"is this the right layer\"). Explains subsystem architecture, runtime flow, onboarding mental models. Use why for motivation."
disable-model-invocation: true
---

# How

Explore the codebase to answer "how does X work?" questions.

If the scope is ambiguous, state your interpretation and explore. The user can redirect.

## 1. Explain

Spawn one read-only general-purpose subagent that explores and explains in one pass:
- **Cursor**: `Task` with `subagent_type: generalPurpose` and `readonly: true`.
- **Claude Code**: `Agent` with `subagent_type: "Explore"` (the read-only type; it keeps `Bash`, so the brief says "do not edit files", and check `git status` afterward).
- **OpenCode**: `task` with `subagent_type: "general"`.
- **Codex**: `spawn_agent`, then `wait_agent` for the result (requires multi-agent support).
- **dsh**: `subagent` with `description` (3-5 words) and `prompt` (the brief). There is no `subagent_type` and no `readonly`; pick a child preset whose tools exclude edits. The child answers later as a completion notice, not as the tool result.
- **Pi**: with the subagent extension, `subagent({ agent: "scout", task: <brief> })`; read-only comes from the agent's `tools` list.
Give it the user's question and this brief:

> You are writing an architectural explanation for a senior engineer. Explore the codebase and write an explanation that a senior engineer unfamiliar with this area could read and walk away with a solid mental model. They should understand the architecture well enough to start working in it confidently. You have read-only access to the codebase.

## 2. Present

Present the subagent's output. Light edits for clarity or context from the conversation are fine. Do not substantially rewrite it.
