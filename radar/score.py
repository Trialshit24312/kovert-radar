"""Turns raw repo facts into a category, a growth rate and a cautious verdict."""
import re
import time

DAY = 86400

CATEGORIES = [
    ("Security", r"security|pentest|vulnerab|red.?team|malware|reverse.engineer"),
    ("Creative", r"\bimages?\b|video|diffusion|text.to.speech|\btts\b|voice.clon|speech|music|\b3d\b|comfyui|animation|blender|\bgames?\b"),
    ("Coding", r"claude.?code|codex|cursor|copilot|coding|code.?(?:gen|review|assist|agent)|\bide\b|developer.tool|vibe.?cod|skills?\b"),
    ("Knowledge", r"\brag\b|retrieval|memory|knowledge|vector|embedding|\bsearch|obsidian|\bocr\b|document"),
    ("Agents", r"agent|\bmcp\b|autonom|workflow|automation|browser.use|orchestrat"),
    ("Models", r"\bllms?\b|inference|local.?ai|gguf|quantiz|fine.?tun|training|transformer|\bgpt|language.model|\bmodels?\b"),
]
BAIT = re.compile(r"\b(crack(?:ed)?|keygen|activator|aimbot|free.?download|unlocked.?premium|account.?generator|wallet.?(?:drainer|finder)|airdrop|jailbreaks?|uncensored|undetect(?:ed|able)|anti.?detect\w*|face.?swap|deepfake|nsfw|nudify|swap.a.person|undress|heretic|abliterat\w*|obliterat\w*)\b|破甲|反检测", re.I)

# Game searches are full of cheats, and those are a common way to spread malware.
CHEATS = re.compile(r"\b(cheats?|hacks?|(?<!anti )exploits?(?! ?proof)|executors?|script.?hubs?|aimbot|wallhack|esp|spoofers?|injectors?|dll|auto.?farm\w*|dupes?|"
                    r"free.?robux|robux.?(?:generator|hack)|bypass\w*|macros?|triggerbot|silent.?aim|solara|synapse|krnl|xeno|keyless|unlockers?|undetected)\b", re.I)


def category(name, description, topics):
    # The project's own name and description say more than its tags do.
    for text in (f"{name} {description or ''}", " ".join(topics or [])):
        for label, pattern in CATEGORIES:
            if re.search(pattern, text, re.I):
                return label
    return "Other"


def is_bait(name, description):
    return bool(BAIT.search(f"{name} {description or ''}"))


def is_cheat(name, description, topics):
    words = re.sub(r"[-_/]", " ", f"{name} {description or ''} {' '.join(topics or [])}")
    return bool(CHEATS.search(words))


def growth(stars, created, points, now=None):
    """Stars per day. points is [[epoch, stars], ...], oldest first."""
    now = now or time.time()
    past = [p for p in points if 20 * 3600 <= now - p[0] <= 8 * DAY]
    if past:
        then, count = past[0]
        days = (now - then) / DAY
        return {"per_day": round((stars - count) / days, 1), "basis": f"measured over {max(1, round(days))}d"}
    age = max((now - created) / DAY, 1)
    if age <= 60:
        return {"per_day": round(stars / age, 1), "basis": "average since launch"}
    return {"per_day": None, "basis": "not enough history yet"}


def verdict(repo, now=None):
    """Rules can say try, wait or skip. Only the brief can say download."""
    now = now or time.time()
    age = (now - repo["created"]) / DAY
    idle = (now - repo["pushed"]) / DAY
    stars, forks = repo["stars"], repo["forks"]
    good, bad = [], []
    call = "try"

    def lower(to):
        nonlocal call
        if ["try", "wait", "skip"].index(to) > ["try", "wait", "skip"].index(call):
            call = to

    if repo["archived"]:
        lower("skip"); bad.append("Archived: the owner has stopped work on it")
    if idle > 180:
        lower("skip"); bad.append(f"No updates in {round(idle)} days")
    elif idle <= 7:
        good.append("Updated this week")
    if age < 14:
        lower("wait"); bad.append(f"Only {max(1, round(age))} days old, so few people have tested it")
    elif age > 180:
        good.append(f"Around for {round(age / 30)} months")
    if not repo["license"]:
        lower("wait"); bad.append("No license, so you have no clear right to use or change it")
    elif repo["license"] == "NOASSERTION":
        bad.append("Custom license: read it before you build on it")
    else:
        good.append(f"{repo['license']} license")
    if stars >= 2000 and forks / stars < 0.025:
        lower("wait"); bad.append("Lots of stars but few forks, which can mean hype")
    if stars >= 2000 and repo.get("has_issues", True) and repo["issues"] < 5:
        lower("wait"); bad.append("Almost no open issues for its size, which is unusual")
    return {"call": call, "good": good, "bad": bad}
