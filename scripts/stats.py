#!/usr/bin/env python3
"""Draw the README activity cards from the GitHub API.

contributionsCollection hides private repositories from fine-grained tokens,
so commits are counted from each repository's default branch instead.
The card design follows vn7n24fzkq/github-profile-summary-cards (MIT License).

    GH_TOKEN=... python3 scripts/stats.py            # print totals only
    GH_TOKEN=... python3 scripts/stats.py --write    # also write the cards

Logs of a public repository are public: never print repository names.
"""
import json
import math
import os
import sys
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "assets"
UTC_OFFSET = timedelta(hours=9)
# "react" is not used in this README; another site shows those cards.
THEMES = {
    "light": dict(bg="#ffffff", border="#e4e2e2", title="#0366d6", text="#586069", icon="#586069", chart="#40c463"),
    "dark": dict(bg="#0d1117", border="#2e343b", title="#0366d6", text="#77909c", icon="#8b949e", chart="#40c463"),
    "react": dict(bg="#20232a", border="none", title="#61dafb", text="#ffffff", icon="#61dafb", chart="#61dafb"),
}
NO_LANGUAGE = ("(none)", "#586e75")
# Octicons, MIT License, Copyright (c) GitHub Inc.
ICONS = {
    "github": "M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z",
    "repo": "M2 2.5A2.5 2.5 0 014.5 0h8.75a.75.75 0 01.75.75v12.5a.75.75 0 01-.75.75h-2.5a.75.75 0 110-1.5h1.75v-2h-8a1 1 0 00-.714 1.7.75.75 0 01-1.072 1.05A2.495 2.495 0 012 11.5v-9zm10.5-1V9h-8c-.356 0-.694.074-1 .208V2.5a1 1 0 011-1h8zM5 12.25v3.25a.25.25 0 00.4.2l1.45-1.087a.25.25 0 01.3 0L8.6 15.7a.25.25 0 00.4-.2v-3.25a.25.25 0 00-.25-.25h-3.5a.25.25 0 00-.25.25z",
    "clock": "M1.5 8a6.5 6.5 0 1113 0 6.5 6.5 0 01-13 0zM8 0a8 8 0 100 16A8 8 0 008 0zm.5 4.75a.75.75 0 00-1.5 0v3.5a.75.75 0 00.471.696l2.5 1a.75.75 0 00.557-1.392L8.5 7.742V4.75z",
    "pin": "M11.536 3.464a5 5 0 010 7.072L8 14.07l-3.536-3.535a5 5 0 117.072-7.072v.001zm1.06 8.132a6.5 6.5 0 10-9.192 0l3.535 3.536a1.5 1.5 0 002.122 0l3.535-3.536zM8 9a2 2 0 100-4 2 2 0 000 4z",
    "star": "M8 .25a.75.75 0 01.673.418l1.882 3.815 4.21.612a.75.75 0 01.416 1.279l-3.046 2.97.719 4.192a.75.75 0 01-1.088.791L8 12.347l-3.766 1.98a.75.75 0 01-1.088-.79l.72-4.194L.818 6.374a.75.75 0 01.416-1.28l4.21-.611L7.327.668A.75.75 0 018 .25zm0 2.445L6.615 5.5a.75.75 0 01-.564.41l-3.097.45 2.24 2.184a.75.75 0 01.216.664l-.528 3.084 2.769-1.456a.75.75 0 01.698 0l2.77 1.456-.53-3.084a.75.75 0 01.216-.664l2.24-2.183-3.096-.45a.75.75 0 01-.564-.41L8 2.694v.001z",
    "commit": "M10.5 7.75a2.5 2.5 0 11-5 0 2.5 2.5 0 015 0zm1.43.75a4.002 4.002 0 01-7.86 0H.75a.75.75 0 110-1.5h3.32a4.001 4.001 0 017.86 0h3.32a.75.75 0 110 1.5h-3.32z",
    "pull": "M7.177 3.073L9.573.677A.25.25 0 0110 .854v4.792a.25.25 0 01-.427.177L7.177 3.427a.25.25 0 010-.354zM3.75 2.5a.75.75 0 100 1.5.75.75 0 000-1.5zm-2.25.75a2.25 2.25 0 113 2.122v5.256a2.251 2.251 0 11-1.5 0V5.372A2.25 2.25 0 011.5 3.25zM11 2.5h-1V4h1a1 1 0 011 1v5.628a2.251 2.251 0 101.5 0V5A2.5 2.5 0 0011 2.5zm1 10.25a.75.75 0 111.5 0 .75.75 0 01-1.5 0zM3.75 12a.75.75 0 100 1.5.75.75 0 000-1.5z",
    "issue": "M8 1.5a6.5 6.5 0 100 13 6.5 6.5 0 000-13zM0 8a8 8 0 1116 0A8 8 0 010 8zm9 3a1 1 0 11-2 0 1 1 0 012 0zm-.25-6.25a.75.75 0 00-1.5 0v3.5a.75.75 0 001.5 0v-3.5z",
}

