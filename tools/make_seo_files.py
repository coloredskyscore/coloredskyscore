#!/usr/bin/env python3
"""Write the files search engines and AI crawlers read, from data/board.json
and data/chains/<slug>.json. Run from the repo root after any rating change
(together with make_chain_pages.py):

    python3 tools/make_seo_files.py

Writes or refreshes:
  robots.txt     - lets every crawler in, names the AI crawlers explicitly
  sitemap.xml    - home, the static pages and every chain page
  llms.txt       - plain-text summary and current ratings table for LLMs
  llms-full.txt  - the same plus each chain's summary, findings and watch items
  index.html     - three generated blocks between <!-- SEO:<NAME>:BEGIN/END -->
                   markers: JSON-LD in <head>, a plain HTML ratings table that
                   the page's script replaces with the Rankings view, and the
                   footer's list of rated chains.

Never writes category weights (proprietary) anywhere.
"""
import html
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://coloredskyscore.com"
STATIC_PAGES = [
    ("/", "weekly"),
    ("/ratings.html", "monthly"),
    ("/constitution.html", "yearly"),
    ("/quantum/", "weekly"),
    ("/live/", "daily"),
]
AI_CRAWLERS = [
    "GPTBot", "OAI-SearchBot", "ChatGPT-User",
    "ClaudeBot", "Claude-SearchBot", "Claude-User",
    "PerplexityBot", "Perplexity-User",
    "Google-Extended", "Applebot-Extended", "CCBot",
    "Bytespider", "Meta-ExternalAgent", "DuckAssistBot", "MistralAI-User",
]
GATE_LABELS = {
    "quantum_resistance": "Quantum Resistance",
    "regulatory_clarity": "Regulatory Clarity",
    "security_posture": "Security Posture",
    "deterministic_finality": "Deterministic Finality",
    "programmability_tier": "Programmability Tier",
    "operational_reliability": "Operational Reliability",
}


def load(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        return json.load(f)


def write(path, text):
    with open(os.path.join(ROOT, path), "w", encoding="utf-8") as f:
        f.write(text)


def tier_name(board, axis, code):
    for t in board["tiers"][axis]:
        if t["code"] == code:
            return t["name"]
    return code


def ranked(board):
    return sorted(board["chains"], key=lambda c: (-c["tradfi_score"], -c["ai_score"], c["name"]))


def robots():
    lines = ["# coloredsky score: every crawler is welcome, including AI assistants.", ""]
    for bot in AI_CRAWLERS:
        lines += [f"User-agent: {bot}", "Allow: /", ""]
    lines += ["User-agent: *", "Allow: /", "", f"Sitemap: {SITE}/sitemap.xml", ""]
    return "\n".join(lines)


def sitemap(board):
    last = board["meta"]["last_updated"]
    urls = [(SITE + p, last, freq) for p, freq in STATIC_PAGES]
    for c in ranked(board):
        urls.append((f"{SITE}/{c['slug']}/", c.get("last_reviewed") or c["last_updated"], "monthly"))
    body = "".join(
        f"  <url><loc>{html.escape(u)}</loc><lastmod>{d}</lastmod><changefreq>{f}</changefreq></url>\n"
        for u, d, f in urls
    )
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + body + "</urlset>\n")


def ratings_table_md(board):
    rows = ["| Chain | TradFi rating | AI readiness rating | Split (TradFi minus AI) | Page |",
            "|---|---|---|---|---|"]
    for c in ranked(board):
        tf = f"{c['tradfi_score']} {tier_name(board, 'tradfi', c['tradfi_tier'])}" + (" (gate-capped)" if c["tradfi_capped"] else "")
        ai = f"{c['ai_score']} {tier_name(board, 'ai', c['ai_tier'])}" + (" (gate-capped)" if c["ai_capped"] else "")
        rows.append(f"| {c['name']} ({c['cashtag']}) | {tf} | {ai} | {c['divergence']:+d} | {SITE}/{c['slug']}/ |")
    return "\n".join(rows)


