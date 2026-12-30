# Kovert Radar

Keeps up with AI so you don't have to: new repos, models, prices, skills and what is worth downloading.

**Site:** https://trialshit24312.github.io/kovert-radar/

- **Every hour**, GitHub Actions collects from GitHub, Hugging Face, OpenRouter, Arena, Hacker News, Product Hunt, the MCP registry, security advisories, status pages, over 20 news feeds, npm, PyPI and monthly hiring threads. GitHub's free timer can run late, so the page shows when it last updated.
- **Every day**, Claude reads the data and the news, then writes the brief: what matters, what to download, what wins for each job and what to learn.

- **The playbook** in [`playbook/`](playbook) tells Claude how to do each kind of task with today's best tools. It is a folder of linked notes, so it also opens in Obsidian. See [`docs/PLAYBOOK.md`](docs/PLAYBOOK.md).

It recommends. It never installs anything.

## Change what it watches

Edit [`config.json`](config.json): topics, tools, packages, skills and news feeds.

## Run it yourself

Python 3.11 or newer, no packages needed.

```bash
python3 -m unittest
GITHUB_TOKEN=your_token python3 -m radar.build
mkdir -p site/data && cp state/latest.json site/data/ && python3 -m radar.brief --publish site/data/brief.json
python3 -m http.server -d site 8000
```

How it works and why: [`docs/DESIGN.md`](docs/DESIGN.md). How the brief is written: [`docs/BRIEF.md`](docs/BRIEF.md).

Made by kovert7554. Font: Archivo, under the [Open Font License](site/fonts/OFL.txt).
