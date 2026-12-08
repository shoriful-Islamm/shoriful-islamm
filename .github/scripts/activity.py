"""Generate a dependency-free SVG using the real GitHub contribution calendar."""
import json
import math
import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen


def fetch_days(username, token):
    today = datetime.now(timezone.utc).date()
    first = today - timedelta(days=30)
    query = '''query($login:String!, $from:DateTime!, $to:DateTime!) {
      user(login:$login) { contributionsCollection(from:$from,to:$to) {
        contributionCalendar { weeks { contributionDays { date contributionCount } } }
      } }
    }'''
    variables = {"login": username, "from": first.isoformat() + "T00:00:00Z",
                 "to": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    request = Request("https://api.github.com/graphql",
                      data=json.dumps({"query": query, "variables": variables}).encode(),
                      headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json",
                               "User-Agent": "github-profile-activity"})
    with urlopen(request, timeout=40) as response:
        result = json.load(response)
    if result.get("errors") or not result.get("data", {}).get("user"):
        raise RuntimeError("GitHub contribution query failed: " + str(result.get("errors", "No user")))
    weeks = result["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    data = {date.fromisoformat(d["date"]): d["contributionCount"] for w in weeks for d in w["contributionDays"]}
    days = [first + timedelta(days=i) for i in range(31)]
    if any(d not in data for d in days):
        raise RuntimeError("GitHub did not return the full requested calendar; refusing to invent data.")
    return [(d, data[d]) for d in days]


def render(days):
    counts = [n for _, n in days]
    max_count = max(counts)
    step = max(1, math.ceil(max_count / 4))
    ceiling = step * 4
    left, right, top, bottom = 73, 1160, 110, 290
    pts = [(left + (right-left)*i/30, bottom - (bottom-top)*n/ceiling) for i,n in enumerate(counts)]
    line = ' '.join(f'{x:.2f},{y:.2f}' for x,y in pts)
    area = f'{left},{bottom} {line} {right},{bottom}'
    elements = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="350" viewBox="0 0 1200 350" role="img" aria-labelledby="title desc">
<title id="title">GitHub contribution activity</title><desc id="desc">{sum(counts)} contributions over 31 days; peak {max_count} in one day.</desc>
<defs><linearGradient id="area" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#22d3ee" stop-opacity=".28"/><stop offset="1" stop-color="#22d3ee" stop-opacity=".025"/></linearGradient></defs>
<rect x="1" y="1" width="1198" height="348" rx="14" fill="#0f172a" stroke="#334155"/>
<g font-family="Verdana,Arial,sans-serif"><text x="26" y="38" fill="#67e8f9" font-size="23" font-weight="bold">Contribution activity</text>
<text x="27" y="63" fill="#94a3b8" font-size="13">Last 31 calendar days · UTC · GitHub contribution calendar</text>
<text x="1160" y="38" text-anchor="end" fill="#e2e8f0" font-size="18" font-weight="bold">{sum(counts)} contributions</text>
<text x="1160" y="63" text-anchor="end" fill="#94a3b8" font-size="13">Peak day: {max_count} · {sum(n>0 for n in counts)} active days</text>''']
    for i in range(5):
        y = bottom - (bottom-top)*i/4
        elements.append(f'<path d="M{left} {y}H{right}" stroke="#334155" stroke-dasharray="4 5"/><text x="59" y="{y+4}" text-anchor="end" fill="#94a3b8" font-size="12">{i*step}</text>')
    elements.append(f'<polygon points="{area}" fill="url(#area)"/><polyline points="{line}" fill="none" stroke="#22d3ee" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>')
    for (d,n),(x,y) in zip(days,pts):
        elements.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{4 if n else 2.5}" fill="{"#ff746a" if n else "#64748b"}"><title>{d.isoformat()}: {n} contributions</title></circle>')
    for i in [0,5,10,15,20,25,30]:
        elements.append(f'<text x="{pts[i][0]:.2f}" y="320" text-anchor="middle" fill="#94a3b8" font-size="12">{days[i][0].strftime("%b %d")}</text>')
    elements.append('</g></svg>')
    return '\n'.join(elements)


if __name__ == '__main__':
    days = fetch_days(os.environ['GH_USERNAME'], os.environ['GH_TOKEN'])
    out = Path('profile/activity.svg')
    out.parent.mkdir(exist_ok=True)
    out.write_text(render(days), encoding='utf-8')
