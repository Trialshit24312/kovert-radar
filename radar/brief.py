"""Checks brief/latest.json so a bad edit cannot break the page."""
import glob
import json
import re
import sys

VERDICTS = {"download", "try", "wait", "skip"}
WAYS = {"rising", "steady", "fading"}


def _links(where, links, problems, need=True):
    if need and not links:
        problems.append(f"{where}: needs at least one link")
    for l in links or []:
        if not (isinstance(l, dict) and l.get("label") and str(l.get("url", "")).startswith("https://")):
            problems.append(f"{where}: each link needs a label and an https url")


def check(b):
    p = []
    if not isinstance(b, dict):
        return ["the brief must be an object"]
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", str(b.get("date", ""))):
        p.append("date: use YYYY-MM-DD")
    if not b.get("headline"):
        p.append("headline: missing")
    shape = {"today": ("title", "why"), "picks": ("name", "url", "verdict", "what", "why", "license", "upkeep"),
             "meta": ("job", "pick", "why"), "skills": ("name", "way", "why"), "market": ("title", "why")}
    for part, keys in shape.items():
        rows = b.get(part)
        if not isinstance(rows, list) or not rows:
            p.append(f"{part}: needs a list with at least one item")
            continue
        for i, r in enumerate(rows):
            where = f"{part}[{i}]"
            if not isinstance(r, dict):
                p.append(f"{where}: must be an object")
                continue
            p += [f"{where}: missing {k}" for k in keys if not isinstance(r.get(k), str) or not r[k].strip()]
            _links(where, r.get("links"), p, need=part != "picks")
            if part == "picks":
                if r.get("verdict") not in VERDICTS:
                    p.append(f"{where}: verdict must be one of {sorted(VERDICTS)}")
                if not str(r.get("url", "")).startswith("https://"):
                    p.append(f"{where}: url must be https")
            if part == "skills" and r.get("way") not in WAYS:
                p.append(f"{where}: way must be one of {sorted(WAYS)}")
    for part, keys in {"dates": ("date", "title", "why"), "safety": ("title", "why")}.items():
        for i, r in enumerate(b.get(part) or []):
            p += [f"{part}[{i}]: missing {k}" for k in keys if not isinstance(r.get(k), str) or not r[k].strip()]
            if part == "dates" and not re.fullmatch(r"\d{4}-\d\d-\d\d", str(r.get("date"))):
                p.append(f"dates[{i}]: use YYYY-MM-DD")
            _links(f"{part}[{i}]", r.get("links"), p)
    if isinstance(b.get("today"), list) and len(b["today"]) > 5:
        p.append("today: 5 items at most")
    return p


def load(path):
    """Returns (brief or None, problems)."""
    try:
        with open(path, encoding="utf-8") as f:
            b = json.load(f)
    except (OSError, ValueError) as e:
        return None, [str(e)]
    problems = check(b)
    return (None if problems else b), problems


def best(folder="brief"):
    """The latest brief, or the newest archived one that passes if the latest is broken."""
    latest, problems = load(f"{folder}/latest.json")
    if latest:
        return latest, []
    for path in sorted(glob.glob(f"{folder}/archive/*.json"), reverse=True):
        old, _ = load(path)
        if old:
            return old, problems
    return None, problems


if __name__ == "__main__":
    if sys.argv[1:2] == ["--publish"]:
        found, problems = best()
        for x in problems:
            print(f"::warning::brief/latest.json: {x}")
        if found:
            with open(sys.argv[2], "w", encoding="utf-8") as f:
                json.dump(found, f, ensure_ascii=False)
        sys.exit(0)
    _, problems = load(sys.argv[1] if len(sys.argv) > 1 else "brief/latest.json")
    print("\n".join(problems) or "Brief is good.")
    sys.exit(bool(problems))