ACCOUNT = """{ viewer { id login name location createdAt
  owned: repositories(first: 100, ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false) {
    totalCount nodes { stargazerCount } }
  repositoriesContributedTo(first: 1, includeUserRepositories: true, privacy: PUBLIC,
    contributionTypes: [COMMIT, ISSUE, PULL_REQUEST, REPOSITORY]) { totalCount }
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
    nodes { authoredDate authors(first: 20) { nodes { user { id } } } } } } } } } } }"""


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


def authored_dates(repo_id, user_id):
    """When each of the user's commits on the default branch was written."""
    def fetch(cursor):
        branch = query(COMMITS, id=repo_id, cursor=cursor)["node"]["defaultBranchRef"]
        return branch["target"]["history"] if branch else {"nodes": [], "pageInfo": {"hasNextPage": False}}

    return [
        datetime.fromisoformat(commit["authoredDate"].replace("Z", "+00:00"))
        for commit in pages(fetch)
        if any(author["user"] and author["user"]["id"] == user_id for author in commit["authors"]["nodes"])
    ]


def calendar(start, end):
    data = query(CALENDAR, **{"from": f"{start}T00:00:00Z", "to": f"{end}T23:59:59Z"})
    return data["viewer"]["contributionsCollection"]["contributionCalendar"]


def collect():
    account = query(ACCOUNT)["viewer"]
    now = datetime.now(timezone.utc)
    by_commit, by_repo, hours, colors = Counter(), Counter(), Counter(), {}
    for repo in pages(lambda cursor: query(REPOS, cursor=cursor)["viewer"]["repositories"]):
        language = repo["primaryLanguage"]
        name, color = (language["name"], language["color"]) if language else NO_LANGUAGE
        colors[name] = color or NO_LANGUAGE[1]
        by_repo[name] += 1
        dates = authored_dates(repo["id"], account["id"])
        by_commit[name] += len(dates)
        hours.update((d.astimezone(timezone.utc) + UTC_OFFSET).hour for d in dates if now - d < timedelta(days=365))

    days, total = {}, 0
    for year in sorted({*account["contributionsCollection"]["contributionYears"], now.year - 1, now.year}):
        result = calendar(f"{year}-01-01", f"{year}-12-31")
        total += result["totalContributions"]
        days.update({d["date"]: d["contributionCount"] for w in result["weeks"] for d in w["contributionDays"]})
    # The last 365 days by month, so the first and last months are partial.
    first_day, months = f"{now - timedelta(days=365):%Y-%m-%d}", {}
    for back in range(12, -1, -1):
        year, month = divmod(now.year * 12 + now.month - 1 - back, 12)
        months[f"{year}-{month + 1:02}"] = 0
    for day, count in days.items():
        if day >= first_day and day[:7] in months:
            months[day[:7]] += count

    return dict(
        login=account["login"], name=account["name"], location=account["location"],
        years=(now - datetime.fromisoformat(account["createdAt"].replace("Z", "+00:00"))).days // 365,
        public_repos=account["owned"]["totalCount"],
        stars=sum(repo["stargazerCount"] for repo in account["owned"]["nodes"]),
        contributed=account["repositoriesContributedTo"]["totalCount"], hours=[hours[h] for h in range(24)],
        contributions=total, months=months,
        commits=sum(by_commit.values()), pulls=account["pullRequests"]["totalCount"],
        issues=account["issues"]["totalCount"], by_commit=+by_commit, by_repo=by_repo, colors=colors,
    )


