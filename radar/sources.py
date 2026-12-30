"""One parser per source, plus the fetchers that feed them. Parsers are pure, so tests run offline."""
import html
import re
import time
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

from . import net, score

DAY = 86400
AI_TITLE = re.compile(
    r"\b(ai|a\.i\.|agi|llms?|gpt|chatgpt|openai|anthropic|claude|gemini|gemma|llama|mistral|deepseek|qwen|kimi|grok|xai|codex|copilot|"
    r"hugging ?face|ollama|vllm|mcp|agentic|agents?|diffusion|transformers?|rag|fine-?tun\w*|inference|neural|machine learning|nvidia|"
    r"language models?|open.weights?|prompt injection|vibe.?cod\w*)\b", re.I)


def iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def epoch(text):
    d = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp()


def clean(text, limit=220):
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(text or ""))).strip()
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "…"


def https(url):
    return url if isinstance(url, str) and url.startswith("https://") else None


# GitHub ---------------------------------------------------------------

def parse_repo(r):
    return {
        "name": r["full_name"], "url": r["html_url"], "about": clean(r.get("description")),
        "stars": r["stargazers_count"], "forks": r["forks_count"], "issues": r["open_issues_count"],
        "has_issues": r.get("has_issues", True), "language": r.get("language"),
        "license": (r.get("license") or {}).get("spdx_id"), "archived": bool(r.get("archived")),
        "created": epoch(r["created_at"]), "pushed": epoch(r["pushed_at"]),
        "category": score.category(r["full_name"], r.get("description"), r.get("topics")),
    }


def fetch_repos(cfg, now, pause=2.2):
    day = lambda n: iso(now - n * DAY)[:10]
    queries = []
    for t in cfg["topics"]:
        queries.append((f"topic:{t} created:>{day(30)} stars:>50", 30))
        queries.append((f"topic:{t} created:{day(150)}..{day(30)} stars:>1000 pushed:>{day(30)}", 20))
    for t in cfg["topics"][:6]:
        queries.append((f"topic:{t} stars:>8000 pushed:>{day(14)}", 50))
    found, failed = {}, 0
    for q, n in queries:
        url = "https://api.github.com/search/repositories?" + urllib.parse.urlencode(
            {"q": q, "sort": "stars", "order": "desc", "per_page": n})
        try:
            items = net.get_json(url).get("items", [])
        except Exception:
            failed += 1
            if failed > len(queries) // 3:
                raise
            items = []
        for r in items:
            if not score.is_bait(r["full_name"], r.get("description")):
                found[r["full_name"]] = parse_repo(r)
        time.sleep(pause)
    if not found:
        raise RuntimeError("GitHub returned no repos")
    return list(found.values())


def fetch_releases(cfg, now):
    out, last_error = [], None
    for name in cfg["watch_releases"]:
        try:
            r = net.get_json(f"https://api.github.com/repos/{name}/releases/latest", tries=2)
            out.append({"name": name, "tag": r["tag_name"], "url": r["html_url"], "at": epoch(r["published_at"])})
        except Exception as e:
            last_error = e
    if not out:
        raise last_error or RuntimeError("no releases")
    return sorted(out, key=lambda r: -r["at"])


# Models ---------------------------------------------------------------

def parse_openrouter(doc):
    out = []
    for m in doc["data"]:
        if m["id"].startswith("~") or ":" in m["id"]:
            continue
        try:
            inp, outp = float(m["pricing"]["prompt"]) * 1e6, float(m["pricing"]["completion"]) * 1e6
        except (KeyError, TypeError, ValueError):
            continue
        if inp < 0 or outp < 0:
            continue
        out.append({"id": m["id"], "name": m.get("name") or m["id"], "url": "https://openrouter.ai/" + m["id"],
                    "at": m.get("created") or 0, "context": m.get("context_length") or 0,
                    "in": round(inp, 4), "out": round(outp, 4),
                    "sees": [x for x in (m.get("architecture") or {}).get("input_modalities", []) if x != "text"]})
    if not out:
        raise RuntimeError("no models in the price list")
    return sorted(out, key=lambda m: -m["at"])


