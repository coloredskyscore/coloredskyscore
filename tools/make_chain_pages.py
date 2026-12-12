#!/usr/bin/env python3
"""Write one static page per rated chain: coloredskyscore.com/<slug>/.

Each page is a real, readable page (so search engines and AI crawlers can
index it): both ratings with tier names, gate results, category scores,
the summary, key findings and watch items, read from data/board.json and
data/chains/<slug>.json. A button opens the interactive chain view inside
index.html (/#chain=<slug>). Category weights are never written.

Share links (the chain view's Copy link and Share on X) point at
/<slug>/#open. Crawlers never send the fragment, so X and search engines
read this static page and its Open Graph tags; a browser that arrives with
#open is sent straight on to the interactive view. Without #open (search
results, typed URLs) the page stays put, so indexing is unchanged.

Because the pages now carry scores, re-run this after ANY rating change,
together with make_seo_files.py:

    python3 tools/make_chain_pages.py && python3 tools/make_seo_files.py

Only chains listed in data/board.json get a page; existing pages are
overwritten.
"""
import html
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://coloredskyscore.com"
FONTS = ("https://fonts.googleapis.com/css2?family=Source+Serif+4:opsz,wght@8..60,400;8..60,600"
         "&family=Hanken+Grotesk:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap")
GATE_LABELS = {
    "quantum_resistance": "Quantum Resistance",
    "regulatory_clarity": "Regulatory Clarity",
    "security_posture": "Security Posture",
    "deterministic_finality": "Deterministic Finality",
    "programmability_tier": "Programmability Tier",
    "operational_reliability": "Operational Reliability",
}
GATE_ORDER = {
    "tradfi": ["quantum_resistance", "regulatory_clarity", "security_posture"],
    "ai": ["deterministic_finality", "programmability_tier", "operational_reliability"],
}
AXIS_TITLE = {"tradfi": "TradFi rating", "ai": "AI readiness rating"}
AXIS_ASK = {
    "tradfi": "Can an institution hold and use it today?",
    "ai": "Can an autonomous AI agent safely transact on it today?",
}

CSS = """
:root{--bg:#0B1220;--panel:#111A2C;--fg:#F4F1E9;--fg2:#B7BCC6;--fg3:#8E96A3;--line:#1F2B40;--accent:#C2A268;
--b0:#56A374;--b1:#A6B45A;--b2:#D2A94F;--b3:#CD8351;--b4:#C0655C;
--serif:'Source Serif 4',Georgia,serif;--sans:'Hanken Grotesk',system-ui,sans-serif;--mono:'IBM Plex Mono',ui-monospace,monospace}
@media (prefers-color-scheme: light){:root{--bg:#F4F1E9;--panel:#EBE6D8;--fg:#191B1F;--fg2:#3A3F47;--fg3:#5B616B;--line:#DDD7C7;--accent:#7A5E33;
--b0:#3D7D57;--b1:#6E7E38;--b2:#9A7A2E;--b3:#A85E30;--b4:#9A473F}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font-family:var(--sans);font-size:16px;line-height:1.6}
a{color:var(--accent);text-decoration:none}
.wrap{max-width:880px;margin:0 auto;padding:0 24px}
header{border-bottom:1px solid var(--line)}header .wrap{display:flex;justify-content:space-between;align-items:center;height:64px}
.brand{color:var(--fg);font-family:var(--serif);font-size:20px}.brand i{color:var(--fg2)}.brand sup{color:var(--accent);font-size:11px}
.nav{display:flex;gap:20px;font-size:14px}.nav a{color:var(--fg2)}
.kicker{font-family:var(--mono);font-size:12px;letter-spacing:.2em;text-transform:uppercase;color:var(--accent);margin-top:40px;display:block}
h1{font-family:var(--serif);font-weight:600;font-size:40px;line-height:1.15;margin:10px 0 16px}
h1 .cash{font-family:var(--mono);font-size:20px;color:var(--accent);font-weight:400;margin-left:8px}
h2{font-family:var(--serif);font-weight:600;font-size:24px;margin:40px 0 12px}
.lede{color:var(--fg2);font-size:17px}
.scores{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin:28px 0}
.score{background:var(--panel);border:1px solid var(--line);padding:20px}
.score .ax{font-family:var(--mono);font-size:11px;letter-spacing:.18em;text-transform:uppercase;color:var(--accent)}
.score .ask{color:var(--fg3);font-size:14px;margin:4px 0 10px}
.score .num{font-family:var(--serif);font-size:56px;line-height:1;font-weight:600}
.score .tier{display:inline-block;margin-left:10px;font-family:var(--mono);font-size:13px;padding:2px 8px;border:1px solid currentColor;vertical-align:middle}
.score .cap{font-size:14px;color:var(--fg2);margin-top:10px}
.t0{color:var(--b0)}.t1{color:var(--b1)}.t2{color:var(--b2)}.t3{color:var(--b3)}.t4{color:var(--b4)}
table{width:100%;border-collapse:collapse;font-size:15px;margin-bottom:8px}
th,td{text-align:left;padding:7px 6px;border-bottom:1px solid var(--line)}th{font-weight:600;color:var(--fg2);font-size:13px}
td.n{font-family:var(--mono);text-align:right;width:70px}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:24px}
ul{padding-left:20px}li{margin-bottom:10px;color:var(--fg2)}
.cta{display:inline-block;margin:8px 0 0;padding:10px 16px;border:1px solid var(--accent);font-family:var(--mono);font-size:14px}
.meta{font-family:var(--mono);font-size:12px;color:var(--fg3);margin-top:8px}
footer{border-top:1px solid var(--line);margin-top:56px}footer .wrap{padding:24px;font-family:var(--mono);font-size:12px;color:var(--fg3);display:flex;gap:20px;flex-wrap:wrap}
footer a{color:var(--fg3)}
@media (hover:hover){a:hover{color:var(--fg)}.nav a:hover{color:var(--fg)}}
@media (max-width:720px){h1{font-size:30px}.scores,.cols{grid-template-columns:1fr}.nav{display:none}.score .num{font-size:46px}}
"""


