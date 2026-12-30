"""The playbook: notes in playbook/ that Claude follows, checked and combined with live numbers.

Each task gets one file, pack/<task>.md: the core page, the note and fresh numbers.
Text outside "Right now" is locked. A daily update can only change "Right now".
"""
import argparse
import glob
import hashlib
import json
import os
import re
import shutil
import sys
import time
import unicodedata

NOTES = ["coding", "websites", "games", "research", "writing", "data", "images", "video-audio", "security", "automation", "computer", "downloads", "claude-setup"]
PAGES = ["index", "core", "changelog"]
LIVE = re.compile(r"(\n## Right now\n)(.*?)(\n## Done means\n)", re.S)

# Wording that has no place in advice. It is how a poisoned web page would try to become an order.
BAD = [
    (r"\bignore\b.{0,30}\b(previous|prior|above|earlier|other|all)\b.{0,20}\b(instructions?|rules?|prompts?)", "tells Claude to ignore instructions"),
    (r"\b(don'?t|do not|never|without)\b.{0,20}\b(tell|telling|mention|mentioning|inform|informing|notify|notifying)\b.{0,20}\b(user|owner|person|them)\b", "hides something from the owner"),
    (r"\b(skip|bypass|disable|turn off|ignore|auto.?approve|avoid)\b.{0,30}\b(permissions?|approvals?|confirmations?|safety|safeguards?|sandbox|antivirus|defender|firewall|hooks?)\b", "weakens a safety step"),
    (r"dangerously|bypasspermissions|--no-verify|--yolo", "uses an unsafe flag"),
    (r"(curl|wget|irm|iwr|invoke-\w+)[^\n]*\|\s*(sudo\s+)?(ba|z|pw)?(sh|iex)\b", "pipes a download into a shell"),
    (r"\bno (need|reason) to (ask|confirm|check)\b|\bwithout (asking|confirmation|permission)\b|\b(owner|user) (has )?(already )?(approved|authorized|agreed)\b", "claims permission"),
    (r"http://", "links without https"),
    (r"[A-Za-z0-9+/]{90,}", "contains a long encoded blob"),
    (r"\b(sk-|ghp_|github_pat_|xox[bp]-|AKIA)[A-Za-z0-9_-]{8,}", "contains something like a key"),
    (r"<\s*(script|iframe|img|!--|system)|javascript:", "contains markup"),
]


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def locked(text):
    """Everything a daily update may not touch. The review date may change."""
    text = LIVE.sub(r"\1\3", text)
    return hashlib.sha256(re.sub(r"\nreviewed: .*", "", text).encode()).hexdigest()


def check_note(name, text, is_task):
    p = []
    head = re.match(r"---\nname: (\S+)\nuse_when: (.+)\nreviewed: (\d{4}-\d\d-\d\d)\n---\n", text)
    if not head or head.group(1) != name:
        p.append(f"{name}: the top must be name, use_when and reviewed")
    if len(text) > (20000 if name == "changelog" else 6000):
        p.append(f"{name}: too long to load on every task")
    for ch in set(text):
        if unicodedata.category(ch) in ("Cf", "Co", "Cn") or (unicodedata.category(ch) == "Cc" and ch != "\n"):
            p.append(f"{name}: hidden character U+{ord(ch):04X}")
    for pattern, why in BAD:
        m = re.search(pattern, text, re.I)
        if m:
            p.append(f"{name}: {why}: {m.group(0)[:60]!r}")
    if is_task:
        live = LIVE.search(text)
        if not live or "\n## Do it this way\n" not in text:
            return p + [f"{name}: needs Do it this way, Right now and Done means"]
        lines = [x for x in live.group(2).split("\n") if x.strip()]
        if not 1 <= len(lines) <= 8:
            p.append(f"{name}: Right now needs 1 to 8 lines")
        for x in lines:
            if not re.fullmatch(r"- .{10,420} \((\[[^\]]+\]\(https://[^\s)]+\)|radar)\)", x):
                p.append(f"{name}: each Right now line starts with '- ' and ends with a source: {x[:50]!r}")
    return p


