---
name: automation
use_when: making something run by itself, a bot, an agent, or a connection between apps
reviewed: 2027-01-02
---

# Automation: bots, agents, scheduled jobs and MCP

## Do it this way

1. Start with the smallest version that saves time today.
2. Use plain code for steps with one right answer. Use AI only where judgment is needed.
3. Run free jobs on GitHub Actions in a public repo, or as a Claude scheduled task. Keep the PC out of it.
4. Give each bot only the access it needs, and keep its keys in the host's secret store.
5. Handle failure: retry gently, keep the last good result and tell the owner when something breaks.
6. Run MCP servers in stdio mode on the same machine. Never expose one to the network without a login.
7. Put a limit on spending, messages and run time.

## Right now

- GitHub's free timers can run hours late, so don't use them for anything exact. ([GitHub discussion](https://github.com/orgs/community/discussions/201738))
- Codex can now work on one job for over a day, with no set spending limit per run. Set your own. ([The New Stack](https://thenewstack.io/openai-gpt-6-3-astra))
- Do not build on Gemini 3.6 or 3.7 Flash, which leave OpenRouter on January 28. Gemini 3.8 Flash doubled in price too, so the newer Gemini Helium now costs less. (radar)
- Pin outside GitHub Actions to a full commit hash, not a tag like v3. On January 1 changed tags made ProjectDiscovery's actions print secrets into job logs. ([StepSecurity](https://www.stepsecurity.io/blog/projectdiscovery-ci-credential-exposure-ongoing))

## Done means

- It ran by itself at least once, and you saw the result.
- A failure was tested and the owner would hear about it.
- It is clear how to turn it off.

See also: [[coding]], [[security]]