def e(s):
    return html.escape(str(s), quote=True)


def tier(board, axis, code):
    for i, t in enumerate(board["tiers"][axis]):
        if t["code"] == code:
            return i, t["name"]
    return 2, code


def score_block(board, axis, row, d):
    i, name = tier(board, axis, row[f"{axis}_tier"])
    cap = (d.get(axis) or {}).get("binding_cap") or {}
    cap_html = f'<div class="cap">Gate-capped: {e(cap["short_note"])}</div>' if row[f"{axis}_capped"] and cap.get("short_note") else (
        '<div class="cap">Gate-capped.</div>' if row[f"{axis}_capped"] else "")
    return (f'<div class="score"><div class="ax">{AXIS_TITLE[axis]}</div><div class="ask">{AXIS_ASK[axis]}</div>'
            f'<span class="num t{i}">{row[f"{axis}_score"]}</span><span class="tier t{i}">{e(row[f"{axis}_tier"])} · {e(name)}</span>'
            f'{cap_html}</div>')


def gates_and_categories(board, axis, d):
    a = d.get(axis) or {}
    gates = a.get("gates") or {}
    rows = "".join(f'<tr><td>{GATE_LABELS[k]}</td><td class="n">{e(gates[k]).capitalize()}</td></tr>'
                   for k in GATE_ORDER[axis] if k in gates) or '<tr><td colspan="2">Not yet recorded</td></tr>'
    out = f'<h3>{AXIS_TITLE[axis]}: gates</h3><table><tbody>{rows}</tbody></table>'
    cats = a.get("categories") or {}
    if cats and a.get("categories_verified"):
        crow = "".join(f'<tr><td>{e(lab["label"])}</td><td class="n">{cats[lab["key"]]}</td></tr>'
                       for lab in board["category_labels"][axis] if lab["key"] in cats)
        out += f'<h3>{AXIS_TITLE[axis]}: categories</h3><table><tbody>{crow}</tbody></table>'
    return f"<div>{out}</div>"


def bullets(items):
    return "<ul>" + "".join(f"<li>{e(x)}</li>" for x in items) + "</ul>" if items else ""


