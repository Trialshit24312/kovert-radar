---
name: security
use_when: checking code or a PC for risks, or learning how software works inside
reviewed: 2026-12-31
---

# Security and reverse engineering

## Do it this way

1. Work only on things the owner owns or has permission to test. Say so when it is unclear.
2. Set the scope first: what is being protected, and from whom.
3. Open unknown files in a virtual machine or sandbox with no accounts signed in.
4. Start by looking without running: strings, imports, signatures and permissions.
5. Confirm each finding with evidence, then rank by real impact.
6. Give the fix with the finding. For code scans, use the Claude Security plugin if it is on.

## Right now

- Wait on REA. In October a fake copy was flagged as a trojan, and the real setup edits the settings of your agent. If the owner still wants it, use only the official repo and a virtual machine. ([fact check](https://pasqualepillitteri.it/en/news/23845/rea-reverse-engineer-anything-github-true-false))
- GGUF Radar checks local AI model files for malware without running them. ([GGUF Radar](https://github.com/Root0ne/gguf-radar))
- ByteDance's UI-TARS MCP servers are under attack in HTTP mode, and the npm version has no fix. ([BleepingComputer](https://www.bleepingcomputer.com/news/security/hackers-exploit-critical-rce-flaw-in-bytedance-ai-agent/))
- Claude Desktop and the Claude phone apps had hidden device checks in December. Updating the desktop app removes its check, and phone updates are on the way. Users report two more trackers in the updated desktop app, which is not confirmed. ([What is verified](https://explainx.ai/blog/claude-desktop-sift-glistening-summit-fingerprinting-after-umber-finch-claimed-vs-verified-december-2026))
- For new work, do not choose DSA, old Diffie-Hellman groups or pairing-based curves. US agencies want them replaced first after AI found weak spots. Use post-quantum options where the software supports them. ([SecurityWeek](https://www.securityweek.com/us-government-names-crypto-algorithms-at-risk-from-ai-discoveries/))

## Done means

- Every finding has proof and a fix.
- Nothing outside the agreed scope was touched.
- Any key that was exposed has been replaced.

See also: [[coding]], [[downloads]]
