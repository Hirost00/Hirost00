#!/usr/bin/env python3
"""Draw the README activity cards from the GitHub API.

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
from datetime import datetime, timezone
from html import escape
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "assets"
THEMES = {
    "light": dict(bg="#FFFFFF", border="#D0D7DE", text="#1F2328", sub="#59636E", accent="#F2B705"),
    "dark": dict(bg="#0D1117", border="#3D444D", text="#F0F6FC", sub="#9198A1", accent="#FFD23F"),
}
NO_LANGUAGE = ("(none)", "#8B949E")

ACCOUNT = """{ viewer { id login name location createdAt
  pullRequests { totalCount } issues { totalCount }
  contributionsCollection { contributionYears } } }"""
CALENDAR = """query($from: DateTime!, $to: DateTime!) { viewer {
  contributionsCollection(from: $from, to: $to) { contributionCalendar {
    totalContributions weeks { contributionDays { date contributionCount } } } } } }"""
REPOS = """query($cursor: String) { viewer {
  repositories(first: 50, after: $cursor, ownerAffiliations: OWNER, isFork: false) {
    pageInfo { hasNextPage endCursor }
    nodes { id primaryLanguage { name color } } } } }"""
# "authors" includes co-authors, whose commits GitHub counts as contributions too.
COMMITS = """query($id: ID!, $cursor: String) { node(id: $id) { ... on Repository {
  defaultBranchRef { target { ... on Commit { history(first: 100, after: $cursor) {
    pageInfo { hasNextPage endCursor }
    nodes { authors(first: 20) { nodes { user { id } } } } } } } } } } }"""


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
    return body["data"]


def pages(fetch):
    """Yield the nodes of every page of a GraphQL connection."""
    cursor = None
    while True:
        page = fetch(cursor)
        yield from page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            return
        cursor = page["pageInfo"]["endCursor"]


def count_commits(repo_id, user_id):
    def fetch(cursor):
        branch = query(COMMITS, id=repo_id, cursor=cursor)["node"]["defaultBranchRef"]
        return branch["target"]["history"] if branch else {"nodes": [], "pageInfo": {"hasNextPage": False}}

    return sum(
        any(author["user"] and author["user"]["id"] == user_id for author in commit["authors"]["nodes"])
        for commit in pages(fetch)
    )


def calendar(start, end):
    data = query(CALENDAR, **{"from": f"{start}T00:00:00Z", "to": f"{end}T23:59:59Z"})
    return data["viewer"]["contributionsCollection"]["contributionCalendar"]


def collect():
    account = query(ACCOUNT)["viewer"]
    by_commit, by_repo, colors = Counter(), Counter(), {}
    for repo in pages(lambda cursor: query(REPOS, cursor=cursor)["viewer"]["repositories"]):
        language = repo["primaryLanguage"]
        name, color = (language["name"], language["color"]) if language else NO_LANGUAGE
        colors[name] = color or NO_LANGUAGE[1]
        by_repo[name] += 1
        by_commit[name] += count_commits(repo["id"], account["id"])

    now = datetime.now(timezone.utc)
    days, total = {}, 0
    for year in sorted({*account["contributionsCollection"]["contributionYears"], now.year - 1, now.year}):
        result = calendar(f"{year}-01-01", f"{year}-12-31")
        total += result["totalContributions"]
        days.update({d["date"]: d["contributionCount"] for w in result["weeks"] for d in w["contributionDays"]})
    # The 12 months before this one: an unfinished month would look like a drop.
    months = {}
    for back in range(12, 0, -1):
        year, month = divmod(now.year * 12 + now.month - 1 - back, 12)
        months[f"{year}-{month + 1:02}"] = 0
    for day, count in days.items():
        if day[:7] in months:
            months[day[:7]] += count

    return dict(
        login=account["login"], name=account["name"], location=account["location"],
        joined=account["createdAt"][:4], contributions=total, months=months,
        commits=sum(by_commit.values()), pulls=account["pullRequests"]["totalCount"],
        issues=account["issues"]["totalCount"], by_commit=+by_commit, by_repo=by_repo, colors=colors,
    )


def card(theme, title, body, width=400, height=200):
    t, title = THEMES[theme], escape(title)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" '
        f'height="{height}" role="img"><title>{title}</title><g font-family="-apple-system,BlinkMacSystemFont,'
        f"'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif\">"
        f'<rect x=".5" y=".5" width="{width - 1}" height="{height - 1}" rx="10" fill="{t["bg"]}" '
        f'stroke="{t["border"]}"/>'
        f'<text x="24" y="38" font-size="17" font-weight="700" fill="{t["text"]}">{title}</text>'
        f"{body}</g></svg>\n"
    )


def number(theme, x, y, value, label):
    t = THEMES[theme]
    return (f'<text x="{x}" y="{y}" fill="{t["text"]}" font-size="34" font-weight="700">{value:,}'
            f'<tspan dx="10" fill="{t["sub"]}" font-size="14" font-weight="400">{label}</tspan></text>')


def profile_card(theme, data):
    t, left, right, top, bottom = THEMES[theme], 316, 776, 62, 158
    title = f'{data["login"]} ({data["name"]})' if data["name"] else data["login"]
    body = number(theme, 24, 96, data["contributions"], "contributions")
    facts = [data["location"], f'Joined GitHub in {data["joined"]}']
    for i, fact in enumerate(f for f in facts if f):
        body += f'<text x="24" y="{136 + 24 * i}" font-size="14" fill="{t["sub"]}">{escape(fact)}</text>'

    peak = max(data["months"].values()) or 1
    step = (right - left) / (len(data["months"]) - 1)
    points = [(left + i * step, bottom - (bottom - top) * v / peak) for i, v in enumerate(data["months"].values())]
    line = f"M{points[0][0]:.1f} {points[0][1]:.1f}"
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        middle = (x0 + x1) / 2
        line += f"C{middle:.1f} {y0:.1f} {middle:.1f} {y1:.1f} {x1:.1f} {y1:.1f}"
    body += (f'<path d="{line}V{bottom}H{left}Z" fill="{t["accent"]}" opacity=".22"/>'
             f'<path d="{line}" fill="none" stroke="{t["accent"]}" stroke-width="3" stroke-linecap="round"/>'
             f'<text x="792" y="38" text-anchor="end" font-size="12" fill="{t["sub"]}">Contributions per month</text>')
    for i, month in enumerate(data["months"]):
        if i % 2:
            body += (f'<text x="{left + i * step:.1f}" y="180" text-anchor="middle" font-size="11" '
                     f'fill="{t["sub"]}">{month[2:4]}/{month[5:]}</text>')
    return card(theme, title, body, width=816)


def stats_card(theme, data):
    body = "".join(
        number(theme, x, 86, data[key], label)
        for x, key, label in ((24, "commits", "Commits"), (290, "pulls", "Pull requests"), (556, "issues", "Issues"))
    )
    return card(theme, "Stats", body, width=816, height=112)


def languages_card(theme, title, counts, colors):
    t = THEMES[theme]
    top = [(n, c) for n, c in counts.most_common() if n != NO_LANGUAGE[0]][:5]
    total, x, bar, legend = sum(c for _, c in top) or 1, 24.0, "", ""
    for i, (name, count) in enumerate(top):
        width, color = 352 * count / total, escape(colors[name], quote=True)
        bar += f'<rect x="{x:.1f}" y="58" width="{width:.1f}" height="14" fill="{color}"/>'
        x += width
        lx, ly = 24 + 184 * (i % 2), 106 + 30 * (i // 2)
        legend += (f'<circle cx="{lx + 6}" cy="{ly - 5}" r="6" fill="{color}"/>'
                   f'<text x="{lx + 20}" y="{ly}" font-size="14" fill="{t["text"]}">{escape(name)} '
                   f'<tspan fill="{t["sub"]}">{100 * count / total:.1f}%</tspan></text>')
    clip = '<clipPath id="bar"><rect x="24" y="58" width="352" height="14" rx="7"/></clipPath>'
    return card(theme, title, f'{clip}<g clip-path="url(#bar)">{bar}</g>{legend}')


if __name__ == "__main__":
    result = collect()
    print(json.dumps({k: result[k] for k in ("contributions", "commits", "pulls", "issues", "by_commit")}, indent=2))
    if "--write" in sys.argv[1:]:
        for name in THEMES:
            for card_name, svg in (
                ("profile", profile_card(name, result)),
                ("repos", languages_card(name, "Languages by repository", result["by_repo"], result["colors"])),
                ("commits", languages_card(name, "Languages by commit", result["by_commit"], result["colors"])),
                ("stats", stats_card(name, result)),
            ):
                (OUT / f"card-{card_name}-{name}.svg").write_text(svg)