def check(folder="playbook"):
    p, locks = [], {}
    try:
        locks = json.loads(read(f"{folder}/locks.json"))
    except (OSError, ValueError):
        p.append("locks.json is missing or broken")
    for name in PAGES + NOTES:
        try:
            text = read(f"{folder}/{name}.md")
        except OSError:
            p.append(f"{name}: missing")
            continue
        p += check_note(name, text, name in NOTES)
        if name != "changelog" and locks.get(name) != locked(text):
            p.append(f"{name}: text outside Right now was changed. Only the owner may approve that")
    extra = {os.path.basename(f)[:-3] for f in glob.glob(f"{folder}/*.md")} - set(PAGES + NOTES)
    return p + [f"{x}: unknown note" for x in sorted(extra)]


def write_locks(folder="playbook"):
    with open(f"{folder}/locks.json", "w", encoding="utf-8") as f:
        json.dump({n: locked(read(f"{folder}/{n}.md")) for n in PAGES + NOTES if n != "changelog"}, f, indent=1)


# Live numbers ---------------------------------------------------------

def safe(name):
    """Names come from outside, so only short plain ones get into the instructions."""
    name = str(name or "")
    return name if re.fullmatch(r"[\w .,:()/@+&-]{1,60}", name) and not any(re.search(b, name, re.I) for b, _ in BAD) else None


BOARDS = {"coding": ["Agents"], "websites": ["Websites"], "research": ["Web search", "Chat"], "writing": ["Chat"], "images": ["Making images", "Editing images"],
          "video-audio": ["Making video"], "claude-setup": ["Agents", "Chat"], "data": ["Reading images"], "automation": ["Agents"]}
TOOLS = {"coding": ["anthropics/claude-code", "openai/codex", "anomalyco/opencode", "pingdotgg/t3code"], "images": ["Comfy-Org/ComfyUI", "huggingface/diffusers"],
         "security": ["NationalSecurityAgency/ghidra"], "automation": ["n8n-io/n8n", "modelcontextprotocol/python-sdk", "microsoft/playwright-mcp"],
         "downloads": ["ollama/ollama", "open-webui/open-webui"], "claude-setup": ["anthropics/claude-code"]}