def short(value):
    return f"{value / 1000:.2f}".rstrip("0").rstrip(".") + "k" if value >= 1000 else str(value)


def card(theme, title, body, width=340):
    t, title = THEMES[theme], escape(title)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="200" viewBox="0 0 {width} 200" role="img">'
        f"<title>{title}</title><style>*{{font-family:'Segoe UI',Ubuntu,'Helvetica Neue',Sans-Serif}}</style>"
        f'<rect x="1" y="1" rx="5" width="{width - 2}" height="198" fill="{t["bg"]}" stroke="{t["border"]}"/>'
        f'<text x="30" y="40" font-size="22" fill="{t["title"]}">{title}</text>{body}</svg>\n'
    )


def text(x, y, value, fill, size=14, anchor="start"):
    return f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" text-anchor="{anchor}" fill="{fill}">{escape(str(value))}</text>'


def icon(name, x, y, fill, scale=1):
    return f'<path transform="translate({x} {y:.1f}) scale({scale})" fill="{fill}" fill-rule="evenodd" d="{ICONS[name]}"/>'


def tick_step(top, most):
    """The smallest round step that needs at most this many steps."""
    return next(m * 10 ** e for e in range(12) for m in (1, 2, 5) if top <= m * 10 ** e * most)


def smooth(points):
    """A curve through evenly spaced points that never overshoots them."""
    dx = points[1][0] - points[0][0]
    slopes = [(b[1] - a[1]) / dx for a, b in zip(points, points[1:])]
    inner = [0 if a * b <= 0 else 2 * a * b / (a + b) for a, b in zip(slopes, slopes[1:])]
    tangents = [slopes[0], *inner, slopes[-1]]
    path = f"M{points[0][0]:.1f} {points[0][1]:.1f}"
    for (x0, y0), (x1, y1), t0, t1 in zip(points, points[1:], tangents, tangents[1:]):
        path += (f"C{x0 + dx / 3:.1f} {y0 + t0 * dx / 3:.1f} {x1 - dx / 3:.1f} {y1 - t1 * dx / 3:.1f} "
                 f"{x1:.1f} {y1:.1f}")
    return path