def fetch_openrouter(cfg, now):
    return parse_openrouter(net.get_json("https://openrouter.ai/api/v1/models"))


def parse_hf(items):
    out = []
    for m in items:
        lic = next((t[8:] for t in m.get("tags", []) if t.startswith("license:")), None)
        out.append({"name": m["id"], "url": "https://huggingface.co/" + m["id"], "likes": m.get("likes", 0),
                    "downloads": m.get("downloads", 0), "job": (m.get("pipeline_tag") or "").replace("-", " "),
                    "license": lic, "trend": m.get("trendingScore", 0), "at": epoch(m["createdAt"])})
    if not out:
        raise RuntimeError("no trending models")
    return out


def fetch_hf(cfg, now):
    return parse_hf(net.get_json("https://huggingface.co/api/models?sort=trendingScore&direction=-1&limit=25"))


def parse_papers(items):
    rows = []
    for it in items:
        p = it.get("paper") or {}
        if p.get("id") and p.get("title"):
            rows.append({"title": clean(p["title"], 160), "url": "https://huggingface.co/papers/" + p["id"], "votes": p.get("upvotes", 0)})
    return sorted(rows, key=lambda p: -p["votes"])[:12]


def fetch_papers(cfg, now):
    return parse_papers(net.get_json("https://huggingface.co/api/daily_papers?limit=50"))


# News -----------------------------------------------------------------

def parse_hn(doc):
    out = []
    for h in doc["hits"]:
        if AI_TITLE.search(h.get("title") or ""):
            talk = "https://news.ycombinator.com/item?id=" + str(h["objectID"])
            out.append({"title": clean(h["title"], 160), "url": https(h.get("url")) or talk, "talk": talk,
                        "points": h.get("points") or 0, "comments": h.get("num_comments") or 0,
                        "from": "Hacker News", "at": h["created_at_i"]})
    return sorted(out, key=lambda h: -h["points"])


def fetch_hn(cfg, now):
    f = urllib.parse.quote(f"created_at_i>{int(now - 2.5 * DAY)},points>40")
    return parse_hn(net.get_json(f"https://hn.algolia.com/api/v1/search_by_date?tags=story&numericFilters={f}&hitsPerPage=300"))[:40]


def parse_feed(name, raw):
    if b"<!ENTITY" in raw[:4000]:
        raise ValueError("feed uses entities")
    out = []
    for node in ET.fromstring(raw).iter():
        if node.tag.rsplit("}", 1)[-1] not in ("item", "entry"):
            continue
        f = {"title": "", "url": None, "when": None}
        for c in node:
            tag = c.tag.rsplit("}", 1)[-1]
            if tag == "title":
                f["title"] = "".join(c.itertext())
            elif tag == "link" and (c.get("rel") in (None, "alternate")):
                f["url"] = f["url"] or https((c.get("href") or c.text or "").strip())
            elif tag in ("pubDate", "published", "updated", "date") and c.text and (not f["when"] or tag != "updated"):
                f["when"] = c.text.strip()
        try:
            at = epoch(f["when"])
        except (TypeError, ValueError, AttributeError):
            try:
                at = parsedate_to_datetime(f["when"]).timestamp()
            except (TypeError, ValueError):
                continue
        if f["title"] and f["url"]:
            out.append({"title": clean(f["title"], 160), "url": f["url"], "from": name, "at": at})
    return out


def fetch_news(cfg, now):
    out, last_error = [], None
    for feed in cfg["feeds"]:
        try:
            rows = parse_feed(feed["name"], net.get(feed["url"], tries=2))
            if feed["name"] == "Simon Willison":
                rows = [r for r in rows if AI_TITLE.search(r["title"])]
            out += sorted((r for r in rows if now - 7 * DAY < r["at"] <= now + DAY), key=lambda r: -r["at"])[:10]
        except Exception as e:
            last_error = e
            print(f"  feed {feed['name']}: {e}")
    if not out and last_error:
        raise last_error
    return sorted(out, key=lambda r: -r["at"])


# Adoption -------------------------------------------------------------

