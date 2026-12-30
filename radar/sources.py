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
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>|<[a-z][^>]*$", " ", html.unescape(text or ""))).strip()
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
    for q in cfg.get("extra_searches", []):
        queries.append((f"{q} created:>{day(120)} stars:>30", 15))
        queries.append((f"{q} stars:>1000 pushed:>{day(30)}", 15))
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


def pick_game_tools(items, area, now):
    """Keeps real tools: a license, some forks for the stars, and nothing that looks like a cheat."""
    out = []
    for r in items:
        if score.is_bait(r["full_name"], r.get("description")) or score.is_cheat(r["full_name"], r.get("description"), r.get("topics")):
            continue
        row = parse_repo(r)
        if row["license"] and not row["archived"] and row["forks"] * 100 >= row["stars"] and now - row["pushed"] < 60 * DAY:
            words = f"{r['full_name']} {r.get('description') or ''}".lower()
            named = [a for a in ("Roblox", "Blender") if a.lower() in words]
            out.append(row | {"area": named[0] if len(named) == 1 else area})
    return out


def fetch_game_tools(cfg, now, pause=2.2):
    day = lambda n: iso(now - n * DAY)[:10]
    found, failed, asked = {}, 0, 0
    for group in cfg["game_tools"]:
        for q in group["find"]:
            for rule in (f"created:>{day(180)} stars:>40", f"stars:>400 pushed:>{day(45)}"):
                asked += 1
                time.sleep(pause)
                try:
                    items = net.get_json("https://api.github.com/search/repositories?" + urllib.parse.urlencode(
                        {"q": f"{q} {rule}", "sort": "stars", "order": "desc", "per_page": 30}))["items"]
                except Exception as e:
                    failed += 1
                    print(f"  game search {q} {rule}: {e}")
                    continue
                for row in pick_game_tools(items, group["area"], now):
                    found.setdefault(row["name"], row)
    if failed > asked // 3 or not found:
        raise RuntimeError(f"{failed} of {asked} game searches failed")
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


# Roblox ---------------------------------------------------------------

def game_name(text):
    """Drops the [UPDATE] tags and emoji that games put around their real name."""
    plain = re.sub(r"[^\w\s.,:;!?&'’()+-]", " ", re.sub(r"\[[^\]]*\]|【[^】]*】", " ", text or ""))
    plain = re.sub(r"\s+", " ", plain).strip(" -:.,;")
    return plain[:70] or clean(text, 70)


def parse_roblox(doc, wanted=("top-playing-now", "top-trending", "up-and-coming")):
    boards = []
    for s in doc.get("sorts") or []:
        games = [g for g in s.get("games") or [] if not g.get("isSponsored") and g.get("contentMaturity") != "restricted" and g.get("rootPlaceId")]
        if s.get("sortId") not in wanted or not games:
            continue
        kinds = {}
        for g in games:
            if g.get("genreL1"):
                kinds[g["genreL1"]] = kinds.get(g["genreL1"], 0) + 1
        rows = []
        for g in games[:15]:
            up, down = g.get("totalUpVotes") or 0, g.get("totalDownVotes") or 0
            rows.append({"name": game_name(g["name"]), "url": f"https://www.roblox.com/games/{int(g['rootPlaceId'])}", "players": g.get("playerCount") or 0,
                         "liked": round(100 * up / (up + down)) if up + down >= 100 else None, "kind": clean(g.get("genreL1"), 30)})
        boards.append({"id": s["sortId"], "label": clean(s.get("sortDisplayName"), 40), "note": clean((s.get("topicLayoutData") or {}).get("infoText"), 160),
                       "of": len(games), "kinds": sorted(kinds.items(), key=lambda k: -k[1])[:5], "games": rows})
    return sorted(boards, key=lambda b: wanted.index(b["id"]))


def fetch_roblox(cfg, now):
    boards = parse_roblox(net.get_json("https://apis.roblox.com/explore-api/v1/get-sorts?sessionId=1&device=computer&country=all"))
    if not boards:
        raise RuntimeError("Roblox sent no charts")
    return boards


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


