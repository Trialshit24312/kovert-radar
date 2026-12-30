# Keeping the playbook current

The notes in `playbook/` tell Claude how to do each kind of task. The `kovert-playbook` skill reads one of them, already combined with the core page and live numbers, from the `data` branch: `pack/<task>.md`.

## How it stays fresh

| What | How often | Who |
|---|---|---|
| Live numbers: leaderboards, versions, security holes, outages, free and retiring models | every hour | the collector |
| "Right now" in each task note | daily, when something changed | the daily Claude run |
| Everything else: the core page, the method, "Done means" | when the owner says yes | the owner |

## Daily update

After the brief is done:

1. Read the notes and today's data. For each note ask: would following this today give a worse result than following something newer? Change a "Right now" line only if yes.
2. Each line is one plain sentence or two: what to use or avoid, why, and a source link. End it with `([Name](https://...))`, or `(radar)` if it comes from the radar's own data. 8 lines at most, so drop the weakest when adding.
3. Something becomes the recommended choice only with evidence from someone other than its maker. Keep Claude products to the same bar as everyone else's.
4. Update `reviewed:` in the notes you checked, and add what changed and why to the top of `changelog.md`. If nothing changed, add nothing.
5. Run `python3 -m radar.playbook`. It must say "Playbook is good." Commit with the brief.
6. If the method itself should change, don't edit it. Put the idea in the message to the owner as one plain sentence.

Never run `--lock` in a scheduled run. It approves new method text, which only the owner may do.

## Why the checks are strict

These notes steer an AI that can act, so a poisoned web page must not be able to write into them. The checker blocks wording that hides things from the owner, claims permission, weakens safety steps, pipes downloads into a shell, or carries hidden characters. It is a filter, not a guarantee, so the notes also never count as permission. If a check fails, the last version that passed stays in use.
