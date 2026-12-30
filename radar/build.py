"""Runs every source, keeps history and writes latest.json for the page."""
import argparse
import json
import os
import time

from . import score, sources

HOUR, DAY = 3600, 86400


def read(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def write(path, value):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(path + ".tmp", path)


def run_source(name, fn, state, now, every=0, version=1):
    """Fetch one source. On failure the last good data stays and the error is recorded."""
    slot = state["sources"].setdefault(name, {"data": None, "ok_at": 0, "error": None})
    if slot["data"] is not None and not slot["error"] and slot.get("version", 1) == version and now - slot["ok_at"] < every:
        return slot["data"]
    try:
        slot["data"] = fn()
        slot["ok_at"], slot["error"], slot["version"] = now, None, version
        print(f"ok    {name}")
    except Exception as e:
        slot["error"] = f"{type(e).__name__}: {e}"[:200]
        print(f"FAIL  {name}: {slot['error']}")
    return slot["data"]


def remember_stars(history, repos, now):
    for r in repos:
        pts = history.setdefault(r["name"], [])
        if not pts or now - pts[-1][0] >= 20 * HOUR:
            pts.append([int(now), r["stars"]])
        history[r["name"]] = [p for p in pts if now - p[0] < 60 * DAY]
    for name in [n for n, p in history.items() if not p or now - p[-1][0] > 30 * DAY]:
        del history[name]


def price_moves(state, models, now):
    """Compares with the last price seen and logs every change for 60 days."""
    seen, log = state.setdefault("prices", {}), state.setdefault("price_log", [])
    for m in models:
        old = seen.get(m["id"])
        if old and old != [m["in"], m["out"]]:
            log.append({"id": m["id"], "name": m["name"], "url": m["url"], "at": int(now),
                        "from": old, "to": [m["in"], m["out"]]})
        seen[m["id"]] = [m["in"], m["out"]]
    state["price_log"] = [x for x in log if now - x["at"] < 60 * DAY]
    return state["price_log"]


def rank_repos(repos, history, now):
    rows = []
    for r in repos:
        rows.append(r | {"growth": score.growth(r["stars"], r["created"], history.get(r["name"], []), now),
                         "verdict": score.verdict(r, now),
                         "trail": [p[1] for p in history.get(r["name"], [])][-14:]})
    speed = lambda r: r["growth"]["per_day"] if r["growth"]["per_day"] is not None else -1
    rows.sort(key=lambda r: (-speed(r), -r["stars"]))
    fresh = [r for r in rows if now - r["created"] <= 30 * DAY][:60]
    older = [r for r in rows if now - r["created"] > 30 * DAY][:60]
    return {"new": fresh, "established": older, "tracked": len(rows)}


def rank_tools(tools, history, now):
    """Measured growth first. Until there is some, the average since launch decides the order."""
    pace = lambda r: r["growth"]["per_day"] if r["growth"]["per_day"] is not None else r["stars"] / max(1, (now - r["created"]) / DAY)
    out = []
    for area in ("Roblox", "Blender"):
        rows = rank_repos([t for t in tools if t["area"] == area], history, now)
        out += sorted(rows["new"] + rows["established"], key=lambda r: -pace(r))[:25]
    return out


def build(cfg, state, now):
    state.setdefault("sources", {}); state.setdefault("stars", {}); state.setdefault("hiring", {})

    def skills():
        ranked, state["hiring"] = sources.fetch_skills(cfg, now, state["hiring"])
        return ranked

    repos = run_source("GitHub repos", lambda: sources.fetch_repos(cfg, now), state, now) or []
    if state["sources"]["GitHub repos"]["ok_at"] == now:
        remember_stars(state["stars"], repos, now)
    releases = run_source("New versions", lambda: sources.fetch_releases(cfg, now), state, now) or []
    market = run_source("Model prices", lambda: sources.fetch_openrouter(cfg, now), state, now) or {}
    if isinstance(market, list):  # data saved by the first version
        market = {"all": market}
    models = market.get("all", [])
    moves = price_moves(state, models, now)
    trending = run_source("Trending models", lambda: sources.fetch_hf(cfg, now), state, now) or []
    used = run_source("Most used models", lambda: sources.fetch_most_used(cfg, now), state, now) or []
    arena = run_source("Arena leaderboards", lambda: sources.fetch_arena(cfg, now), state, now, 5 * HOUR, 2) or []
    spaces = run_source("Apps to try", lambda: sources.fetch_spaces(cfg, now), state, now, 3 * HOUR) or []
    mcp = run_source("MCP servers", lambda: sources.fetch_mcp(cfg, now), state, now, 5 * HOUR) or []
    show = run_source("New projects", lambda: sources.fetch_show(cfg, now), state, now) or []
    advisories = run_source("Security alerts", lambda: sources.fetch_advisories(cfg, now), state, now) or []
    status = run_source("Outages", lambda: sources.fetch_status(cfg, now), state, now) or []
    papers = run_source("Papers", lambda: sources.fetch_papers(cfg, now), state, now, 5 * HOUR) or []
    hn = run_source("Hacker News", lambda: sources.fetch_hn(cfg, now), state, now) or []
    news = run_source("News", lambda: sources.fetch_news(cfg, now), state, now) or []
    packages = run_source("Downloads", lambda: sources.fetch_packages(cfg, now), state, now, 20 * HOUR) or []
    roblox = run_source("Roblox charts", lambda: sources.fetch_roblox(cfg, now), state, now) or []
    tools = run_source("Game tools", lambda: sources.fetch_game_tools(cfg, now), state, now, 3 * HOUR) or []
    if state["sources"]["Game tools"]["ok_at"] == now:
        remember_stars(state["stars"], tools, now)
    hiring = run_source("Hiring posts", skills, state, now, 20 * HOUR, 3)

    return {
        "at": int(now),
        "sources": [{"name": n, "ok_at": s["ok_at"], "error": s["error"]} for n, s in state["sources"].items()],
        "repos": rank_repos(repos, state["stars"], now),
        "releases": releases,
        "models": {"new": [m for m in models if now - m["at"] <= 45 * DAY][:40], "moves": moves[::-1][:30],
                   "trending": trending, "count": len(models), "used": used,
                   "free": market.get("free", [])[:30], "retiring": market.get("retiring", [])},
        "arena": arena, "spaces": spaces, "mcp": mcp, "show": show, "advisories": advisories[:40], "status": status,
        "papers": papers, "talk": hn[:25], "news": [n for n in news if n.get("kind", "news") == "news"][:60],
        "safety_news": [n for n in news if n.get("kind") == "safety"][:25], "products": [n for n in news if n.get("kind") == "products"], "packages": packages, "skills": hiring,
        "roblox": roblox, "game_tools": rank_tools(tools, state["stars"], now), "game_news": [n for n in news if n.get("kind") == "games"],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.json")
    ap.add_argument("--state", default="state")
    a = ap.parse_args()
    state = read(f"{a.state}/state.json", {})
    out = build(read(a.config, None), state, time.time())
    write(f"{a.state}/state.json", state)
    write(f"{a.state}/latest.json", out)
    bad = [s["name"] for s in out["sources"] if s["error"]]
    print(f"\n{out['repos']['tracked']} repos, {out['models']['count']} models. Problems: {', '.join(bad) or 'none'}")
    if len(bad) == len(out["sources"]):
        raise SystemExit("every source failed")


if __name__ == "__main__":
    main()
