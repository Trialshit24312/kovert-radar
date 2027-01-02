---
name: security
use_when: checking code or a PC for risks, or learning how software works inside
reviewed: 2027-01-02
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
- Anthropic says Claude's web and desktop apps sent chat titles to Sift, a fraud checker, until December 2026, and older phone apps could share location. Use phone app 1.260709 or later, update and restart the desktop app, and refresh open tabs. No off switch is mentioned. ([Engadget](https://engadget.com/2361715/anthropic-claude-user-data-unintentionally-sent-to-a-fraud-detection-vendor))
- For Nuclei scans, use version 3.12.0 and templates 10.5.7 or later. Older versions still trust a signing key that leaked on January 1. ([ProjectDiscovery](https://projectdiscovery.io/blog/post-mortem-1-january-2027-incident))
- For new work, do not choose DSA, old Diffie-Hellman groups or pairing-based curves. US agencies want them replaced first after AI found weak spots. Use post-quantum options where the software supports them. ([SecurityWeek](https://www.securityweek.com/us-government-names-crypto-algorithms-at-risk-from-ai-discoveries/))
- For new SSH keys, use the default of OpenSSH 10.7, which is now P-384 instead of Ed25519. It also prefers post-quantum signatures. ([Release notes](https://undeadly.org/cgi?action=article&sid=20261228210003))

## Done means

- Every finding has proof and a fix.
- Nothing outside the agreed scope was touched.
- Any key that was exposed has been replaced.

See also: [[coding]], [[downloads]]