def parse_free(doc):
    """Models with a free, rate-limited version."""
    out = [{"name": re.sub(r"\s*\(free\)$", "", m.get("name") or m["id"]), "url": "https://openrouter.ai/" + m["id"],
            "context": m.get("context_length") or 0, "at": m.get("created") or 0,
            "sees": [x for x in (m.get("architecture") or {}).get("input_modalities", []) if x != "text"]}
           for m in doc["data"] if m["id"].endswith(":free")]
    return sorted(out, key=lambda m: -m["at"])


def parse_retiring(doc, now):
    out = {}
    for m in doc["data"]:
        try:
            at = epoch(m["expiration_date"])
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
        if m["id"].startswith("~") or ":" in m["id"] or not now - DAY < at < now + 120 * DAY:
            continue
        out[m["id"]] = {"name": m.get("name") or m["id"], "url": "https://openrouter.ai/" + m["id"], "on": at}
    return sorted(out.values(), key=lambda m: m["on"])


def fetch_openrouter(cfg, now):
    doc = net.get_json("https://openrouter.ai/api/v1/models")
    return {"all": parse_openrouter(doc), "free": parse_free(doc), "retiring": parse_retiring(doc, now)}


def fetch_most_used(cfg, now):
    """OpenRouter's own order: most tokens in the last week first."""
    names, out = set(), []
    for m in net.get_json("https://openrouter.ai/api/v1/models?sort=top-weekly")["data"]:
        slug = m["id"].split(":")[0]
        if slug.startswith("~") or slug in names or slug.startswith("openrouter/"):
            continue
        names.add(slug)
        out.append({"id": slug, "name": re.sub(r"\s*\((?:free|batch)\)$", "", m.get("name") or slug), "url": "https://openrouter.ai/" + slug})
        if len(out) == 20:
            break
    if not out:
        raise RuntimeError("empty ranking")
    return out


def parse_arena(doc):
    out, seen = [], set()
    for row in doc["rows"]:
        r = row["row"]
        if r["model_name"] in seen:
            continue
        seen.add(r["model_name"])
        agent = "rating" not in r  # the agent board counts work sessions and has a cost
        out.append({"name": r["model_name"], "maker": r.get("organization") or "",
                    "score": round(100 * r["score"], 1) if agent else round(r["rating"]),
                    "votes": int((r.get("session_count") if agent else r.get("vote_count")) or 0), "cost": r.get("cost_per_task_p50"), "open": "propriet" not in (r.get("license") or "proprietary").lower(),
                    "date": r.get("leaderboard_publish_date")})
    return out


def fetch_arena(cfg, now):
    out, last_error = [], None
    for board, label in cfg["arena_boards"]:
        q = urllib.parse.urlencode({"dataset": "lmarena-ai/leaderboard-dataset", "config": board, "split": "latest",
                                    "where": "\"category\"='overall'", "orderby": '"score" DESC' if board == "agent" else '"rating" DESC', "offset": 0, "length": 60})
        try:
            rows = parse_arena(net.get_json("https://datasets-server.huggingface.co/filter?" + q))
            if not rows:
                raise RuntimeError("no rows")
            best_open = next((dict(r, place=i + 1) for i, r in enumerate(rows) if r["open"]), None)
            out.append({"label": label, "date": rows[0]["date"], "top": rows[:10], "best_open": best_open})
        except Exception as e:
            last_error = e
            print(f"  arena {board}: {e}")
        time.sleep(1)
    if not out:
        raise last_error
    return out


# Things to try --------------------------------------------------------

def parse_spaces(items):
    out = []
    for m in items:
        card = m.get("cardData") or {}
        title, about = clean(str(card.get("title") or m["id"].split("/")[-1]), 80), clean(str(card.get("short_description") or ""), 140)
        if score.is_bait(m["id"].replace("-", " ").replace("_", " "), f"{title} {about}"):
            continue
        out.append({"name": title, "by": m["id"].split("/")[0], "about": about, "url": "https://huggingface.co/spaces/" + m["id"], "likes": m.get("likes", 0)})
    return out


