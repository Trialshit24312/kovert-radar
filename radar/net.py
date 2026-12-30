"""HTTPS fetching with retries. Standard library only."""
import json
import os
import time
import urllib.error
import urllib.request

AGENT = "kovert-radar (+https://github.com/Trialshit24312/kovert-radar)"
MAX_BYTES = 40_000_000


def get(url, tries=3, timeout=40):
    if not url.startswith("https://"):
        raise ValueError(f"refusing a link that is not https: {url[:80]}")
    headers = {"User-Agent": AGENT, "Accept": "*/*"}
    if url.startswith("https://api.github.com/"):
        headers["Accept"] = "application/vnd.github+json"
        if os.environ.get("GITHUB_TOKEN"):
            headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=timeout) as r:
                body = r.read(MAX_BYTES + 1)
                if len(body) > MAX_BYTES:
                    raise ValueError("response too large")
                return body
        except urllib.error.HTTPError as e:
            retry = e.code in (403, 429, 500, 502, 503, 504)
            if not retry or attempt == tries - 1:
                raise
            time.sleep(min(int(e.headers.get("Retry-After") or 0) or 5 * 3 ** attempt, 65))
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt == tries - 1:
                raise
            time.sleep(3 * 2 ** attempt)


def get_json(url, **kw):
    return json.loads(get(url, **kw))
