---
name: claude-setup
use_when: improving how Claude works, writing skills or prompts, or picking a model
reviewed: 2027-01-01
---

# Claude itself: skills, plugins, prompts and models

## Do it this way

1. Keep always-on instructions under one screen. Put details in skills that load only when needed.
2. Give the reason with each rule. Calm wording works better than capitals and MUST.
3. Turn off plugins and connectors nobody uses. Each one takes space in every chat.
4. Keep one source of truth. Two sets of rules that disagree lead to random results.
5. Write a skill's description as what it does plus when to use it. That line decides if it loads.
6. Test a skill on three real tasks, with and without it. Keep it only if it helps.
7. Match the model to the job: a fast one for simple work, a strong one for hard work.

## Right now

- For Opus 5, leave out "double-check your work" reminders. It checks well alone, and they slow it down. ([Claude docs](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices))
- Skill descriptions load in every chat, so a plugin with dozens of skills has a constant cost. ([Claude docs](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices))
- Claude Opus 5.6 and Sonnet 5.6 cost the same as 5.5. ([Anthropic](https://www.anthropic.com/news/claude-opus-5-6))

## Done means

- The next normal task goes better, not just the test.
- Old rules it replaces are gone.
- The owner can undo it.

See also: [[writing]]