def fetch_spaces(cfg, now):
    out = parse_spaces(net.get_json("https://huggingface.co/api/spaces?sort=trendingScore&direction=-1&limit=30&full=true"))
    if not out:
        raise RuntimeError("no apps")
    return out[:20]


def parse_mcp(doc, now, days=10):
    out = {}
    for it in doc.get("servers", []):
        s, meta = it["server"], (it.get("_meta") or {}).get("io.modelcontextprotocol.registry/official", {})
        repo = re.match(r"https://github\.com/([\w.-]+/[\w.-]+?)(?:\.git)?/?$", (s.get("repository") or {}).get("url") or "")
        if not repo or meta.get("status", "active") != "active" or not meta.get("publishedAt"):
            continue
        at = epoch(re.sub(r"\.(\d{6})\d*", r".\1", meta["publishedAt"]))
        if now - at < days * DAY:
            out[repo.group(1).lower()] = {"name": s.get("title") or s["name"].split("/")[-1], "about": clean(s.get("description"), 160), "repo": repo.group(1), "at": at}
    return list(out.values())


def fetch_mcp(cfg, now):
    """New and updated servers in the official registry, ranked by GitHub stars."""
    found, cursor = {}, ""
    since = urllib.parse.quote(iso(now - 5 * DAY))
    for _ in range(12):
        doc = net.get_json(f"https://registry.modelcontextprotocol.io/v0/servers?limit=100&version=latest&updated_since={since}" + (f"&cursor={urllib.parse.quote(cursor)}" if cursor else ""))
        found.update({s["repo"].lower(): s for s in parse_mcp(doc, now)})
        cursor = (doc.get("metadata") or {}).get("nextCursor") or ""
        if not cursor:
            break
    if not found:
        raise RuntimeError("no new servers")
    out = []
    for s in sorted(found.values(), key=lambda s: -s["at"])[:220]:
        try:
            g = net.get_json("https://api.github.com/repos/" + s["repo"], tries=1)
        except Exception:
            continue
        if g["stargazers_count"] >= 20 and not g.get("archived") and not score.is_bait(g["full_name"], s["about"]):
            out.append(s | {"stars": g["stargazers_count"], "license": (g.get("license") or {}).get("spdx_id"), "url": g["html_url"]})
    return sorted(out, key=lambda s: -s["stars"])[:25]


def fetch_show(cfg, now):
    f = urllib.parse.quote(f"created_at_i>{int(now - 5 * DAY)},points>15")
    rows = parse_hn(net.get_json(f"https://hn.algolia.com/api/v1/search_by_date?tags=show_hn&numericFilters={f}&hitsPerPage=200"))
    return [r | {"title": re.sub(r"^Show HN:\s*", "", r["title"])} for r in rows][:20]


# Safety ---------------------------------------------------------------

def parse_advisories(items, watched):
    out = []
    for a in items:
        if a.get("withdrawn_at"):
            continue
        hits = [v for v in a.get("vulnerabilities") or [] if ((v.get("package") or {}).get("name") or "").lower() in watched]
        if hits:
            v = hits[0]
            out.append({"id": a["ghsa_id"], "cve": a.get("cve_id"), "title": clean(a["summary"], 170), "severity": a.get("severity") or "unknown",
                        "package": v["package"]["name"], "range": v.get("vulnerable_version_range"), "fixed": v.get("first_patched_version"),
                        "at": epoch(a["published_at"]), "url": a["html_url"]})
    return out


def fetch_advisories(cfg, now):
    out = {}
    for eco, names in cfg["advisory_packages"].items():
        q = urllib.parse.urlencode({"ecosystem": eco, "affects": ",".join(names), "sort": "published", "direction": "desc", "per_page": 100, "type": "reviewed"})
        for a in parse_advisories(net.get_json("https://api.github.com/advisories?" + q), {n.lower() for n in names}):
            if now - a["at"] < 60 * DAY:
                out[a["id"]] = a
    return sorted(out.values(), key=lambda a: -a["at"])