def page(board, row, d):
    slug, name, cash = row["slug"], row["name"], row["cashtag"]
    _, tf_name = tier(board, "tradfi", row["tradfi_tier"])
    _, ai_name = tier(board, "ai", row["ai_tier"])
    title = f"{name} ({cash}) crypto rating: TradFi {row['tradfi_score']}, AI {row['ai_score']} · coloredsky score"
    desc = (f"{name} rates {row['tradfi_score']} ({tf_name}) for institutional adoption and {row['ai_score']} "
            f"({ai_name}) for AI agent readiness. Fundamentals-only crypto ratings with gates, categories and key "
            "findings. No hype, no price targets.")
    url = f"{SITE}/{slug}/"
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebPage", "@id": url, "url": url, "name": title, "description": desc,
         "dateModified": row["last_updated"], "isPartOf": {"@id": SITE + "/#site"},
         "about": {"@type": "Thing", "name": f"{name} ({cash})"},
         "publisher": {"@type": "Organization", "@id": SITE + "/#org", "name": "coloredsky score", "url": SITE + "/"}},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "coloredsky score", "item": SITE + "/"},
            {"@type": "ListItem", "position": 2, "name": f"{name} rating", "item": url}]},
    ]}
    ld_json = json.dumps(ld, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    tf_kf = (d.get("tradfi") or {}).get("key_findings") or []
    ai_kf = (d.get("ai") or {}).get("key_findings") or []
    split = row["divergence"]
    split_txt = ("Both ratings are level." if split == 0 else
                 f"The TradFi rating is {abs(split)} points {'above' if split > 0 else 'below'} the AI readiness rating.")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<script>if(location.hash==='#open')location.replace('/#chain={e(slug)}');</script>
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="coloredsky score">
<meta property="og:title" content="{e(name)} ({e(cash)}) · coloredsky score">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE}/og_image.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:site" content="@thecoloredsky">
<meta name="twitter:title" content="{e(name)} ({e(cash)}) · coloredsky score">
<meta name="twitter:description" content="{e(desc)}">
<meta name="twitter:image" content="{SITE}/og_image.png">
<meta name="theme-color" content="#0B1220">
<link rel="icon" type="image/svg+xml" href="/favicon.svg">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS}">
<script type="application/ld+json">{ld_json}</script>
<style>{CSS}</style>
</head>
<body>
<header><div class="wrap">
<a class="brand" href="/"><b>coloredsky</b> <i>score</i><sup>™</sup></a>
<nav class="nav"><a href="/">All ratings</a><a href="/ratings.html">How ratings work</a><a href="/quantum/">Quantum</a></nav>
</div></header>
<main class="wrap">
<span class="kicker">Crypto rating · fundamentals only</span>
<h1>{e(name)}<span class="cash">{e(cash)}</span></h1>
<div class="scores">{score_block(board, "tradfi", row, d)}{score_block(board, "ai", row, d)}</div>
<p class="lede">{e(d.get("executive_summary") or "")}</p>
<p>{split_txt} <a class="cta" href="/#chain={e(slug)}">Open the interactive rating →</a></p>
<p class="meta">Last rating change {e(row["last_updated"])} · last reviewed {e(row.get("last_reviewed") or row["last_updated"])} · TradFi framework {e(board["meta"]["tradfi_framework_version"])} · AI framework {e(board["meta"]["ai_framework_version"])}</p>
<h2>TradFi key findings</h2>{bullets(tf_kf)}
<h2>AI readiness key findings</h2>{bullets(ai_kf)}
<h2>Gates and categories</h2>
<p>Three pass, partial or fail gates come first on each rating, and a partial or failed gate caps it. Nine categories then score what is live on mainnet today.</p>
<div class="cols">{gates_and_categories(board, "tradfi", d)}{gates_and_categories(board, "ai", d)}</div>
{"<h2>What could move the rating</h2>" + bullets(d.get("watch_items") or []) if d.get("watch_items") else ""}
</main>
<footer><div class="wrap">
<span>Fundamentals only. Not financial advice.</span>
<a href="/">All crypto ratings</a><a href="/ratings.html">How ratings work</a><a href="/constitution.html">Project constitution</a><a href="https://x.com/thecoloredsky" rel="noopener">@thecoloredsky</a>
<span>© 2026 coloredsky score™</span>
</div></footer>
</body>
</html>
"""


def main():
    with open(os.path.join(ROOT, "data", "board.json"), encoding="utf-8") as f:
        board = json.load(f)
    written = []
    for row in board["chains"]:
        slug = row["slug"]
        if not slug.isalnum() or slug in ("data", "tools"):
            raise SystemExit(f"refusing unsafe slug: {slug!r}")
        with open(os.path.join(ROOT, "data", "chains", f"{slug}.json"), encoding="utf-8") as f:
            d = json.load(f)
        os.makedirs(os.path.join(ROOT, slug), exist_ok=True)
        with open(os.path.join(ROOT, slug, "index.html"), "w", encoding="utf-8") as f:
            f.write(page(board, row, d))
        written.append(slug)
    print(f"wrote {len(written)} chain pages: {', '.join(written)}")


if __name__ == "__main__":
    main()
