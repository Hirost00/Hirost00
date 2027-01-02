"""Temporary: explain differences from GitHub's own count. Totals only."""
from collections import Counter
from stats import query, ACCOUNT

LIST = """query($author: ID!, $cursor: String, $a: [RepositoryAffiliation]) { viewer {
  repositories(first: 50, after: $cursor, affiliations: $a, ownerAffiliations: $a) {
    pageInfo { hasNextPage endCursor }
    nodes { id isFork createdAt primaryLanguage { name }
      pages: ref(qualifiedName: "refs/heads/gh-pages") { target { ... on Commit { history(author: {id: $author}) { totalCount } } } }
      defaultBranchRef { name target { ... on Commit { history(author: {id: $author}) { totalCount } } } } } } } }"""
WALK = """query($id: ID!, $cursor: String) { viewer { login } node(id: $id) { ... on Repository {
  defaultBranchRef { target { ... on Commit { history(first: 100, after: $cursor) {
    pageInfo { hasNextPage endCursor }
    nodes { authoredDate committedDate author { user { login } } authors(first: 10) { nodes { user { login } } } } } } } } } } }"""
import stats, json, os, urllib.request
def raw(text, **v):
    r = urllib.request.Request("https://api.github.com/graphql", json.dumps({"query": text, "variables": v}).encode(),
        {"Authorization": f"Bearer {os.environ['GH_TOKEN']}", "User-Agent": "profile-stats"})
    b = json.load(urllib.request.urlopen(r, timeout=60))
    if b.get("errors"): raise SystemExit(f"errors: {sorted({e.get('type','unknown') for e in b['errors']})}")
    return b["data"]
me = query(ACCOUNT)
def repos(a):
    c, out = None, []
    while True:
        p = query(LIST, author=me["id"], cursor=c, a=a)["repositories"]; out += p["nodes"]
        if not p["pageInfo"]["hasNextPage"]: return out
        c = p["pageInfo"]["endCursor"]
lang = lambda r: (r["primaryLanguage"] or {"name": "(none)"})["name"]
primary, co, before, pages, other = Counter(), Counter(), Counter(), Counter(), Counter()
for r in repos(["OWNER"]):
    if r["pages"] and r["defaultBranchRef"]["name"] != "gh-pages": pages[lang(r)] += r["pages"]["target"]["history"]["totalCount"]
    if not r["defaultBranchRef"]: continue
    c = None
    while True:
        h = raw(WALK, id=r["id"], cursor=c)["node"]["defaultBranchRef"]["target"]["history"]
        for n in h["nodes"]:
            first = ((n["author"] or {}).get("user") or {}).get("login") == me["login"]
            listed = any((a["user"] or {}).get("login") == me["login"] for a in n["authors"]["nodes"])
            if first:
                primary[lang(r)] += 1
                if n["committedDate"] < r["createdAt"]: before[lang(r)] += 1
            elif listed: co[lang(r)] += 1
        if not h["pageInfo"]["hasNextPage"]: break
        c = h["pageInfo"]["endCursor"]
for r in repos(["COLLABORATOR", "ORGANIZATION_MEMBER"]):
    if r["defaultBranchRef"]: other[lang(r)] += r["defaultBranchRef"]["target"]["history"]["totalCount"]
for k, v in dict(primary=primary, coauthored=co, before_repo_created=before, gh_pages=pages, others_repos=other).items(): print(k, sum(v.values()), dict(+v))
