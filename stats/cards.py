"""Draws the profile's stat cards in the Scarlett16 look (the site's HUD panels) from the GitHub GraphQL API.

  GITHUB_TOKEN=... python3 stats/cards.py <out dir>

Writes stats.svg, languages.svg and scarlett16.svg. Standard library only, so it runs on a bare Actions runner.
Text is set in Audiowide, IBM Plex Sans and JetBrains Mono from stats/fonts.css (SIL OFL 1.1 subsets, licences in stats/).
"""
import datetime
import html
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LOGIN = os.environ.get("PROFILE_LOGIN") or os.environ.get("GITHUB_REPOSITORY_OWNER") or "13flixzy12"
PROJECT = os.environ.get("PROFILE_PROJECT", "Scarlett16")
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "out")

WIDE = "'Audiowide', 'Segoe UI', Arial, sans-serif"
SANS = "'IBM Plex Sans', 'Segoe UI', Arial, sans-serif"
MONO = "'JetBrains Mono', Consolas, monospace"
RAMP = ["#7A2CF5", "#B01FC4", "#F01F5A", "#FF3B2F"]
LANG_COLORS = ["#F01F5A", "#7A2CF5", "#C070FF", "#FF3B2F", "#B01FC4", "#FF8FB0"]
OTHER = "#6B5470"
STRIP = 32