def compare(days):
    """days is {date: downloads}. Last 28 full days against the 28 before."""
    keys = sorted(k for k, v in days.items() if v)
    if len(keys) < 56:
        return None
    last, before = sum(days[k] for k in keys[-28:]), sum(days[k] for k in keys[-56:-28])
    return {"last": last, "before": before}


def fetch_packages(cfg, now):
    out, last_error = [], None
    start, end = iso(now - 64 * DAY)[:10], iso(now - DAY)[:10]
    for p in cfg["packages"]:
        parts = []
        try:
            if p.get("npm"):
                doc = net.get_json(f"https://api.npmjs.org/downloads/range/{start}:{end}/{p['npm']}")
                parts.append(compare({d["day"]: d["downloads"] for d in doc["downloads"]}))
                time.sleep(1)
            if p.get("pypi"):
                doc = net.get_json(f"https://pypistats.org/api/packages/{p['pypi']}/overall?mirrors=false")
                parts.append(compare({d["date"]: d["downloads"] for d in doc["data"]}))
                time.sleep(3)
        except Exception as e:
            last_error = e
            print(f"  package {p['name']}: {e}")
            continue
        if not parts or None in parts:
            continue
        last, before = sum(x["last"] for x in parts), sum(x["before"] for x in parts)
        out.append({"name": p["name"], "last": last, "before": before, "change": round((last / before - 1) * 100, 1),
                    "url": f"https://www.npmjs.com/package/{p['npm']}" if p.get("npm") else f"https://pypi.org/project/{p['pypi']}/"})
    if not out:
        raise last_error or RuntimeError("no package numbers")
    return sorted(out, key=lambda r: -r["change"])


# Skills ---------------------------------------------------------------

def count_skills(thread, skills):
    posts = [clean(c.get("text"), 20000) for c in thread.get("children", []) if c.get("text")]
    rules = {k: re.compile(r"(?<![\w+#.-])(?:" + v + r")(?![\w+#])", re.I) for k, v in skills.items()}
    return {"posts": len(posts), "counts": {k: sum(bool(r.search(p)) for p in posts) for k, r in rules.items()}}


def rank_skills(months):
    """months: newest first, each {month, url, posts, counts}. Needs one month with 100+ posts."""
    full = [m for m in months if m["posts"] >= 100]
    if not full:
        raise RuntimeError("no hiring thread is big enough yet")
    now, past = full[0], full[1:4]
    rows = []
    for k, n in now["counts"].items():
        share = 100 * n / now["posts"]
        prior = [100 * m["counts"][k] / m["posts"] for m in past if k in m["counts"]]
        usual = sum(prior) / len(prior) if prior else None
        rows.append({"name": k, "share": round(share, 1), "usual": None if usual is None else round(usual, 1),
                     "change": None if usual is None else round(share - usual, 1), "posts": n})
    return {"month": now["month"], "url": now["url"], "posts": now["posts"], "compared": len(past),
            "rows": sorted(rows, key=lambda r: -r["share"])}


def fetch_skills(cfg, now, cache):
    """cache is {thread id: counts}, kept between runs so old months are read once."""
    doc = net.get_json("https://hn.algolia.com/api/v1/search_by_date?tags=story,author_whoishiring&query=hiring&hitsPerPage=12")
    hits = [h for h in doc["hits"] if "who is hiring" in h["title"].lower()][:5]
    months, keep = [], {}
    signature = sorted(cfg["skills"].items())
    for i, h in enumerate(hits):
        key = str(h["objectID"])
        old = cache.get(key)
        if i > 0 and old and old.get("rules") == [list(s) for s in signature]:
            m = old
        else:
            m = count_skills(net.get_json(f"https://hn.algolia.com/api/v1/items/{key}", timeout=90), cfg["skills"])
            label = re.search(r"\((.+?)\)", h["title"])
            m |= {"month": label.group(1) if label else h["created_at"][:7],
                  "url": "https://news.ycombinator.com/item?id=" + key, "rules": [list(s) for s in signature]}
        keep[key] = m
        months.append(m)
    return rank_skills(months), keep
