# Kovert Radar: design

**Why:** AI changes daily. One page should show what changed, what is worth downloading and what to learn, without hunting for it.

**Does**
- Collects hourly on GitHub Actions: GitHub, Hugging Face, OpenRouter, Hacker News, AI news feeds, npm/PyPI downloads, monthly hiring threads.
- Also tracks Arena leaderboards, OpenRouter usage, free and retiring models, Hugging Face apps, the MCP registry, Show HN, Product Hunt, GitHub security advisories, company status feeds, and pay and competition from hiring threads.
- Skips any source that asks bots to stay out.
- Publishes a phone-first site on GitHub Pages: Today, Get, Repos, Meta, Skills, Market, Safety, plus a search across everything.
- Gets a daily brief written by Claude (`brief/latest.json`): the calls that need judgment, each with links.

**Does not**
- Install anything. It recommends; you decide.
- Track stocks or crypto. "Market" means the AI industry: launches, prices, adoption.
- Hold private project details. The repo is public, so picks use broad tags such as "Games".

**Rules that matter**
- The collector never says "download". Rules can only say try, wait or skip. "Download" needs the brief, which means someone read the project.
- Repos rank by stars gained per day, not total stars. Until there is a day of history, new repos use their average since launch and say so.
- One broken source never stops the rest. Its last good data stays, marked with its age.
- All outside text is shown as plain text and only https links are allowed.

**Approaches considered**
1. GitHub Actions + Pages + daily Claude brief (chosen): free, no server, PC can be off. Timers can run late.
2. A server on Render or Cloudflare: closer to real time, but costs money and needs upkeep.
3. Claude scheduled tasks only: no code, but hourly runs would burn plan usage and numbers would be less consistent.

**Layout**
| Part | Job |
|---|---|
| `config.json` | Topics, watched tools, packages, skills, feeds |
| `radar/net.py` | HTTPS fetching with retries |
| `radar/sources.py` | One fetch + parse pair per source |
| `radar/score.py` | Category, growth, verdict |
| `radar/build.py` | Runs sources, keeps history, writes `latest.json` |
| `radar/brief.py` | Checks the brief before it is published |
| `site/` | The page |
| `data` branch | Collected data, one commit that is replaced each run |