def gql(query, variables=None):
    if os.environ.get("CARDS_VIA_GH"):  # local test: let the gh CLI make the request with its own login
        import subprocess
        payload = json.dumps({"query": query, "variables": variables or {}})
        body = json.loads(subprocess.run(["gh", "api", "graphql", "--input", "-"], input=payload, capture_output=True,
                                         text=True, encoding="utf-8", check=True).stdout)
        if body.get("errors"):
            sys.exit(f"GraphQL errors: {body['errors']}")
        return body["data"]
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        sys.exit("GITHUB_TOKEN is not set")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables or {}}).encode(),
        headers={"Authorization": f"bearer {token}", "User-Agent": "profile-stat-cards"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        body = json.load(r)
    if body.get("errors"):
        sys.exit(f"GraphQL errors: {body['errors']}")
    return body["data"]


def fetch():
    user = gql("""query($login: String!) { user(login: $login) {
      createdAt
      pullRequests { totalCount }
      issues { totalCount }
      repositoriesContributedTo(first: 1, contributionTypes: [COMMIT, ISSUE, PULL_REQUEST, REPOSITORY]) { totalCount }
      repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) { nodes {
        stargazerCount
        languages(first: 20, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name } } }
      } }
    } }""", {"login": LOGIN})["user"]
    # commits of every year since the account was made: contributionsCollection spans one year at most
    first = int(user["createdAt"][:4])
    now = datetime.datetime.now(datetime.timezone.utc)
    parts = [f'y{y}: contributionsCollection(from: "{y}-01-01T00:00:00Z", to: "{min(y + 1, now.year + 1)}-01-01T00:00:00Z") '
             f'{{ totalCommitContributions }}' for y in range(first, now.year + 1)]
    years = gql(f'query($login: String!) {{ user(login: $login) {{ {" ".join(parts)} }} }}', {"login": LOGIN})["user"]
    project = gql("""query($owner: String!, $name: String!) { repository(owner: $owner, name: $name) {
      description homepageUrl stargazerCount forkCount url
      latestRelease { tagName }
      licenseInfo { spdxId }
    } }""", {"owner": LOGIN, "name": PROJECT})["repository"]
    langs = {}
    for repo in user["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
    return {
        "stars": sum(r["stargazerCount"] for r in user["repositories"]["nodes"]),
        "commits": sum(v["totalCommitContributions"] for v in years.values()),
        "prs": user["pullRequests"]["totalCount"],
        "issues": user["issues"]["totalCount"],
        "contributed": user["repositoriesContributedTo"]["totalCount"],
        "langs": sorted(langs.items(), key=lambda kv: -kv[1]),
        "project": project,
        "date": now.strftime("%Y-%m-%d"),
    }


def esc(s):
    return html.escape(str(s), quote=True)


def num(n):
    return f"{n:,}".replace(",", "\u2009")


def hud_shape(x, y, w, h):
    """The site's .hud outline: 4 px corners on the left, 10 px on the right."""
    return (f"M{x + 4:g} {y:g}H{x + w - 10:g}A10 10 0 0 1 {x + w:g} {y + 10:g}V{y + h - 10:g}A10 10 0 0 1 {x + w - 10:g} {y + h:g}"
            f"H{x + 4:g}A4 4 0 0 1 {x:g} {y + h - 4:g}V{y + 4:g}A4 4 0 0 1 {x + 4:g} {y:g}Z")


def card(w, h, title, right, body, label, extra_defs=""):
    """A HUD panel as a whole picture: dark glass with a violet glow top left and a scarlet one bottom right,
    a gradient title row with its title in Audiowide capitals, a glowing bar down the left, a thin light edge."""
    fonts = (HERE / "fonts.css").read_text(encoding="utf-8").strip()
    shape = hud_shape(0, 0, w, h)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(label)}">
<title>{esc(label)}</title>
<defs>
<style>{fonts}</style>
<clipPath id="hud"><path d="{shape}"/></clipPath>
<radialGradient id="violet" cx="0.06" cy="0.1" r="0.7"><stop offset="0" stop-color="#7A2CF5" stop-opacity="0.26"/><stop offset="1" stop-color="#7A2CF5" stop-opacity="0"/></radialGradient>
<radialGradient id="ember" cx="0.98" cy="0.95" r="0.75"><stop offset="0" stop-color="#F01F5A" stop-opacity="0.22"/><stop offset="1" stop-color="#F01F5A" stop-opacity="0"/></radialGradient>
<linearGradient id="strip" x1="0" x2="1"><stop offset="0" stop-color="#7A2CF5" stop-opacity="0.5"/><stop offset="0.333" stop-color="#B01FC4" stop-opacity="0.42"/><stop offset="0.667" stop-color="#F01F5A" stop-opacity="0.48"/><stop offset="1" stop-color="#FF3B2F" stop-opacity="0.4"/></linearGradient>
<linearGradient id="bar" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#7A2CF5"/><stop offset="0.35" stop-color="#B01FC4"/><stop offset="0.7" stop-color="#F01F5A"/><stop offset="1" stop-color="#FF3B2F"/></linearGradient>
<filter id="barglow" x="-600%" y="-10%" width="1300%" height="120%"><feGaussianBlur stdDeviation="5"/></filter>
<filter id="glow" x="-10%" y="-80%" width="120%" height="260%"><feGaussianBlur in="SourceAlpha" stdDeviation="4" result="b"/><feFlood flood-color="#FF5A78" flood-opacity="0.6"/><feComposite in2="b" operator="in" result="g"/><feMerge><feMergeNode in="g"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
{extra_defs}
</defs>
<g clip-path="url(#hud)">
<rect width="{w}" height="{h}" fill="#0C040A"/>
<rect width="{w}" height="{h}" fill="url(#violet)"/>
<rect width="{w}" height="{h}" fill="url(#ember)"/>
<rect width="{w}" height="{STRIP}" fill="url(#strip)"/>
<rect y="{STRIP - 1}" width="{w}" height="1" fill="#FFFFFF" fill-opacity="0.18"/>
<rect y="1" width="{w}" height="1" fill="#FFFFFF" fill-opacity="0.18"/>
<rect x="1" width="3" height="{h}" fill="#F01F5A" filter="url(#barglow)" opacity="0.8"/>
<rect x="1" width="3" height="{h}" fill="url(#bar)"/>
</g>
<path d="{hud_shape(0.5, 0.5, w - 1, h - 1)}" fill="none" stroke="#FFFFFF" stroke-opacity="0.12"/>
<text x="18" y="21" font-family="{WIDE}" font-size="13" letter-spacing="0.8" fill="#FFFFFF" filter="url(#glow)">{esc(title.upper())}</text>
<text x="{w - 15}" y="21" font-family="{MONO}" font-size="11" fill="#FFFFFF" fill-opacity="0.72" text-anchor="end">{esc(right)}</text>
{body}
</svg>
'''


def stats_card(d):
    rows = [("Total stars earned", d["stars"]), ("Total commits", d["commits"]), ("Total pull requests", d["prs"]),
            ("Total issues", d["issues"]), ("Contributed to (last year)", d["contributed"])]
    w, row_h, top = 480, 31, STRIP + 16
    h = top + row_h * len(rows) + 12
    out = []
    for i, (name, value) in enumerate(rows):
        y = top + i * row_h
        c = RAMP[min(i, len(RAMP) - 1)] if i < 4 else "#FF8FB0"
        sep = f'<rect x="24" y="{y + row_h - 0.5}" width="{w - 48}" height="1" fill="#FFFFFF" fill-opacity="0.06"/>' if i < len(rows) - 1 else ""
        out.append(
            f'<g class="in" style="animation-delay:{120 + i * 110}ms">'
            f'<rect x="25" y="{y + 11}" width="8" height="8" transform="rotate(45 29 {y + 15})" fill="{c}"/>'
            f'<text x="46" y="{y + 20.5}" font-family="{SANS}" font-size="15" fill="#EBD8E7">{esc(name)}</text>'
            f'<text x="{w - 24}" y="{y + 21}" font-family="{WIDE}" font-size="17" fill="#FFFFFF" text-anchor="end">{num(value)}</text>'
            f"{sep}</g>")
    return card(w, h, "GitHub stats", f"@{LOGIN}", "\n".join(out),
                f"GitHub stats of {LOGIN}: {d['stars']} stars, {d['commits']} commits, {d['prs']} pull requests, "
                f"{d['issues']} issues, contributed to {d['contributed']} repositories in the last year"), h


def pct_text(p):
    return "<0.1%" if p < 0.05 else f"{p:.1f}%"


def languages_card(d, h):
    w = 480
    langs = d["langs"]
    total = sum(s for _, s in langs) or 1
    shown = langs[:5] if len(langs) > 6 else langs[:6]
    items = [(n, s, LANG_COLORS[i]) for i, (n, s) in enumerate(shown)]
    rest = total - sum(s for _, s, _ in items)
    if rest > 0:
        items.append(("Other", rest, OTHER))
    bar_y, x0, bw = STRIP + 22, 24, w - 48
    segs, x = [], x0
    for n, s, c in items:
        sw = bw * s / total
        segs.append(f'<rect x="{x:.2f}" y="{bar_y}" width="{max(sw, 0):.2f}" height="10" fill="{c}"/>')
        x += sw
    legend = []
    col_w, ly = (bw - 24) / 2, bar_y + 40
    for i, (n, s, c) in enumerate(items):
        cx = x0 + (i % 2) * (col_w + 24)
        cy = ly + (i // 2) * 30
        pct = 100 * s / total
        legend.append(
            f'<g class="in" style="animation-delay:{200 + i * 90}ms">'
            f'<circle cx="{cx + 5:.1f}" cy="{cy - 5}" r="5" fill="{c}"/>'
            f'<text x="{cx + 18:.1f}" y="{cy}" font-family="{SANS}" font-size="15" fill="#EBD8E7">{esc(n)}</text>'
            f'<text x="{cx + col_w:.1f}" y="{cy}" font-family="{MONO}" font-size="13" fill="#C3A2BC" text-anchor="end">{esc(pct_text(pct))}</text></g>')
    body = (f'<clipPath id="pill"><rect x="{x0}" y="{bar_y}" width="{bw}" height="10" rx="5"/></clipPath>'
            f'<g clip-path="url(#pill)">{"".join(segs)}</g>'
            f'<rect x="{x0}" y="{bar_y - 0.5}" width="{bw}" height="11" rx="5.5" fill="none" stroke="#FFFFFF" stroke-opacity="0.15"/>'
            + "\n".join(legend))
    label = "Most used languages: " + ", ".join(f"{n} {pct_text(100 * s / total)}" for n, s, _ in items)
    return card(w, h, "Most used languages", "by code size", body, label)


def logo_inner():
    s = (ROOT / "assets/scarlett16-logo.svg").read_text(encoding="utf-8")
    vb = re.search(r'viewBox="([^"]+)"', s).group(1)
    inner = re.search(r"<svg[^>]*>(.*)</svg>", s, flags=re.S).group(1)
    inner = re.sub(r"<title>.*?</title>", "", inner, flags=re.S)
    for i in ("neon", "chrome", "lift"):
        inner = inner.replace(f'id="{i}"', f'id="L{i}"').replace(f"url(#{i})", f"url(#L{i})")
    return [float(v) for v in vb.split()], inner


def project_card(d):
    p = d["project"]
    w, h = 1000, 196
    (vx, vy, vw, vh), inner = logo_inner()
    lw = 280
    lh = lw * vh / vw
    ly = STRIP + (h - STRIP - lh) / 2
    tx = 32 + lw + 32
    facts = [p["latestRelease"]["tagName"] if p.get("latestRelease") else None,
             f'{num(p["stargazerCount"])} stars', f'{num(p["forkCount"])} forks' if p["forkCount"] != 1 else "1 fork",
             (p.get("licenseInfo") or {}).get("spdxId"), "Rust \u00b7 D3D12"]
    chips, cx = [], tx
    for i, f in enumerate(x for x in facts if x):
        cw = 16 + len(f) * 8.1
        chips.append(f'<g class="in" style="animation-delay:{250 + i * 90}ms"><path d="{hud_shape(cx, 104, cw, 28)}" fill="#260A2C" fill-opacity="0.6" stroke="#FFFFFF" stroke-opacity="0.14"/>'
                     f'<text x="{cx + cw / 2:.1f}" y="123" font-family="{MONO}" font-size="13" fill="#F6E8F0" text-anchor="middle">{esc(f)}</text></g>')
        cx += cw + 10
    links = " \u00b7 ".join(x for x in (p["url"].replace("https://", ""), (p.get("homepageUrl") or "").replace("https://", "").rstrip("/")) if x)
    body = (f'<svg x="32" y="{ly:.1f}" width="{lw}" height="{lh:.1f}" viewBox="{vx:g} {vy:g} {vw:g} {vh:g}" overflow="visible">{inner}</svg>'
            f'<text class="in" x="{tx}" y="{STRIP + 42}" font-family="{SANS}" font-size="17" font-weight="600" fill="#F6E8F0">{esc(p["description"] or PROJECT)}</text>'
            f'<text class="in" style="animation-delay:120ms" x="{tx}" y="{STRIP + 62}" font-family="{SANS}" font-size="14" fill="#C3A2BC">Runs your own Xbox Series game dump on Windows, with software and hardware ray tracing.</text>'
            + "".join(chips) +
            f'<text class="in" style="animation-delay:600ms" x="{tx}" y="{h - 22}" font-family="{MONO}" font-size="12" fill="#B08AA8">{esc(links)}</text>')
    return card(w, h, "Main project", f"updated {d['date']}", body, f"{PROJECT}: {p['description']}")


def main():
    d = fetch()
    OUT.mkdir(parents=True, exist_ok=True)
    stats, h = stats_card(d)
    for name, svg in (("stats.svg", stats), ("languages.svg", languages_card(d, h)), ("scarlett16.svg", project_card(d))):
        (OUT / name).write_text(svg, encoding="utf-8", newline="\n")
    print(json.dumps({k: v for k, v in d.items() if k not in ("project", "langs")}), d["langs"][:6])


if __name__ == "__main__":
    main()
