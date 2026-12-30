"use strict";
(() => {
  const TABS = [["today", "Today"], ["get", "Get"], ["repos", "Repos"], ["meta", "Meta"], ["skills", "Skills"], ["market", "Market"], ["games", "Games"], ["safety", "Safety"]];
  const VERDICT = { download: "Download", try: "Try", wait: "Wait", skip: "Skip" };
  const SECTORS = ["Agents", "Coding", "Models", "Creative", "Knowledge", "Security"];
  const $ = (id) => document.getElementById(id);
  let data = null, brief = null;

  // Building blocks. Everything from outside goes in as text, never as markup.
  const ok = (u) => typeof u === "string" && u.startsWith("https://");
  function h(tag, props, ...kids) {
    const el = tag.startsWith("svg:") ? document.createElementNS("http://www.w3.org/2000/svg", tag.slice(4)) : document.createElement(tag);
    for (const [k, v] of Object.entries(props || {})) {
      if (v == null || v === false) continue;
      if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
      else if (k === "href" && !ok(v) && !v.startsWith("#")) continue;
      else el.setAttribute(k, v === true ? "" : v);
    }
    el.append(...kids.flat(9).filter((k) => k != null && k !== false));
    return el;
  }
  const link = (url, text) => ok(url) ? h("a", { href: url, target: "_blank", rel: "noopener noreferrer" }, text) : h("span", {}, text);
  const links = (rows) => rows && rows.length ? h("div", { class: "links" }, rows.map((l) => link(l.url, l.label))) : null;
  const compact = (n) => new Intl.NumberFormat("en", { notation: "compact", maximumFractionDigits: 1 }).format(n);
  const money = (n) => n === 0 ? "Free" : "$" + (n < 0.1 ? n.toFixed(3) : n.toFixed(2));
  const day = (ts) => new Date(ts * 1000).toLocaleDateString("en", { month: "short", day: "numeric" });
  function ago(ts) {
    const m = Math.max(0, (Date.now() / 1000 - ts) / 60);
    if (m < 2) return "just now";
    if (m < 60) return `${Math.round(m)} min ago`;
    if (m < 2880) { const n = Math.round(m / 60); return `${n} hour${n === 1 ? "" : "s"} ago`; }
    return `${Math.round(m / 1440)} days ago`;
  }
  function glyph(v, cx = 9, cy = 9, s = 1) {
    const g = h("svg:g", { transform: `translate(${cx} ${cy}) scale(${s})` });
    if (v === "download") g.append(h("svg:circle", { r: 8, class: "g-download" }), h("svg:path", { d: "M0-4V3.6M-3.2.6 0 3.8 3.2.6", class: "g-arrow" }));
    else if (v === "try") g.append(h("svg:circle", { r: 6.2, class: "g-try" }));
    else if (v === "wait") g.append(h("svg:path", { d: "M0-6 6 5H-6Z", "stroke-linejoin": "round", class: "g-wait" }));
    else g.append(h("svg:path", { d: "M-5-5 5 5M5-5-5 5", class: "g-skip" }));
    return g;
  }
  const badge = (v) => h("span", { class: "v" }, h("svg:svg", { viewBox: "0 0 18 18", "aria-hidden": "true" }, glyph(v)), VERDICT[v]);
  const speed = (r) => r.growth.per_day == null ? "No trend yet" : `+${compact(r.growth.per_day)} stars a day`;
  const section = (title, sub, ...body) => [h("h2", { tabindex: -1 }, title), sub && h("p", { class: "sub" }, sub), ...body];
  const list = (k) => (Array.isArray(data[k]) ? data[k] : []);
  const row = (title, url, sub, about) => h("li", {}, h("h3", {}, link(url, title)), about && h("p", {}, about), sub && h("p", { class: "sub" }, sub));
  // Buttons that jump to the sections of a long page.
  function jumps(nodes) {
    const heads = nodes.filter((n) => n.tagName === "H2");
    if (heads.length < 3) return nodes;
    const box = h("div", { class: "chips jumps", role: "group", "aria-label": "Jump to" }, heads.map((n) => h("button", { type: "button", onclick: () => { n.scrollIntoView(); n.focus({ preventScroll: true }); } }, n.textContent)));
    const at = nodes.findIndex((n) => n.tagName === "UL" || n.tagName === "H2");
    return [...nodes.slice(0, at), box, ...nodes.slice(at)];
  }
  const calendar = (d) => new Date(d + "T12:00").toLocaleDateString("en", { month: "short", day: "numeric" });
  function more(rows, draw, first = 8) {
    const ul = h("ul", { class: "list" }, rows.slice(0, first).map(draw));
    if (rows.length <= first) return ul;
    const b = h("button", { class: "quiet", type: "button", onclick: () => { ul.append(...rows.slice(first).map(draw)); b.remove(); } }, `Show ${rows.length - first} more`);
    return [ul, b];
  }
  const story = (s) => h("li", {}, h("h3", {}, s.title), h("p", {}, s.why), links(s.links));
  const waiting = (what) => h("p", { class: "empty" }, `${what} will show up after the next hourly update.`);
  const picks = () => (brief && brief.picks) || [];
  const allRepos = () => [...data.repos.new, ...data.repos.established];

  // The scope: closer to the center means more ready to install.
  function scope() {
    const cells = {};
    const put = (item) => {
      const s = SECTORS.includes(item.category) ? item.category : "Agents";
      if (item.verdict === "skip") return;
      const key = s + item.verdict;
      (cells[key] ||= { sector: SECTORS.indexOf(s), verdict: item.verdict, items: [] }).items.push(item);
    };
    picks().forEach((p) => put({ ...p, line: p.what }));
    const known = new Set(picks().map((p) => p.repo));
    for (const r of allRepos().filter((r) => !known.has(r.name)).sort((a, b) => (b.growth.per_day || 0) - (a.growth.per_day || 0))) {
      const cell = cells[r.category + r.verdict.call];
      if ((!cell || cell.items.length < 3) && SECTORS.includes(r.category) && r.growth.per_day > 60)
        put({ name: r.name.split("/")[1], url: r.url, category: r.category, verdict: r.verdict.call, line: r.about, auto: speed(r) });
    }
    const C = 200, band = { download: [16, 62], try: [80, 116], wait: [134, 160] };
    const at = (deg, rad) => [C + rad * Math.sin(deg * Math.PI / 180), C - rad * Math.cos(deg * Math.PI / 180)];
    const svg = h("svg:svg", { class: "scope", viewBox: "0 0 400 400", role: "group", "aria-label": "Radar of tools. The center is ready to download, the edge is too early." },
      h("svg:circle", { cx: C, cy: C, r: 176, class: "r0" }), h("svg:circle", { cx: C, cy: C, r: 127, class: "r1" }), h("svg:circle", { cx: C, cy: C, r: 70, class: "r2" }));
    const defs = h("svg:defs");
    svg.append(defs);
    SECTORS.forEach((name, i) => {
      const [x1, y1] = at(i * 60, 0), [x2, y2] = at(i * 60, 176);
      svg.append(h("svg:line", { x1, y1, x2, y2, class: "spoke" }));
      const low = i === 2 || i === 3;
      const rad = low ? 193 : 183, [ax, ay] = at(i * 60 + (low ? 60 : 0), rad), [bx, by] = at(i * 60 + (low ? 0 : 60), rad);
      defs.append(h("svg:path", { id: "arc" + i, d: `M${ax} ${ay}A${rad} ${rad} 0 0 ${low ? 0 : 1} ${bx} ${by}` }));
      svg.append(h("svg:text", { "text-anchor": "middle" }, h("svg:textPath", { href: "#arc" + i, startOffset: "50%" }, name)));
    });
    const [sx, sy] = at(-38, 176);
    svg.append(h("svg:path", { d: `M${C} ${C}L${sx} ${sy}A176 176 0 0 1 ${C} ${C - 176}Z`, class: "sweep" }));
    const read = h("div", { class: "readout", "aria-live": "polite" });
    let chosen = null;
    const choose = (item, g) => {
      if (chosen) chosen.classList.remove("on");
      (chosen = g).classList.add("on");
      read.replaceChildren(h("div", { class: "head" }, h("h3", {}, link(item.url, item.name)), badge(item.verdict)),
        h("p", {}, item.line || "No description."), ...(item.auto ? [h("p", { class: "sub" }, `${item.auto}. Judged by rules only.`)] : []));
    };
    let first = null;
    for (const cell of Object.values(cells)) {
      const [lo, hi] = band[cell.verdict], n = cell.items.length;
      cell.items.forEach((item, i) => {
        const deg = cell.sector * 60 + 60 * (i + 0.5) / n;
        const [x, y] = at(deg, n === 1 ? (lo + hi) / 2 + (cell.verdict === "download" ? 6 : 0) : i % 2 ? hi : lo + (hi - lo) * 0.2);
        const g = h("svg:g", { class: "blip", role: "button", tabindex: 0, "aria-label": `${item.name}, ${VERDICT[item.verdict]}, ${item.category}` },
          h("svg:circle", { cx: x, cy: y, r: 15, class: "hit" }), glyph(item.verdict, x, y, 1.05));
        g.addEventListener("click", () => choose(item, g));
        g.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); choose(item, g); } });
        svg.append(g);
        if (!first || (item.verdict === "download" && first[0].verdict !== "download")) first = [item, g];
      });
    }
    if (first) choose(...first);
    return [svg, h("ul", { class: "key" }, [["download", "Center: download"], ["try", "Middle: try"], ["wait", "Edge: wait"]].map(([v, t]) =>
      h("li", { class: "v" }, h("svg:svg", { viewBox: "0 0 18 18", "aria-hidden": "true" }, glyph(v)), t))), read];
  }

  // Shown on Today only while something is down.
  function outage() {
    const down = list("status").flatMap((s) => s.down.map((d) => ({ ...d, who: s.name })));
    return down.length ? h("div", { class: "alert", role: "status" }, h("strong", {}, "Having trouble right now"), down.map((d) => h("p", {}, `${d.who}: `, link(d.url, d.title)))) : null;
  }
  function coming() {
    const today = new Date(Date.now() - 864e5).toISOString().slice(0, 10);
    const leaving = {};
    (data.models.retiring || []).forEach((m) => (leaving[new Date(m.on * 1000).toISOString().slice(0, 10)] ||= []).push(m));
    const rows = [...((brief && brief.dates) || []).filter((d) => d.date >= today),
      ...Object.entries(leaving).map(([date, ms]) => ({ date, title: ms.length === 1 ? "Model leaving OpenRouter" : `${ms.length} models leaving OpenRouter`, why: "Switch before this date if you use:", links: ms.map((m) => ({ label: m.name, url: m.url })) }))]
      .sort((a, b) => a.date.localeCompare(b.date));
    return rows.length ? section("Coming up", "Price changes, shutdowns and launches with a date.", more(rows, (d) => h("li", { class: "dated" }, h("span", { class: "num" }, calendar(d.date)), h("div", {}, h("h3", {}, d.title), h("p", {}, d.why), links(d.links))), 4)) : null;
  }
  // One board at a time, picked with buttons.
  function boards() {
    if (!list("arena").length) return null;
    const out = h("div", { "aria-live": "polite" }), box = h("div", { class: "chips" });
    const draw = (b) => out.replaceChildren(
      h("table", { class: "table rank" }, h("thead", {}, h("tr", {}, h("th", {}, "Model"), h("th", {}, "Score"), h("th", {}, b.top[0].cost ? "Cost per task" : "Votes"))),
        h("tbody", {}, b.top.map((m, i) => h("tr", {}, h("td", {}, h("div", { class: "ranking" }, h("span", { class: "place" }, i + 1), h("span", {}, m.name, m.open && h("span", { class: "sub" }, " open")))), h("td", { class: "num" }, m.score), h("td", { class: "num" }, b.top[0].cost ? (m.cost ? money(m.cost) : "") : compact(m.votes)))))),
      b.best_open && b.best_open.place > b.top.length ? h("p", { class: "sub" }, `Best open model: ${b.best_open.name}, number ${b.best_open.place} with ${b.best_open.score}.`) : "",
      h("p", { class: "sub" }, b.top[0].cost ? `Scored on real work sessions up to ${calendar(b.date)}. Higher is better.` : `Votes counted to ${calendar(b.date)}.`));
    data.arena.forEach((b, i) => box.append(h("button", { type: "button", "aria-pressed": String(i === 0), onclick: (e) => { box.querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", String(x === e.currentTarget))); draw(b); } }, b.label)));
    draw(data.arena[0]);
    return section("Leaderboards", null, h("p", { class: "sub" }, "People vote on two answers without knowing which model wrote them. Data from ", link("https://huggingface.co/datasets/lmarena-ai/leaderboard-dataset", "Arena"), ", CC BY 4.0."), box, out);
  }

  // Roblox charts, one at a time.
  function charts() {
    const B = list("roblox");
    if (!B.length) return null;
    const out = h("div", { "aria-live": "polite" }), box = h("div", { class: "chips" });
    const draw = (b) => out.replaceChildren(
      b.note ? h("p", { class: "sub" }, b.note) : "",
      h("table", { class: "table rank" }, h("thead", {}, h("tr", {}, h("th", {}, "Game"), h("th", {}, "Players"), h("th", {}, "Liked"))),
        h("tbody", {}, b.games.map((g, i) => h("tr", {}, h("td", {}, h("div", { class: "ranking" }, h("span", { class: "place" }, i + 1), h("span", {}, link(g.url, g.name), h("div", { class: "sub" }, g.kind)))), h("td", { class: "num" }, compact(g.players)), h("td", { class: "num" }, g.liked == null ? "" : `${g.liked}%`))))),
      b.kinds.length ? h("p", { class: "sub" }, `Most common types in the full list of ${b.of}: ${b.kinds.map(([k, n]) => `${k} (${n})`).join(", ")}.`) : "");
    B.forEach((b, i) => box.append(h("button", { type: "button", "aria-pressed": String(i === 0), onclick: (e) => { box.querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", String(x === e.currentTarget))); draw(b); } }, b.label)));
    draw(B[0]);
    return section("Roblox charts", "Straight from Roblox, updated every hour.", box, out);
  }

  // One row per package, worst first, with the version that fixes everything.
  const RANK = ["critical", "high", "medium", "low", "unknown"];
  const newer = (a, b) => { const x = a.split(/\D+/).map(Number), y = b.split(/\D+/).map(Number); for (let i = 0; i < 4; i++) if ((x[i] || 0) !== (y[i] || 0)) return (x[i] || 0) > (y[i] || 0); return false; };
  function holes(rows) {
    const by = {};
    rows.forEach((a) => (by[a.package.toLowerCase()] ||= []).push(a));
    return Object.values(by).map((all) => ({ name: all[0].package, all, worst: RANK.find((x) => all.some((a) => a.severity === x)) || "unknown", at: Math.max(...all.map((a) => a.at)),
      fix: all.map((a) => a.fixed).filter(Boolean).reduce((m, v) => (!m || newer(v, m) ? v : m), ""), open: all.filter((a) => !a.fixed).length }))
      .sort((a, b) => RANK.indexOf(a.worst) - RANK.indexOf(b.worst) || b.at - a.at);
  }
  const hole = (p) => h("li", {}, h("div", { class: "head" }, h("h3", {}, p.name), h("span", { class: `sev ${p.worst}` }, p.worst)),
    h("p", {}, `${p.fix ? `Update to ${p.fix} or newer.` : ""}${p.open ? ` ${p.open} ${p.open === 1 ? "has" : "have"} no fix yet.` : ""}`.trim()),
    h("details", { class: "holes" }, h("summary", {}, `${p.all.length} ${p.all.length === 1 ? "hole" : "holes"}, newest ${day(p.at)}`), h("ul", { class: "flags" }, p.all.map((a) => h("li", {}, link(a.url, a.title), ` (${a.severity})`)))));
  function pay(s) {
    const rows = s.rows.filter((r) => r.pay).sort((a, b) => b.pay - a.pay), max = Math.max(...rows.map((r) => r.pay));
    return h("table", { class: "bars" }, h("thead", {}, h("tr", {}, h("th", {}, "Skill"), h("th", {}, "Middle salary"), h("th", { class: "num" }, "US$"))),
      h("tbody", {}, rows.map((r) => h("tr", { title: `${r.name}: ${r.pay_posts} posts with pay` }, h("th", { scope: "row" }, r.name), h("td", {}, h("span", { class: "bar" }, h("i", { style: `width:${100 * r.pay / max}%` }))), h("td", { class: "num" }, `${r.pay}K`)))));
  }
  function rare(s) {
    const rows = s.rows.filter((r) => r.have != null && r.posts >= 8).map((r) => ({ ...r, gap: r.share / Math.max(r.have, 100 / s.seekers.posts) })).sort((a, b) => b.gap - a.gap).slice(0, 10);
    return h("table", { class: "table" }, h("thead", {}, h("tr", {}, h("th", {}, "Skill"), h("th", {}, "Jobs asking"), h("th", {}, "People offering"), h("th", {}, "Ratio"))),
      h("tbody", {}, rows.map((r) => h("tr", {}, h("td", {}, r.name), h("td", { class: "num" }, `${r.share}%`), h("td", { class: "num" }, `${r.have}%`), h("td", { class: "num" }, `${r.gap.toFixed(1)}×`)))));
  }

  const VIEWS = {
    today() {
      const talk = [...data.talk].slice(0, 25);
      return [
        outage(),
        h("div", { class: "lead" }, h("h1", {}, brief ? brief.headline : "What is moving in AI")),
        brief ? h("p", { class: "sub" }, `Claude's brief for ${new Date(brief.date + "T12:00").toLocaleDateString("en", { weekday: "long", month: "long", day: "numeric" })}`) : null,
        brief ? h("ul", { class: "list" }, brief.today.map(story)) : waiting("The daily brief"),
        coming(),
        h("p", { class: "door" }, h("a", { href: "#playbook", onclick: (e) => go(e, "playbook") }, "Open the playbook"), " to see how Claude does each kind of task with today's best tools."),
        section("On the radar", "Tap a mark. The closer to the center, the more ready it is to install.", scope()),
        talk.length ? section("What people are talking about", "Top AI posts on Hacker News in the last two days.", more(talk, (t) => h("li", {}, h("h3", {}, link(t.url, t.title)),
          h("p", { class: "links" }, h("span", { class: "sub" }, `${t.points} points`), link(t.talk, `${t.comments} comments`))), 6)) : null,
        data.news.length ? section("From the labs and the press", null, more(data.news, (n) => h("li", {}, h("h3", {}, link(n.url, n.title)), h("p", { class: "sub" }, `${n.from}, ${ago(n.at)}`)), 6)) : null,
        data.papers.length ? section("Papers getting attention", "Most upvoted on Hugging Face.", more(data.papers, (p) => h("li", {}, h("h3", {}, link(p.url, p.title)), h("p", { class: "sub" }, `${p.votes} upvotes`)), 4)) : null,
      ];
    },
    get() {
      const order = Object.keys(VERDICT);
      const rows = [...picks()].sort((a, b) => order.indexOf(a.verdict) - order.indexOf(b.verdict));
      return [
        h("h1", {}, "What to download"),
        h("p", { class: "sub" }, "Claude looked into each of these. The Checked line says how far, so look the project over yourself before you install."),
        rows.length ? h("ul", { class: "list" }, rows.map((p) => {
          const cmd = p.get && !ok(p.get) ? p.get : null;
          const copy = cmd && h("button", { type: "button", onclick: async () => {
            try { await navigator.clipboard.writeText(cmd); copy.textContent = "Copied"; } catch { copy.textContent = "Select it"; }
            setTimeout(() => { copy.textContent = "Copy"; }, 1600);
          } }, "Copy");
          return h("li", {}, h("div", { class: "head" }, h("h3", {}, link(p.url, p.name)), badge(p.verdict)),
            h("p", {}, p.what), h("p", {}, p.why),
            h("dl", {}, [["Good for", (p.helps || []).join(", ")], ["Watch out", p.risk], ["License", p.license], ["Upkeep", p.upkeep], ["Checked", p.checked]]
              .filter((x) => x[1]).map(([k, v]) => [h("dt", {}, k), h("dd", {}, v)])),
            links(p.links),
            cmd ? h("div", { class: "get" }, h("code", { tabindex: 0 }, cmd), copy) : ok(p.get) ? h("div", { class: "get" }, h("a", { class: "btn", href: p.get, target: "_blank", rel: "noopener noreferrer" }, "Open download page")) : null);
        })) : waiting("Picks"),
        (data.models.free || []).length ? section("Free models", "Free to use through OpenRouter, with daily limits. The provider may keep what you send, so leave out anything private.", more(data.models.free, (m) => row(m.name, m.url, [`Reads ${compact(m.context)} tokens`, m.sees.length && `sees ${m.sees.join(", ")}`].filter(Boolean).join(", ")), 6)) : null,
        list("spaces").length ? section("Apps to try in your browser", "Trending on Hugging Face. Nothing to install, but other people run these, so don't upload private files.", more(data.spaces, (m) => row(m.name, m.url, `By ${m.by}, ${compact(m.likes)} likes`, m.about), 6)) : null,
        list("mcp").length ? section("New and updated MCP servers", "They connect Claude and other agents to more tools. Listed in the official registry this week, most starred first. Being listed is not a safety check.", more(data.mcp, (m) => row(m.name, m.url, `${m.repo}, ${compact(m.stars)} stars, ${m.license && m.license !== "NOASSERTION" ? m.license + " license" : "custom or no license"}`, m.about), 6)) : null,
        list("show").length ? section("Fresh projects", "What people built and showed on Hacker News in the last five days.", more(data.show, (t) => h("li", {}, h("h3", {}, link(t.url, t.title)), h("p", { class: "links" }, h("span", { class: "sub" }, `${t.points} points`), link(t.talk, `${t.comments} comments`))), 6)) : null,
      ];
    },
    repos() {
      let kind = "new", cat = "All", text = "";
      const out = h("div", { "aria-live": "polite" });
      const draw = () => {
        const q = text.trim().toLowerCase();
        const rows = data.repos[kind].filter((r) => (cat === "All" || r.category === cat) && (!q || `${r.name} ${r.about} ${r.language || ""}`.toLowerCase().includes(q)));
        out.replaceChildren(...[rows.length ? more(rows, repo, 20) : h("p", { class: "empty" }, "Nothing matches. Clear the search or pick another group.")].flat());
      };
      const chips = (names, get, set) => {
        const box = h("div", { class: "chips" });
        names.forEach(([v, label]) => box.append(h("button", { type: "button", "aria-pressed": String(get() === v), onclick: (e) => {
          set(v); box.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b === e.currentTarget))); draw();
        } }, label)));
        return box;
      };
      const cats = ["All", ...new Set(allRepos().map((r) => r.category))].sort((a, b) => a === "All" ? -1 : b === "All" ? 1 : a.localeCompare(b));
      draw();
      return [
        h("h1", {}, "Fastest growing repos"),
        h("p", { class: "sub" }, `${data.repos.tracked} AI projects checked. Ranked by stars gained per day. These calls come from rules, so nobody has read the project yet.`),
        h("div", { class: "tools" }, h("input", { type: "search", placeholder: "Search repos", "aria-label": "Search repos", oninput: (e) => { text = e.target.value; draw(); } }),
          chips([["new", "New this month"], ["established", "Older"]], () => kind, (v) => { kind = v; }),
          chips(cats.map((c) => [c, c]), () => cat, (v) => { cat = v; })),
        out,
      ];
    },
    meta() {
      return [
        h("h1", {}, "What wins right now"),
        h("p", { class: "sub" }, "The best pick for each job today. Claude writes this, so weigh the Claude picks with that in mind and check the linked scores."),
        brief ? h("ul", { class: "list" }, brief.meta.map((m) => h("li", {}, h("p", { class: "sub" }, m.job), h("h3", {}, m.pick), h("p", {}, m.why),
          h("dl", {}, [["Runner-up", m.runner], ["Replaced", m.replaced]].filter((x) => x[1]).map(([k, v]) => [h("dt", {}, k), h("dd", {}, v)])), links(m.links)))) : waiting("The meta"),
        boards(),
        (data.models.used || []).length ? section("Most used models", "By tokens on OpenRouter in the last week. It shows what developers there really run, which is often what is cheap.", h("ol", { class: "ranked" }, data.models.used.slice(0, 10).map((m) => h("li", {}, link(m.url, m.name))))) : null,
        data.models.trending.length ? section("Open models people are trying", "Trending on Hugging Face.", more(data.models.trending, (m) => h("li", {}, h("h3", {}, link(m.url, m.name)),
          h("p", { class: "sub" }, [m.job, `${compact(m.downloads)} downloads`, m.license && m.license !== "other" ? `${m.license} license` : "custom or no license"].filter(Boolean).join(", "))), 6)) : null,
        data.releases.length ? section("New versions of big tools", null, more(data.releases, (r) => h("li", { }, h("div", { class: "head" }, h("h3", {}, link(r.url, r.name)), h("span", { class: "sub num" }, ago(r.at))), h("p", { class: "sub" }, r.tag)), 6)) : null,
      ];
    },
    skills() {
      const s = data.skills, WAY = { rising: "Rising", steady: "Steady", fading: "Fading" };
      const max = s ? Math.max(...s.rows.flatMap((r) => [r.share, r.usual || 0]), 1) : 1;
      return [
        h("h1", {}, "What to learn next"),
        brief ? h("ul", { class: "list" }, brief.skills.map((k) => h("li", {}, h("div", { class: "head" }, h("h3", {}, k.name), h("span", { class: "num" }, WAY[k.way])), h("p", {}, k.why), links(k.links)))) : waiting("Skill advice"),
        section("What startups are hiring for", null, s ? [
          h("p", { class: "sub" }, `Share of ${s.posts} job posts in `, link(s.url, `Hacker News hiring, ${s.month}`), s.compared ? `. The dark line is the average of the ${s.compared} months before.` : "."),
          h("table", { class: "bars" }, h("thead", {}, h("tr", {}, h("th", {}, "Skill"), h("th", {}, h("span", {}, "Share of posts")), h("th", { class: "num" }, "Now"), h("th", { class: "num" }, "Change"))),
            h("tbody", {}, s.rows.map((r) => h("tr", { title: `${r.name}: ${r.posts} of ${s.posts} posts` }, h("th", { scope: "row" }, r.name),
              h("td", {}, h("span", { class: "bar" }, h("i", { style: `width:${100 * r.share / max}%` }), r.usual != null && h("b", { style: `left:${100 * r.usual / max}%` }))),
              h("td", { class: "num" }, `${r.share}%`), h("td", { class: "num sub" }, r.change == null ? "" : `${r.change > 0 ? "+" : ""}${r.change}`))))),
          h("p", { class: "sub" }, "Change is in percentage points. This is one job board that leans toward startups."),
        ] : waiting("Hiring numbers")),
        s && s.pay ? section("What it pays", `Middle yearly salary in posts that name a skill, from ${s.pay_posts} posts with pay listed over ${s.pay_months} months. All posts together: $${s.pay}K. These are small samples from mostly US startups, so gaps under $10K mean little.`, pay(s)) : null,
        s && s.seekers ? section("Where there is less competition", null,
          h("p", { class: "sub" }, `Employers asking for a skill against people offering it, from ${s.seekers.posts} posts in `, link(s.seekers.url, `Who wants to be hired, ${s.seekers.month}`), ". Job seekers list more skills than job ads do, so compare the rows with each other. A higher ratio means less competition."), rare(s)) : null,
      ];
    },
    market() {
      const P = data.packages;
      const price = (p) => `${money(p[0])} in, ${money(p[1])} out`;
      return [
        h("h1", {}, "The AI business"),
        brief ? h("ul", { class: "list" }, brief.market.map(story)) : waiting("Market news"),
        section("Price changes", "Per million tokens, on OpenRouter, since this radar started watching.", data.models.moves.length ? more(data.models.moves, (m) =>
          h("li", {}, h("div", { class: "head" }, h("h3", {}, link(m.url, m.name)), h("span", { class: "sub num" }, day(m.at))), h("p", {}, `${price(m.from)} → ${price(m.to)}`)), 8)
          : h("p", { class: "empty" }, "No changes seen yet. The first one will be listed here.")),
        data.models.new.length ? section("New models and what they cost", "Dollars per million tokens. Newest first.", h("table", { class: "table" },
          h("thead", {}, h("tr", {}, h("th", {}, "Model"), h("th", {}, "In"), h("th", {}, "Out"), h("th", {}, "Reads"))),
          h("tbody", {}, data.models.new.slice(0, 20).map((m) => h("tr", {}, h("td", {}, link(m.url, m.name), h("div", { class: "sub" }, day(m.at))), h("td", { class: "num" }, money(m.in)), h("td", { class: "num" }, money(m.out)), h("td", { class: "num" }, compact(m.context))))))) : null,
        P.length ? section("Which tools are gaining users", "Downloads in the last 28 days against the 28 before. From npm and PyPI only, so automated installs count and other installers do not.", h("table", { class: "table" },
          h("thead", {}, h("tr", {}, h("th", {}, "Tool"), h("th", {}, "Downloads"), h("th", {}, "Change"))),
          h("tbody", {}, P.map((p) => h("tr", {}, h("td", {}, link(p.url, p.name)), h("td", { class: "num" }, compact(p.last)), h("td", { class: "num" }, `${p.change > 0 ? "+" : ""}${p.change}%`)))))) : null,
        list("products").length ? section("New AI products", "Launched on Product Hunt this week.", more(data.products, (p) => row(p.title, p.url, ago(p.at)), 8)) : null,
      ];
    },
    games() {
      const T = list("game_tools"), N = list("game_news"), tools = (area) => T.filter((r) => r.area === area);
      return [
        h("h1", {}, "Roblox and Blender"),
        h("p", { class: "sub" }, "What people are playing, what Roblox changed, and new tools for making games and 3D models."),
        charts(),
        N.length ? section("News for makers", "Roblox announcements and Blender news.", more(N, (n) => row(n.title, n.url, `${n.from}, ${ago(n.at)}`), 6)) : null,
        ...["Roblox", "Blender"].map((area) => tools(area).length ? section(`${area} tools`, "Fastest growing first. Rules made these calls and nobody has read the project yet. Cheats and projects without a license are left out.", more(tools(area), repo, 6)) : null),
        !T.length && !N.length && !list("roblox").length ? waiting("Game news and tools") : null,
      ];
    },
    safety() {
      const A = list("advisories"), S = list("status");
      return [
        h("h1", {}, "What could bite you"),
        h("p", { class: "sub" }, "Outages, security holes in AI tools, and attacks aimed at people who use them."),
        brief && (brief.safety || []).length ? h("ul", { class: "list" }, brief.safety.map(story)) : null,
        S.length ? section("Is it down?", "Read from each company's own status feed.", h("table", { class: "table" },
          h("thead", {}, h("tr", {}, h("th", {}, "Service"), h("th", {}, "Now"), h("th", {}, "Problems this week"))),
          h("tbody", {}, S.map((x) => h("tr", {}, h("td", {}, link(x.page, x.name), x.down.map((d) => h("div", { class: "sub" }, d.title))), h("td", {}, x.down.length ? h("strong", {}, "Trouble") : "Fine"), h("td", { class: "num" }, x.week)))))) : null,
        A.length ? section("Security holes in AI tools", "From GitHub's reviewed advisories, last 60 days. If you use one of these, update to the fixed version.", more(holes(A), hole, 12)) : null,
        list("safety_news").length ? section("Security news about AI", null, more(data.safety_news, (n) => row(n.title, n.url, `${n.from}, ${ago(n.at)}`), 8)) : null,
      ];
    },
    playbook() {
      const out = h("div", { class: "note", "aria-live": "polite" });
      const names = ["index", "coding", "websites", "games", "research", "writing", "data", "images", "video-audio", "security", "automation", "computer", "downloads", "claude-setup", "changelog"];
      const box = h("div", { class: "chips" }, names.map((n) => h("button", { type: "button", "data-note": n, "aria-pressed": "false", onclick: () => open(n) }, n === "index" ? "Start" : n === "changelog" ? "What changed" : (n[0].toUpperCase() + n.slice(1)).replace("-", " "))));
      async function open(n) {
        box.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.note === n)));
        try {
          const r = await fetch(`data/pack/${n}.md?t=${Math.floor(Date.now() / 6e4)}`);
          if (!r.ok) throw new Error(n);
          out.replaceChildren(...markdown(await r.text(), open));
        } catch { out.replaceChildren(h("p", { class: "empty" }, "This note did not load. Check your connection and tap it again.")); }
      }
      open("index");
      return [h("h1", {}, "The playbook"), h("p", { class: "sub" }, "How Claude should do each kind of task, with today's best tools. It refreshes every hour. The notes also open in Obsidian: ", link("https://github.com/Trialshit24312/kovert-radar/tree/main/playbook", "get the folder"), "."), box, out];
    },
    search() {
      const all = index(), out = h("div", { "aria-live": "polite" });
      const draw = (text) => {
        const words = text.toLowerCase().split(/\s+/).filter(Boolean);
        if (!words.length) { out.replaceChildren(h("p", { class: "empty" }, `Search ${all.length} things: repos, models, apps, MCP servers, news, papers and security alerts.`)); return; }
        const hits = all.filter((x) => words.every((w) => x.key.includes(w))).sort((a, b) => b.title.toLowerCase().includes(words[0]) - a.title.toLowerCase().includes(words[0]));
        out.replaceChildren(...[hits.length ? [h("p", { class: "sub" }, `${hits.length} found`), more(hits, (x) => row(x.title, x.url, x.kind, x.about), 25)] : h("p", { class: "empty" }, "Nothing found. Try one shorter word.")].flat(3));
      };
      const box = h("input", { type: "search", placeholder: "Search everything", "aria-label": "Search everything", oninput: (e) => draw(e.target.value) });
      draw(""); setTimeout(() => box.focus({ preventScroll: true }), 0);
      return [h("h1", {}, "Search"), h("div", { class: "tools" }, box), out];
    },
  };

  function repo(r) {
    const age = Math.max(1, Math.round((data.at - r.created) / 86400));
    let spark = null;
    if (r.trail.length > 3) {
      const lo = Math.min(...r.trail), hi = Math.max(...r.trail), n = r.trail.length - 1;
      const xy = r.trail.map((v, i) => [2 + 84 * i / n, 22 - 18 * (v - lo) / ((hi - lo) || 1)]);
      spark = h("svg:svg", { class: "spark", viewBox: "0 0 90 26", role: "img", "aria-label": `From ${lo} to ${hi} stars` }, h("svg:path", { d: "M" + xy.map((p) => p.map((n) => n.toFixed(1)).join(" ")).join("L") }), h("svg:circle", { cx: xy[n][0], cy: xy[n][1], r: 4 }));
    }
    return h("li", {}, h("details", { class: "repo" },
      h("summary", {}, h("div", { class: "head" }, h("h3", {}, r.name.split("/")[1]), h("span", { class: "num" }, r.growth.per_day == null ? "" : `+${compact(r.growth.per_day)}/day`)),
        h("p", {}, r.about || "No description."), h("div", { class: "meta-line" }, badge(r.verdict.call), h("span", {}, `${r.category}, ${compact(r.stars)} stars`))),
      h("ul", { class: "flags" }, [...r.verdict.bad, ...r.verdict.good].map((f) => h("li", {}, f))),
      h("dl", {}, [["Owner", r.name.split("/")[0]], ["Started", `${age} days ago`], ["Language", r.language], ["Growth", r.growth.per_day == null ? "No trend yet" : `${speed(r)}, ${r.growth.basis}`]].filter((x) => x[1]).map(([k, v]) => [h("dt", {}, k), h("dd", {}, v)])),
      spark, h("div", { class: "links" }, link(r.url, "Open on GitHub"))));
  }

  let current = "today";
  const fromHash = () => { const t = location.hash.slice(1); return VIEWS[t] ? t : "today"; };
  function go(e, t) {
    e.preventDefault();
    try { history.pushState(null, "", "#" + t); } catch { /* embedded page */ }
    current = t; show(true);
  }
  function index() {
    const seen = new Set(), out = [];
    const add = (kind, rows, f) => (rows || []).forEach((r) => {
      const [title, url, about] = f(r);
      if (!title || seen.has(url + title)) return;
      seen.add(url + title); out.push({ kind, title, url, about: about || "", key: `${kind} ${title} ${about || ""}`.toLowerCase() });
    });
    add("Pick", picks(), (p) => [p.name, p.url, `${VERDICT[p.verdict]}. ${p.what}`]);
    add("Repo", allRepos(), (r) => [r.name, r.url, r.about]);
    add("Game tool", data.game_tools, (r) => [r.name, r.url, `${r.area}. ${r.about}`]);
    add("Model", data.models.new, (m) => [m.name, m.url, `${money(m.in)} in, ${money(m.out)} out per million tokens`]);
    add("Free model", data.models.free, (m) => [m.name, m.url]);
    add("Open model", data.models.trending, (m) => [m.name, m.url, m.job]);
    add("App", data.spaces, (m) => [m.name, m.url, m.about]);
    add("MCP server", data.mcp, (m) => [m.name, m.url, m.about]);
    add("New project", data.show, (m) => [m.title, m.url]);
    add("New version", data.releases, (m) => [m.name, m.url, m.tag]);
    add("Security alert", data.advisories, (m) => [m.title, m.url, m.package]);
    add("News", [...data.news, ...list("safety_news"), ...list("game_news")], (m) => [m.title, m.url, m.from]);
    add("Discussion", data.talk, (m) => [m.title, m.url]);
    add("Product", data.products, (m) => [m.title, m.url]);
    add("Paper", data.papers, (m) => [m.title, m.url]);
    return out;
  }

  // Shows the playbook notes. Reads a small part of Markdown and builds text nodes only.
  function markdown(text, open) {
    const inline = (t) => t.split(/(\*\*[^*]+\*\*|\[\[[\w-]+\]\]|\[[^\]]+\]\(https:\/\/[^\s)]+\)|`[^`]+`)/).map((x) => {
      let m;
      if ((m = x.match(/^\*\*(.+)\*\*$/))) return h("strong", {}, m[1]);
      if ((m = x.match(/^\[\[([\w-]+)\]\]$/))) return h("a", { href: "#playbook", onclick: (e) => { e.preventDefault(); open(m[1]); } }, m[1]);
      if ((m = x.match(/^\[(.+)\]\((https:.+)\)$/))) return link(m[2], m[1]);
      if ((m = x.match(/^`(.+)`$/))) return h("code", {}, m[1]);
      return x;
    });
    const out = [];
    let box = null;
    for (const line of text.split("\n")) {
      const item = line.match(/^(?:- |(\d+)\. )(.+)/), head = line.match(/^(#{1,3}) (.+)/);
      if (item) { const tag = item[1] ? "ol" : "ul"; if (!box || box.localName !== tag) out.push(box = h(tag, {})); box.append(h("li", {}, inline(item[2]))); continue; }
      if (!line.trim()) continue;
      box = null;
      if (head) out.push(h(head[1].length === 1 ? "h2" : "h3", {}, head[2]));
      else if (line !== "---") out.push(h("p", {}, inline(line)));
    }
    return out;
  }
  function show(move) {
    const id = current;
    $("tabs").replaceChildren(...TABS.map(([t, label]) => h("a", { href: "#" + t, "aria-current": t === id ? "page" : null, onclick: (e) => go(e, t) }, label)));
    document.title = (id === "today" ? "" : ({ search: "Search", playbook: "Playbook" }[id] || TABS.find(([t]) => t === id)[1]) + ", ") + "Kovert Radar";
    $("find").setAttribute("aria-current", id === "search" ? "page" : "false");
    $("view").replaceChildren(...jumps(VIEWS[id]().flat(9).filter(Boolean)));
    if (move) { scrollTo(0, 0); if (id !== "search") $("view").focus({ preventScroll: true }); }
  }
  function health() {
    const late = Date.now() / 1000 - data.at > 3 * 3600;
    $("stamp").textContent = `Updated ${ago(data.at)}${late ? ", running late" : ""}`;
    $("sources").replaceChildren(h("dl", {}, data.sources.map((s) => [h("dt", {}, s.name), h("dd", {}, s.error ? (s.ok_at ? `Not answering. Showing data from ${ago(s.ok_at)}` : "Not answering yet") : ago(s.ok_at))])));
  }
  async function load() {
    const get = async (f) => { const r = await fetch(`data/${f}?t=${Math.floor(Date.now() / 6e4)}`); if (!r.ok) throw new Error(f); return r.json(); };
    const given = window.__RADAR__;
    if (given) { data = given.data; brief = given.brief; }
    else {
      const [d, b] = await Promise.allSettled([get("latest.json"), get("brief.json")]);
      if (d.status === "rejected") throw d.reason;
      data = d.value; brief = b.status === "fulfilled" ? b.value : null;
    }
  }
  $("find").addEventListener("click", (e) => { if (data) go(e, "search"); });
  load().then(() => { current = fromHash(); show(); health(); for (const e of ["popstate", "hashchange"]) addEventListener(e, () => { if (fromHash() !== current) { current = fromHash(); show(true); } }); setInterval(health, 6e4); })
    .catch(() => { $("stamp").textContent = "Offline"; $("view").replaceChildren(h("p", { class: "empty" }, "The data did not load. Check your connection, then reload the page."), h("button", { type: "button", onclick: () => location.reload() }, "Reload")); });
})();
