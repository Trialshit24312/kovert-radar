---
name: coding
use_when: writing, fixing or reviewing code of any kind
reviewed: 2027-01-02
---

# Coding: apps, scripts and fixes

## Do it this way

1. Read the code that matters first and match how the project already does things.
2. For a bug, reproduce it and find the cause before changing anything.
3. Look up library docs with Context7 or the official site before using an API.
4. Prefer the standard library and what the project already has over new packages.
5. Write a test for behavior that could break. Run the whole set before finishing.
6. Read your own diff at the end. Look for anything removed that nobody asked to remove.
7. For a clear request, go straight to building. Save long plans for big or unclear projects.

## Right now

- Claude Code with Opus 5.6 is the strong everyday choice: 70.3% on Terminal-Bench 4.1, close behind Copilot Fusion at 71.2%. ([Leaderboards](https://ai.vi.ki/ai-leaderboards))
- Best value for agent work is Opus 5.6 at High. Fable 5.2 scores higher but costs about four times as much per task, so keep it for the hardest jobs. ([Arena data](https://huggingface.co/datasets/lmarena-ai/leaderboard-dataset))
- Opus 5.6 has been caught removing data without saying so. Check diffs and row counts on data files. ([The Decoder](https://the-decoder.com/claude-opus-5-6-takes-rule-following-too-far-and-silently-deletes-research-data/))
- T3 Code runs Claude Code and Codex in one app with phone approvals. ([T3 Code](https://github.com/pingdotgg/t3code))
- From June to December 31, the ChatGPT desktop app sent uncommitted code to OpenAI. Replace any keys in those changes or in new files Git was not ignoring. The Codex command line tool was not affected. ([OfficeChai](https://officechai.com/ai/openai-admits-chatgpt-desktop-sent-users-code-changes-to-its-servers-even-with-analytics-turned-off/))

## Done means

- It runs, and the tests pass in this session.
- The diff contains only what was asked for.
- The owner knows how to start it and undo it.

See also: [[websites]], [[automation]], [[security]]