def llms_header(board):
    m = board["meta"]
    tf = ", ".join(f"{t['name']} {t['min']}+" if t['min'] else f"{t['name']} below {board['tiers']['tradfi'][-2]['min']}" for t in board["tiers"]["tradfi"])
    ai = ", ".join(f"{t['name']} {t['min']}+" if t['min'] else f"{t['name']} below {board['tiers']['ai'][-2]['min']}" for t in board["tiers"]["ai"])
    return f"""# coloredsky score

> Independent crypto ratings scored on documented fundamentals only. Every blockchain gets two separate 0-100 ratings that are never blended: institutional adoption (TradFi) and readiness for autonomous AI agents (AI). No hype, no price targets, not financial advice.

Created by @thecoloredsky on X. {m['chains_scored']} chains rated. Ratings last changed {m['last_updated']}. TradFi framework {m['tradfi_framework_version']}, AI framework {m['ai_framework_version']}.

## How the ratings work

- TradFi asks whether an institution can hold and use the asset today. AI asks whether an autonomous agent can safely transact on the chain today.
- Each rating has three pass/partial/fail gates (TradFi: Quantum Resistance, Regulatory Clarity, Security Posture; AI: Deterministic Finality, Programmability Tier, Operational Reliability). A partial or failed gate caps the rating; "gate-capped" means the chain would rate higher without that cap.
- Each rating then scores nine categories. Only features live on mainnet today count; testnet features, roadmaps, price and sentiment earn nothing.
- TradFi tiers: {tf}.
- AI tiers: {ai}.
- The split (TradFi minus AI) shows where the two ratings disagree.

## Current ratings

{ratings_table_md(board)}

## Pages

- [Home: map and rankings]({SITE}/): every rated chain on a TradFi x AI map, ranked by several lenses
- [How ratings work]({SITE}/ratings.html): tiers, gates and what each category measures
- [Project constitution]({SITE}/constitution.html): mission, principles and how methodology changes are decided
- [Quantum readiness]({SITE}/quantum/): where each rated chain stands on post-quantum security and the dates teams have published
- [Live]({SITE}/live/): each chain's block heartbeat on one clock (presentation data, not part of any rating)
- [Ratings data (JSON)]({SITE}/data/board.json): machine-readable board; per-chain detail at {SITE}/data/chains/<slug>.json
- [Full text for LLMs]({SITE}/llms-full.txt): this file plus every chain's summary, key findings and watch items
"""


def chain_full(board, c, d):
    out = [f"## {c['name']} ({c['cashtag']})", "",
           f"Page: {SITE}/{c['slug']}/", "",
           f"- TradFi rating: {c['tradfi_score']} ({tier_name(board, 'tradfi', c['tradfi_tier'])})" + (" gate-capped" if c["tradfi_capped"] else ""),
           f"- AI readiness rating: {c['ai_score']} ({tier_name(board, 'ai', c['ai_tier'])})" + (" gate-capped" if c["ai_capped"] else ""),
           f"- Split: {c['divergence']:+d}. Last rating change: {c['last_updated']}.", ""]
    for axis, label in (("tradfi", "TradFi"), ("ai", "AI")):
        g = d.get(axis, {}).get("gates", {})
        if g:
            out.append(f"{label} gates: " + "; ".join(f"{GATE_LABELS.get(k, k)} {v}" for k, v in g.items()) + ".")
        cap = d.get(axis, {}).get("binding_cap")
        if cap and cap.get("short_note"):
            out.append(f"{label} cap: {cap['short_note']}")
    out.append("")
    if d.get("executive_summary"):
        out += [d["executive_summary"], ""]
    for axis, label in (("tradfi", "TradFi key findings"), ("ai", "AI key findings")):
        kf = d.get(axis, {}).get("key_findings") or []
        if kf:
            out.append(f"{label}:")
            out += [f"- {x}" for x in kf]
            out.append("")
    if d.get("watch_items"):
        out.append("Watch items:")
        out += [f"- {x}" for x in d["watch_items"]]
        out.append("")
    return "\n".join(out)