def profile_card(theme, data):
    t, left, right, top, bottom = THEMES[theme], 265, 645, 50, 160
    rows = [("github", f'{short(data["contributions"])} Contributions on GitHub'),
            ("repo", f'{data["public_repos"]} Public Repos'),
            ("clock", f'Joined GitHub {data["years"]} years ago')]
    if data["location"]:
        rows.append(("pin", data["location"]))
    body = "".join(icon(name, 30, 70 + 28 * i, t["icon"]) + text(51, 84 + 28 * i, label, t["text"])
                   for i, (name, label) in enumerate(rows))

    values = list(data["months"].values())
    step = tick_step(max(values) or 1, 10)
    limit = step * -(-(max(values) or 1) // step)
    gap = (right - left) / (len(values) - 1)
    points = [(left + gap * i, bottom - (bottom - top) * v / limit) for i, v in enumerate(values)]
    axis = f"M{left + .5} {bottom + 6}V{bottom + .5}H{right + .5}V{bottom + 6}M{right + 6} {bottom + .5}H{right + .5}V{top + .5}H{right + 6}"
    for i, month in enumerate(data["months"]):
        if i % 2 == 0:
            axis += f"M{left + gap * i + .5:.1f} {bottom}v6"
            body += text(left + gap * i, bottom + 16, f"{month[2:4]}/{month[5:]}", t["text"], 10, "middle")
    for value in range(0, limit + 1, step):
        y = bottom - (bottom - top) * value / limit
        axis += f"M{right} {y + .5:.1f}h6"
        body += text(right + 9, y + 4, value, t["text"], 10)
    body += (f'<path fill="{t["chart"]}" d="{smooth(points)}V{bottom}H{left}Z"/>'
             f'<path fill="none" stroke="{t["text"]}" d="{axis}"/>')
    body += text(525, 35, "contributions in the last year", t["text"], 10)
    name = f'{data["login"]} ({data["name"]})' if data["name"] else data["login"]
    return card(theme, name, body, 700)


def languages_card(theme, title, counts, colors):
    t, body, angle = THEMES[theme], "", -math.pi / 2
    top = [(n, c) for n, c in counts.most_common() if n != NO_LANGUAGE[0]][:5]
    total = sum(c for _, c in top) or 1

    def at(radius, a):
        return f"{230 + radius * math.cos(a):.2f} {120 + radius * math.sin(a):.2f}"

    for i, (name, count) in enumerate(top):
        color = escape(colors[name], quote=True)
        body += (f'<rect x="40" y="{58 + 25.2 * i:.1f}" width="14" height="14" fill="{color}" stroke="{t["bg"]}"/>'
                 + text(56.8, 70 + 25.2 * i, name, t["text"]))
        # A full circle cannot be drawn as one arc.
        end = angle + min(count / total, .9999) * 2 * math.pi
        large = int(end - angle > math.pi)
        body += (f'<path fill="{color}" stroke="{t["bg"]}" stroke-width="2" d="M{at(60, angle)}'
                 f'A60 60 0 {large} 1 {at(60, end)}L{at(35, end)}A35 35 0 {large} 0 {at(35, angle)}Z"/>')
        angle = end
    return card(theme, title, body)


def stats_card(theme, data):
    t = THEMES[theme]
    rows = (("star", "Total Stars:", "stars"), ("commit", "Total Commits:", "commits"), ("pull", "Total PRs:", "pulls"),
            ("issue", "Total Issues:", "issues"), ("repo", "Contributed to:", "contributed"))
    body = icon("github", 220, 60, t["icon"], 6)
    for i, (name, label, key) in enumerate(rows):
        y = 25.2 * i
        body += icon(name, 30, 60 + y, t["icon"]) + text(51, 74 + y, label, t["text"]) + text(160, 74 + y, short(data[key]), t["text"])
    return card(theme, "Stats", body)


def hours_card(theme, data):
    t, body, left, bottom, height = THEMES[theme], "", 35, 160, 100
    limit = max(data["hours"]) + 1
    axis = f"M{left - 7} {bottom + .5}h6V{bottom - height + .5}h-6M{left - 1} {bottom + .5}H315.5"
    for hour, count in enumerate(data["hours"]):
        x, size = left + 1.16 + 11.618 * hour, height * count / limit
        body += f'<rect x="{x:.1f}" y="{bottom - size:.1f}" width="10.46" height="{size:.1f}" fill="{t["chart"]}"/>'
        if hour in (0, 6, 12, 18, 23):
            axis += f"M{x + 5.2:.1f} {bottom}v6"
            body += text(x + 5.2, bottom + 16, hour, t["text"], 10, "middle")
    for value in range(0, limit, tick_step(limit, 5)):
        y = bottom - height * value / limit
        axis += f"M{left - 1} {y + .5:.1f}h-6"
        body += text(left - 10, y + 4, value, t["text"], 10, "end")
    body += f'<path fill="none" stroke="{t["text"]}" d="{axis}"/>' + text(315, 188, "per day hour", t["text"], 10, "end")
    return card(theme, f"Commits (UTC +{UTC_OFFSET.seconds / 3600:.2f})", body)


if __name__ == "__main__":
    result = collect()
    print(json.dumps({k: result[k] for k in ("contributions", "commits", "pulls", "issues", "by_commit")}, indent=2))
    if "--write" in sys.argv[1:]:
        for name in THEMES:
            for card_name, svg in (
                ("profile", profile_card(name, result)),
                ("repos", languages_card(name, "Top Languages by Repo", result["by_repo"], result["colors"])),
                ("commits", languages_card(name, "Top Languages by Commit", result["by_commit"], result["colors"])),
                ("stats", stats_card(name, result)),
                ("hours", hours_card(name, result)),
            ):
                (OUT / f"card-{card_name}-{name}.svg").write_text(svg)