def parse_status(name, page, raw, now):
    """Reads an incident feed. An incident is open until an update says resolved or completed."""
    if b"<!ENTITY" in raw[:4000]:
        raise ValueError("feed uses entities")
    rows = []
    for e in ET.fromstring(raw).iter():
        if e.tag.rsplit("}", 1)[-1] not in ("entry", "item"):
            continue
        f = {}
        for c in e:
            tag = c.tag.rsplit("}", 1)[-1]
            f.setdefault(tag, (c.get("href") if tag == "link" and c.get("href") else "".join(c.itertext())).strip())
        when = f.get("published") or f.get("pubDate") or f.get("updated")
        try:
            at = epoch(when)
        except (TypeError, ValueError, AttributeError):
            try:
                at = parsedate_to_datetime(when).timestamp()
            except (TypeError, ValueError):
                continue
        body = html.unescape(f.get("content") or f.get("description") or f.get("summary") or "")
        done = bool(re.search(r"\b(resolved|completed|postmortem)\b", body, re.I))
        planned = bool(re.search(r"\bscheduled\b", body[:400], re.I))
        rows.append({"title": clean(f.get("title"), 150), "url": https(f.get("link")) or page, "at": at, "open": not done and not planned and 0 <= now - at < 2 * DAY})
    rows.sort(key=lambda x: -x["at"])
    return {"name": name, "page": page, "down": [x for x in rows if x["open"]][:3], "week": sum(0 <= now - x["at"] < 7 * DAY for x in rows), "last": rows[0] if rows else None}


def fetch_status(cfg, now):
    out, last_error = [], None
    for s in cfg["status"]:
        try:
            out.append(parse_status(s["name"], s["page"], net.get(s["url"], tries=2), now))
        except Exception as e:
            last_error = e
            print(f"  status {s['name']}: {e}")
    if not out:
        raise last_error
    return out


def parse_hf(items):
    out = []
    for m in items:
        if score.is_bait(m["id"].replace("-", " ").replace("_", " "), ""):
            continue
        lic = next((t[8:] for t in m.get("tags", []) if t.startswith("license:")), None)
        out.append({"name": m["id"], "url": "https://huggingface.co/" + m["id"], "likes": m.get("likes", 0),
                    "downloads": m.get("downloads", 0), "job": (m.get("pipeline_tag") or "").replace("-", " "),
                    "license": lic, "trend": m.get("trendingScore", 0), "at": epoch(m["createdAt"])})
    if not out:
        raise RuntimeError("no trending models")
    return out


def fetch_hf(cfg, now):
    return parse_hf(net.get_json("https://huggingface.co/api/models?sort=trendingScore&direction=-1&limit=40"))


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
            if feed.get("ai_only"):
                rows = [r for r in rows if AI_TITLE.search(r["title"])]
            kind = feed.get("kind", "news")
            rows = [r | {"kind": kind} for r in rows if now - feed.get("days", 7) * DAY < r["at"] <= now + DAY]
            out += sorted(rows, key=lambda r: -r["at"])[:20 if kind == "products" else 8]
        except Exception as e:
            last_error = e
            print(f"  feed {feed['name']}: {e}")
    if not out and last_error:
        raise last_error
    seen, rows = set(), []
    for x in sorted(out, key=lambda r: -r["at"]):
        if x["url"] not in seen:
            seen.add(x["url"])
            rows.append(x)
    return rows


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

MONEY = re.compile(r"(?:US)?\$\s?(\d{2,3})(?:,(\d{3})|\s?[kK])?(?:\s?(?:-|–|—|to)\s?(?:US)?\$?\s?(\d{2,3})(?:,(\d{3})|\s?[kK])\b)?")


def yearly_pay(text):
    """The midpoint of the first believable yearly salary in a post, in thousands of dollars."""
    for m in MONEY.finditer(text):
        low, high = int(m.group(1)), int(m.group(3)) if m.group(3) else None
        exact = m.group(2) or re.search(r"\d\s?[kK]", m.group(0))
        if high is None and not exact:
            continue
        if re.match(r"\s*(?:/|per )\s?(?:h|hour|hr|mo|day)", text[m.end():m.end() + 12], re.I) or re.match(r"\s?(?:M|B|million|billion)\b", text[m.end():m.end() + 9]):
            continue
        high = high or low
        if 40 <= low <= high <= 900 and high <= 3 * low:
            return (low + high) / 2
    return None


