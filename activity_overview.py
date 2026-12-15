"""Render a GitHub-style "Activity overview" chart (commits / PRs / issues / code review)
as light and dark SVGs. Runs inside GitHub Actions; needs GITHUB_TOKEN and GH_USER.
Usage: python activity_overview.py OUT_DIR   (or: --demo C P I R OUT_DIR for a local test)
"""
import json, os, sys, urllib.request
from datetime import datetime, timedelta, timezone

QUERY = """query($login:String!,$from:DateTime!,$to:DateTime!){
  user(login:$login){ contributionsCollection(from:$from,to:$to){
    totalCommitContributions totalPullRequestContributions
    totalIssueContributions totalPullRequestReviewContributions
    restrictedContributionsCount } } }"""

THEMES = {
    "dark":  dict(bg="#0D1117", border="#30363D", axis="#7C3AED", shape="#A78BFA",
                  dot="#38BDF8", text="#C9D1D9", muted="#8B949E", title="#A78BFA"),
    "light": dict(bg="#FFFFFF", border="#E2E8F0", axis="#7C3AED", shape="#7C3AED",
                  dot="#0EA5E9", text="#334155", muted="#64748B", title="#6D28D9"),
}

def fetch(user, token):
    to = datetime.now(timezone.utc)
    frm = to - timedelta(days=365)
    body = json.dumps({"query": QUERY, "variables": {
        "login": user, "from": frm.isoformat(), "to": to.isoformat()}}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", data=body, headers={
        "Authorization": f"bearer {token}", "Content-Type": "application/json"})
    data = json.load(urllib.request.urlopen(req))
    c = data["data"]["user"]["contributionsCollection"]
    commits = c["totalCommitContributions"] + c["restrictedContributionsCount"]
    return (commits, c["totalPullRequestContributions"],
            c["totalIssueContributions"], c["totalPullRequestReviewContributions"])

def pct(values):
    total = sum(values) or 1
    return [round(v * 100 / total) for v in values]

def label(x, y, name, p, t, anchor="middle"):
    lines = []
    if p:
        lines.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{t["text"]}" '
                     f'font-size="13" font-weight="600">{p}%</text>')
        y += 17
    lines.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{t["muted"]}" '
                 f'font-size="13">{name}</text>')
    return "\n  ".join(lines)

def render(counts, t):
    commits, prs, issues, reviews = pct(counts)
    W, H, cx, cy, L = 495, 340, 247, 195, 90
    top    = (cx, cy - L * reviews / 100)
    right  = (cx + L * issues / 100, cy)
    bottom = (cx, cy + L * prs / 100)
    left   = (cx - L * commits / 100, cy)
    pts = [top, right, bottom, left]
    poly = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    dots = "\n  ".join(
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" fill="{t["bg"]}" stroke="{t["dot"]}" stroke-width="2"/>'
        for (x, y), v in zip(pts, (reviews, issues, prs, commits)) if v)
    font = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="{font}">
  <rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="6" fill="{t["bg"]}" stroke="{t["border"]}"/>
  <text x="25" y="35" fill="{t["title"]}" font-size="18" font-weight="600">Activity Overview</text>
  <text x="25" y="55" fill="{t["muted"]}" font-size="12">Last 12 months · {sum(counts)} contributions</text>
  <g stroke="{t["axis"]}" stroke-width="2" stroke-linecap="round" opacity="0.9">
    <line x1="{cx}" y1="{cy-L}" x2="{cx}" y2="{cy+L}"/>
    <line x1="{cx-L}" y1="{cy}" x2="{cx+L}" y2="{cy}"/>
  </g>
  <polygon points="{poly}" fill="{t["shape"]}" fill-opacity="0.35" stroke="{t["shape"]}" stroke-width="3" stroke-linejoin="round"/>
  {dots}
  {label(cx, cy-L-(28 if reviews else 12), "Code review", reviews, t)}
  {label(cx, cy+L+20, "Pull requests", prs, t)}
  {label(cx-L-14, cy-(3 if commits else -4), "Commits", commits, t, "end")}
  {label(cx+L+14, cy-(3 if issues else -4), "Issues", issues, t, "start")}
</svg>
'''

def main():
    args = sys.argv[1:]
    if args and args[0] == "--demo":
        counts, out = tuple(map(int, args[1:5])), args[5]
    else:
        out = args[0] if args else "dist"
        counts = fetch(os.environ["GH_USER"], os.environ["GITHUB_TOKEN"])
    os.makedirs(out, exist_ok=True)
    for name, theme in THEMES.items():
        suffix = "-dark" if name == "dark" else ""
        with open(os.path.join(out, f"activity-overview{suffix}.svg"), "w") as f:
            f.write(render(counts, theme))
    print("counts (commits, prs, issues, reviews):", counts)

if __name__ == "__main__":
    main()
