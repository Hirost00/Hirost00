#!/usr/bin/env python3
"""Count the profile owner's commits and draw the README stat cards.

contributionsCollection hides private repositories from fine-grained tokens,
so commits are counted from each repository's default branch instead.

    GH_TOKEN=... python3 scripts/stats.py            # print totals only
    GH_TOKEN=... python3 scripts/stats.py --write    # also write the cards

Logs of a public repository are public: never print repository names.
"""
import json
import os
import sys
import urllib.error
import urllib.request
from collections import Counter
from html import escape
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "assets"
THEMES = {
    "light": dict(bg="#FFFFFF", border="#D0D7DE", text="#1F2328", sub="#59636E"),
    "dark": dict(bg="#0D1117", border="#3D444D", text="#F0F6FC", sub="#9198A1"),
}
NO_LANGUAGE = ("(none)", "#8B949E")

ACCOUNT = """{ viewer { id login
  pullRequests { totalCount } issues { totalCount } } }"""
REPOS = """query($author: ID!, $cursor: String) { viewer {
  repositories(first: 50, after: $cursor, ownerAffiliations: OWNER) {
    pageInfo { hasNextPage endCursor }
    nodes { isFork primaryLanguage { name color }
      defaultBranchRef { target { ... on Commit {
        history(author: {id: $author}) { totalCount } } } } } } } }"""


def query(text, **variables):
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": text, "variables": variables}).encode(),
        {"Authorization": f"Bearer {os.environ['GH_TOKEN']}",
         "Content-Type": "application/json", "User-Agent": "profile-stats"},
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            body = json.load(response)
    except urllib.error.HTTPError as error:
        sys.exit(f"GitHub API returned HTTP {error.code}")
    if body.get("errors"):
        # Messages can contain repository names, so only the types are shown.
        sys.exit(f"GraphQL errors: {sorted({e.get('type', 'unknown') for e in body['errors']})}")
    return body["data"]["viewer"]


def collect():
    account = query(ACCOUNT)
    languages, colors, forks, cursor = Counter(), {}, Counter(), None
    while True:
        page = query(REPOS, author=account["id"], cursor=cursor)["repositories"]
        for repo in page["nodes"]:
            branch = repo["defaultBranchRef"]
            commits = branch["target"]["history"]["totalCount"] if branch else 0
            language = repo["primaryLanguage"]
            name, color = (language["name"], language["color"]) if language else NO_LANGUAGE
            colors[name] = color or NO_LANGUAGE[1]
            # Like GitHub's contribution graph, forks do not count.
            (forks if repo["isFork"] else languages)[name] += commits
        if not page["pageInfo"]["hasNextPage"]:
            break
        cursor = page["pageInfo"]["endCursor"]
    return dict(commits=sum(languages.values()), languages=+languages, colors=colors,
                forks=+forks, pulls=account["pullRequests"]["totalCount"],
                issues=account["issues"]["totalCount"])


def card(theme, title, body):
    t = THEMES[theme]
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 200" width="400" height="200" role="img" '
        f'aria-label="{title}"><title>{title}</title><g font-family="-apple-system,BlinkMacSystemFont,'
        f"'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif\">"
        f'<rect x=".5" y=".5" width="399" height="199" rx="10" fill="{t["bg"]}" stroke="{t["border"]}"/>'
        f'<text x="24" y="38" font-size="17" font-weight="700" fill="{t["text"]}">{title}</text>'
        f"{body}</g></svg>\n"
    )


def stats_card(theme, data):
    t, body = THEMES[theme], ""
    for x, (label, value) in zip((24, 158, 292), (
            ("Commits", data["commits"]), ("Pull requests", data["pulls"]), ("Issues", data["issues"]))):
        body += (f'<text x="{x}" y="118" font-size="38" font-weight="700" fill="{t["text"]}">{value:,}</text>'
                 f'<text x="{x}" y="146" font-size="14" fill="{t["sub"]}">{label}</text>')
    return card(theme, "Stats", body)


def languages_card(theme, data):
    t = THEMES[theme]
    top = [(n, c) for n, c in data["languages"].most_common() if n != NO_LANGUAGE[0]][:5]
    total, x, bar, legend = sum(c for _, c in top) or 1, 24.0, "", ""
    for i, (name, count) in enumerate(top):
        width, color = 352 * count / total, escape(data["colors"][name], quote=True)
        bar += f'<rect x="{x:.1f}" y="58" width="{width:.1f}" height="14" fill="{color}"/>'
        x += width
        lx, ly = 24 + 184 * (i % 2), 106 + 30 * (i // 2)
        legend += (f'<circle cx="{lx + 6}" cy="{ly - 5}" r="6" fill="{color}"/>'
                   f'<text x="{lx + 20}" y="{ly}" font-size="14" fill="{t["text"]}">{escape(name)} '
                   f'<tspan fill="{t["sub"]}">{100 * count / total:.1f}%</tspan></text>')
    clip = '<clipPath id="bar"><rect x="24" y="58" width="352" height="14" rx="7"/></clipPath>'
    return card(theme, "Languages by commit", f'{clip}<g clip-path="url(#bar)">{bar}</g>{legend}')


if __name__ == "__main__":
    result = collect()
    print(json.dumps({k: v for k, v in result.items() if k != "colors"}, indent=2))
    if "--write" in sys.argv[1:]:
        for name in THEMES:
            (OUT / f"stats-{name}.svg").write_text(stats_card(name, result))
            (OUT / f"languages-{name}.svg").write_text(languages_card(name, result))
