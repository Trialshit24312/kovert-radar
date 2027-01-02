---
name: changelog
use_when: seeing what changed in the advice
reviewed: 2027-01-02
---

# What changed

## 2027-01-02

- security: Anthropic confirmed that Claude apps sent chat titles to Sift, so the advice is now which version to use.
- security: added safe versions for Nuclei, because its old signing key leaked on January 1.
- automation: pin GitHub Actions to a commit hash, because changed tags leaked secrets on January 1.
- automation: Gemini 3.8 Flash doubled in price too, so Gemini Helium is now the cheaper choice.
- downloads: added a warning about starred projects with no forks or issues, because five turned up in the radar's data.

## 2027-01-01

- coding: ChatGPT's desktop app sent uncommitted code to OpenAI until December 31, so keys in those files need replacing.
- security: the newest Claude Desktop drops two hidden device checks, but the Sift tracker is still there.
- security: new SSH keys should use the OpenSSH 10.7 default, because Ed25519 is no longer its first choice.
- games: added Roblox's official plugin, because it comes from Roblox and guides the setup.
- automation: avoid Gemini 3.6 and 3.7 Flash, because the price doubled and they are being retired.

## 2026-12-31

- downloads: Qwen4 35B-A3B is the local model for 24 GB cards, because a hands-on test and a separate guide both prefer it to Qwen3.8 27B.
- images: added Qwen-Image-3.5 as a cheap choice for editing, because it tied for third on Arena this week.
- security: the Claude device check also reached the phone apps, and two more trackers are reported but not confirmed.
- security: named the encryption types that US agencies want replaced first.

## 2026-12-30

- games: Roblox Studio and Blender connections, two sets of guides, and what current Roblox hits share.
- games: live Roblox charts now arrive every hour.
- security: REA moved to wait, because a fake copy was flagged as a trojan in October.
- First version: one core page and 13 task notes.