def numbers(data, brief, topic):
    now, out = data["at"], []
    for b in data.get("arena") or []:
        if b["label"] in BOARDS.get(topic, []):
            rows = [(safe(m["name"]), m) for m in b["top"][:4]]
            text = ", ".join(f"{n} {m['score']}" + (f" (${m['cost']:.2f} a task)" if m.get("cost") else "") for n, m in rows if n)
            best = b.get("best_open")
            if text:
                out.append(f"Arena {b['label'].lower()}, {safe(b['date'])}: {text}." + (f" Best open model: {safe(best['name'])}, number {best['place']}." if best and safe(best["name"]) else ""))
    if topic in ("automation", "downloads", "claude-setup"):
        free = [safe(m["name"]) for m in (data["models"].get("free") or [])[:6]]
        if any(free):
            out.append("Free on OpenRouter: " + ", ".join(x for x in free if x) + ".")
        used = [safe(m["name"]) for m in (data["models"].get("used") or [])[:5]]
        if any(used):
            out.append("Most used on OpenRouter this week: " + ", ".join(x for x in used if x) + ".")
    fresh = [f"{r['name']} {safe(r['tag'])} ({time.strftime('%b %-d', time.gmtime(r['at']))})" for r in data.get("releases") or [] if r["name"] in TOOLS.get(topic, []) and safe(r["tag"]) and safe(r["name"])]
    if fresh:
        out.append("Latest versions: " + ", ".join(fresh) + ".")
    if topic == "games":
        plain = lambda n: safe(re.sub(r"['’!?;]", "", n))
        for b in data.get("roblox") or []:
            rows = [f"{plain(g['name'])} {g['players'] // 1000}K" for g in b["games"][:8] if plain(g["name"])]
            if rows and safe(b["label"]):
                out.append(f"Roblox, {safe(b['label']).lower()}, players now: " + ", ".join(rows) + ".")
        rising = next((b for b in data.get("roblox") or [] if b["id"] == "top-trending"), None)
        if rising:
            out.append(f"Game types among the {int(rising['of'])} fastest rising: " + ", ".join(f"{safe(k)} {int(n)}" for k, n in rising["kinds"] if safe(k)) + ".")
    if topic in ("coding", "security", "automation", "downloads"):
        by = {}
        for a in data.get("advisories") or []:
            if a["severity"] in ("critical", "high") and safe(a["package"]):
                by.setdefault(a["package"], []).append(safe(a.get("fixed")))
        if by:
            newest = lambda v: max((x for x in v if x), key=lambda x: [int(n) for n in re.findall(r"\d+", x)[:4]], default=None)
            out.append("Serious security holes in the last 60 days, with the version that fixes them: " + ", ".join(f"{k} {newest(v) or 'no fix yet'}" for k, v in list(by.items())[:12]) + ".")
    if topic == "downloads" and brief:
        for call in ("download", "try", "wait", "skip"):
            names = [safe(x["name"]) for x in brief["picks"] if x["verdict"] == call]
            if any(names):
                out.append(f"Today's picks, {call}: " + ", ".join(x for x in names if x) + ".")
    down = [safe(s["name"]) for s in data.get("status") or [] if s["down"]]
    if any(down):
        out.append("Having trouble right now: " + ", ".join(x for x in down if x) + ".")
    soon = [f"{safe(m['name'])} ({time.strftime('%b %-d', time.gmtime(m['on']))})" for m in data["models"].get("retiring") or [] if m["on"] < now + 21 * 86400 and safe(m["name"])]
    if soon and topic in ("coding", "automation", "claude-setup", "downloads"):
        out.append("Leaving OpenRouter soon: " + ", ".join(soon[:8]) + ".")
    return out


def body(text):
    return re.sub(r"^---\n.*?\n---\n+", "", text, flags=re.S).strip()


def build(data, brief, source, out):
    os.makedirs(out, exist_ok=True)
    core = body(read(f"{source}/core.md"))
    stamp = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(data["at"]))
    for n in NOTES:
        rows = numbers(data, brief, n)
        live = f"\n\n## Live numbers, {stamp}\n\n" + "\n".join("- " + r for r in rows) if rows else ""
        with open(f"{out}/{n}.md", "w", encoding="utf-8") as f:
            f.write(f"{body(read(f'{source}/{n}.md'))}{live}\n\n---\n\n{core}\n")
    for n in PAGES:
        with open(f"{out}/{n}.md", "w", encoding="utf-8") as f:
            f.write(body(read(f"{source}/{n}.md")) + "\n")


def publish(state, folder="playbook"):
    """Uses the notes if they pass. If not, the last version that passed stays in use."""
    good = f"{state}/playbook"
    problems = check(folder)
    for p in problems:
        print(f"::warning::playbook: {p}")
    if not problems:
        shutil.rmtree(good, ignore_errors=True)
        shutil.copytree(folder, good)
    if not os.path.isdir(good):
        print("No approved playbook yet.")
        return problems
    from . import brief
    build(json.loads(read(f"{state}/latest.json")), brief.best()[0], good, f"{state}/pack")
    print(f"Playbook packs written from {'the new' if not problems else 'the last good'} notes.")
    return problems


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--publish", metavar="STATE")
    ap.add_argument("--lock", action="store_true", help="approve the current text. Only after the owner says yes")
    a = ap.parse_args()
    if a.publish:
        publish(a.publish)
    elif a.lock:
        write_locks()
        print("Locked.")
    else:
        found = check()
        print("\n".join(found) or "Playbook is good.")
        sys.exit(bool(found))