def jsonld(board):
    m = board["meta"]
    graph = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "Organization", "@id": SITE + "/#org", "name": "coloredsky score",
             "url": SITE + "/", "logo": SITE + "/favicon.svg",
             "sameAs": ["https://x.com/thecoloredsky"]},
            {"@type": "WebSite", "@id": SITE + "/#site", "name": "coloredsky score",
             "url": SITE + "/", "publisher": {"@id": SITE + "/#org"},
             "description": "Independent crypto ratings scored on documented fundamentals: a TradFi (institutional adoption) rating and an AI agent readiness rating for each blockchain."},
            {"@type": "Dataset", "name": "coloredsky score blockchain ratings",
             "description": f"TradFi and AI readiness ratings (0-100, five tiers each) for {m['chains_scored']} blockchains, scored on documented fundamentals with pass/partial/fail gates and nine categories per rating. No price targets.",
             "url": SITE + "/", "creator": {"@id": SITE + "/#org"},
             "dateModified": m["last_updated"], "isAccessibleForFree": True,
             "keywords": ["crypto ratings", "blockchain ratings", "crypto fundamentals", "institutional adoption", "AI agents", "quantum readiness"],
             "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": SITE + "/data/board.json"},
                              {"@type": "DataDownload", "encodingFormat": "text/plain", "contentUrl": SITE + "/llms.txt"}]},
        ],
    }
    return '<script type="application/ld+json">\n' + json.dumps(graph, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + "\n</script>"


def static_table(board):
    rows = []
    for c in ranked(board):
        e = html.escape
        rows.append(
            f'<tr><td><a href="/{e(c["slug"])}/">{e(c["name"])}</a> <span class="tag">{e(c["cashtag"])}</span></td>'
            f'<td>{c["tradfi_score"]} {e(tier_name(board, "tradfi", c["tradfi_tier"]))}</td>'
            f'<td>{c["ai_score"]} {e(tier_name(board, "ai", c["ai_tier"]))}</td></tr>')
    return ('<table class="seo-table"><caption>Current crypto ratings, ranked by TradFi rating</caption>'
            '<thead><tr><th>Chain</th><th>TradFi rating</th><th>AI readiness rating</th></tr></thead><tbody>'
            + "".join(rows) + "</tbody></table>")


def footer_chains(board):
    links = " ".join(f'<a href="/{html.escape(c["slug"])}/">{html.escape(c["name"])}</a>'
                     for c in sorted(board["chains"], key=lambda c: c["name"].lower()))
    return f'<nav class="foot-chains" aria-label="Rated chains"><span>Rated chains</span> {links}</nav>'


def replace_block(text, name, content):
    pat = re.compile(rf"(<!-- SEO:{name}:BEGIN -->).*?(<!-- SEO:{name}:END -->)", re.S)
    if not pat.search(text):
        raise SystemExit(f"index.html is missing the SEO:{name} markers")
    return pat.sub(lambda m: m.group(1) + content + m.group(2), text)


def main():
    board = load("data/board.json")
    for c in board["chains"]:
        if not c["slug"].isalnum():
            raise SystemExit(f"refusing unsafe slug: {c['slug']!r}")
    write("robots.txt", robots())
    write("sitemap.xml", sitemap(board))
    header = llms_header(board)
    write("llms.txt", header)
    parts = [header, "## Chain detail", ""]
    for c in ranked(board):
        parts.append(chain_full(board, c, load(f"data/chains/{c['slug']}.json")))
    write("llms-full.txt", "\n".join(parts))
    idx = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    idx = replace_block(idx, "JSONLD", jsonld(board))
    idx = replace_block(idx, "TABLE", static_table(board))
    idx = replace_block(idx, "FOOTER", footer_chains(board))
    write("index.html", idx)
    print(f"wrote robots.txt, sitemap.xml, llms.txt, llms-full.txt and index.html blocks for {len(board['chains'])} chains")


if __name__ == "__main__":
    main()