def count_skills(thread, skills):
    posts = [clean(c.get("text"), 20000) for c in thread.get("children", []) if c.get("text")]
    rules = {k: re.compile(r"(?<![\w+#.-])(?:" + v + r")(?![\w+#])", re.I) for k, v in skills.items()}
    pay = [yearly_pay(p) for p in posts]
    hits = {k: [bool(r.search(p)) for p in posts] for k, r in rules.items()}
    return {"posts": len(posts), "counts": {k: sum(h) for k, h in hits.items()},
            "all_pay": [p for p in pay if p], "pay": {k: [p for p, x in zip(pay, h) if x and p] for k, h in hits.items()}}


def middle(values):
    v = sorted(values)
    return round((v[(len(v) - 1) // 2] + v[len(v) // 2]) / 2) if v else None


def rank_skills(months, seekers=None):
    """months: newest first, each {month, url, posts, counts, pay}. Needs one month with 100+ posts."""
    full = [m for m in months if m["posts"] >= 100]
    if not full:
        raise RuntimeError("no hiring thread is big enough yet")
    now, past = full[0], full[1:4]
    supply = next((m for m in seekers or [] if m["posts"] >= 60), None)
    rows = []
    for k, n in now["counts"].items():
        share = 100 * n / now["posts"]
        prior = [100 * m["counts"][k] / m["posts"] for m in past if k in m["counts"]]
        usual = sum(prior) / len(prior) if prior else None
        pay = [p for m in full[:4] for p in m.get("pay", {}).get(k, [])]
        have = 100 * supply["counts"].get(k, 0) / supply["posts"] if supply else None
        rows.append({"name": k, "share": round(share, 1), "usual": None if usual is None else round(usual, 1),
                     "change": None if usual is None else round(share - usual, 1), "posts": n,
                     "pay": middle(pay) if len(pay) >= 15 else None, "pay_posts": len(pay),
                     "have": None if have is None else round(have, 1)})
    everyone = [p for m in full[:4] for p in m.get("all_pay", [])]
    return {"month": now["month"], "url": now["url"], "posts": now["posts"], "compared": len(past),
            "pay": middle(everyone), "pay_posts": len(everyone), "pay_months": len(full[:4]),
            "seekers": {"month": supply["month"], "url": supply["url"], "posts": supply["posts"]} if supply else None,
            "rows": sorted(rows, key=lambda r: -r["share"])}


def fetch_skills(cfg, now, cache):
    """cache is {thread id: counts}, kept between runs so old months are read once."""
    signature = [["version", "2"]] + [list(x) for x in sorted(cfg["skills"].items())]
    keep = {}

    def read(word, title, limit):
        doc = net.get_json(f"https://hn.algolia.com/api/v1/search_by_date?tags=story,author_whoishiring&query={word}&hitsPerPage=30")
        months = []
        for i, h in enumerate([h for h in doc["hits"] if title in h["title"].lower()][:limit]):
            key = str(h["objectID"])
            old = cache.get(key)
            if i > 0 and old and old.get("rules") == signature:
                m = old
            else:
                m = count_skills(net.get_json(f"https://hn.algolia.com/api/v1/items/{key}", timeout=90), cfg["skills"])
                label = re.search(r"\((.+?)\)", h["title"])
                m |= {"month": label.group(1) if label else h["created_at"][:7],
                      "url": "https://news.ycombinator.com/item?id=" + key, "rules": signature}
            keep[key] = m
            months.append(m)
        return months

    jobs = read("hiring", "who is hiring", 5)
    try:
        seekers = read("hired", "who wants to be hired", 2)
    except Exception as e:
        print(f"  job seekers: {e}")
        seekers = []
    return rank_skills(jobs, seekers), keep
