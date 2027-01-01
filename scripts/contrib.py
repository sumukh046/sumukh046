#!/usr/bin/env python3
"""Builds assets/contrib.svg: an animated contribution calendar with streak stats.
Uses the GitHub GraphQL API when GITHUB_TOKEN is set, else the public contributions page."""
import json, os, re, sys, html, datetime as dt
from pathlib import Path
from urllib.request import Request, urlopen

USER = os.environ.get("GH_USER", "sumukh046")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT = Path(__file__).resolve().parent.parent / "assets" / "contrib.svg"
UA = {"User-Agent": "profile-contrib-graph"}
# Cell colours, from "no contributions" to "most". Swap these hex values to restyle the calendar.
LEVEL_COLORS = ["#203249", "#97233b", "#ff3939", "#ffb937", "#75f6ff"]
LEVELS = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}


def from_graphql():
    q = ("query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{"
         "weeks{contributionDays{date contributionCount contributionLevel}}}}}}")
    req = Request("https://api.github.com/graphql",
                  data=json.dumps({"query": q, "variables": {"login": USER}}).encode(),
                  headers={**UA, "Authorization": "bearer " + TOKEN, "Content-Type": "application/json"})
    data = json.load(urlopen(req, timeout=30))
    weeks = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return [(d["date"], d["contributionCount"], LEVELS[d["contributionLevel"]])
            for w in weeks for d in w["contributionDays"]]


def from_public_page():
    page = urlopen(Request(f"https://github.com/users/{USER}/contributions", headers=UA), timeout=30).read().decode()
    cells = re.findall(r'<td[^>]*data-date="(\d{4}-\d{2}-\d{2})"[^>]*id="(contribution-day-component-\d+-\d+)"[^>]*data-level="(\d)"', page)
    tips = dict(re.findall(r'<tool-tip[^>]*for="(contribution-day-component-\d+-\d+)"[^>]*>\s*([^<]*)', page))
    days = []
    for date, cid, level in cells:
        m = re.match(r"(\d+)", tips.get(cid, "").strip())
        days.append((date, int(m.group(1)) if m else 0, int(level)))
    return days


def get_days():
    days = []
    if TOKEN:
        try:
            days = from_graphql()
        except Exception as e:
            print("GraphQL failed, falling back:", e, file=sys.stderr)
    if not days:
        days = from_public_page()
    days = sorted(set(days))
    if not days:
        raise SystemExit("No contribution data found")
    return days


def streaks(days):
    counts = [c for _, c, _ in days]
    longest = run = 0
    for c in counts:
        run = run + 1 if c > 0 else 0
        longest = max(longest, run)
    cur, i = 0, len(counts) - 1
    if counts[i] == 0:
        i -= 1  # today may still be empty
    while i >= 0 and counts[i] > 0:
        cur += 1
        i -= 1
    return cur, longest


def render(days):
    total = sum(c for _, c, _ in days)
    cur, longest = streaks(days)
    by_wd = [0] * 7
    for date, count, _ in days:
        by_wd[dt.date.fromisoformat(date).weekday()] += count
    names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    busiest = names[by_wd.index(max(by_wd))] if total else "—"
    levels = [(dt.date.fromisoformat(date), level) for date, _, level in days]
    return draw_calendar(levels, total, cur, longest, busiest)


def draw_calendar(levels, total, cur, longest, busiest):
    first, end = levels[0][0], levels[-1][0]
    start = first - dt.timedelta(days=(first.weekday() + 1) % 7)
    weeks = (end - start).days // 7 + 1
    pitch, size = 20, 16
    left, top = (1200 - weeks * pitch) // 2 + 28, 171
    palette = "".join(f".c{i}{{fill:{color}}}" for i, color in enumerate(LEVEL_COLORS))
    current_label = f"{cur} day" + ("s" if cur != 1 else "")
    best_label = f"{longest} day" + ("s" if longest != 1 else "")
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="375" viewBox="0 0 1200 375" role="img" aria-labelledby="t">',
           f'<title id="t">{total} contributions in the last year, current streak {current_label}, longest streak {best_label}</title>',
           '<style>', palette, """
text{font: bold 19px Consolas,'Liberation Mono',monospace;fill:#c1d6e8}
.title{font:italic 900 40px Arial,sans-serif;fill:#fff0d7;stroke:#fff0d7;stroke-width:1}
.stat{font:bold 29px Arial,sans-serif;fill:#fff0d7}
.scan{animation:scan 9s linear infinite}
.c3,.c4{animation:glow 3s ease-in-out infinite alternate}
.ring{animation:glow 1.7s ease-in-out infinite alternate}
@keyframes glow{from{stroke-opacity:.15}to{stroke-opacity:1}}
@keyframes scan{0%{transform:translateX(-100px)}85%,100%{transform:translateX(1300px)}}

.register{animation:register 7.6s steps(1,end) 4.35s infinite}
.tear{opacity:0;animation:tear 7.6s steps(1,end) 4.35s infinite}
@keyframes register{
  0%,18%,21%,100%{transform:none;text-shadow:none}
  16%{transform:translateX(1px);text-shadow:-3px 1px #00faff,3px -1px #ff0062}
  17%{transform:translate(-2px,1px);text-shadow:5px -1px #00eaff,-4px 1px #ff0062}
  19%{transform:translateX(2px);text-shadow:-5px 0 #00eaff,5px 0 #ff0062}
  20%{transform:none;text-shadow:-2px 0 #00eaff,2px 0 #ff0062}
}
@keyframes tear{
  0%,18%,21%,100%{opacity:0}
  16%{opacity:1;transform:translateX(9px)}
  17%{opacity:1;transform:translateX(-12px)}
  19%{opacity:1;transform:translateX(15px)}
  20%{opacity:.6;transform:translateX(-5px)}
}
@media(prefers-reduced-motion:reduce){*{animation:none!important}.scan{display:none}}
</style>
<defs>
<pattern id="dots" width="9" height="9" patternTransform="rotate(25)" patternUnits="userSpaceOnUse"><circle cx="4" cy="4" r="2.5" fill="#100621" opacity=".4"/></pattern>
<linearGradient id="beam"><stop stop-color="#72ffff" stop-opacity="0"/><stop offset="1" stop-color="#72ffff" stop-opacity=".18"/></linearGradient>
</defs>
<rect width="1200" height="375" fill="#051325"/>
<path d="M0 0H520L453 118H0Z" fill="#cf172b"/>
<path d="M0 0H520L453 118H0Z" fill="url(#dots)"/>
<path d="M0 0L165 118M0 0L70 118M0 0L328 118M0 0L433 44M0 96Q15 73 48 80Q51 61 93 67Q93 45 137 49Q135 27 171 17M0 55Q6 45 25 43Q30 34 48 34Q51 21 75 27Q75 15 96 10" stroke="#ffeacc" stroke-width="2" fill="none" opacity=".21"/>
<path d="M529 0L462 118M539 0L472 118" stroke="#ffc044" stroke-width="4"/>
<clipPath id="band"><path d="M0 37h1200v5H0z M0 53h1200v2H0z"/></clipPath>
<g class="register"><text x="46" y="58" class="title">CONTRIBUTIONS</text></g>
<g clip-path="url(#band)" aria-hidden="true"><g class="tear" opacity="0"><text x="46" y="58" class="title">CONTRIBUTIONS</text></g></g>""",
           f'<text x="48" y="93" style="fill:#fff0d7;font-size:24px">{total:,} in the last year</text>']
    for i, (value, label, color) in enumerate([
        (current_label, "CURRENT STREAK", "#ff7775"),
        (best_label, "BEST STREAK", "#ffbf48"),
        (busiest, "BUSIEST DAY", "#75f6ff"),
    ]):
        x = 630 + 215 * i
        out.append(f'<text x="{x}" y="55" class="stat" text-anchor="middle">{html.escape(value)}</text>'
                   f'<text x="{x}" y="87" text-anchor="middle" style="fill:{color}">{label}</text>')
    for row, label in [(1, "Mon"), (3, "Wed"), (5, "Fri")]:
        out.append(f'<text x="{left-14}" y="{top+row*pitch+14}" text-anchor="end">{label}</text>')

    # Label the week containing the 1st. Skip short fragments at either edge.
    previous = -100
    for date, level in levels:
        col, row = divmod((date - start).days, 7)
        x, y = left + col * pitch, top + row * pitch
        if (date.day == 1 or (date == first and date.day <= 12)) and x - previous >= 60 and col <= weeks - 2:
            out.append(f'<text x="{x}" y="{top-13}">{date.strftime("%b")}</text>')
            previous = x
        highlight = 'stroke="#fff5db" stroke-width="1.5"' if level >= 3 else ""
        out.append(f'<rect x="{x}" y="{y}" width="{size}" height="{size}" rx="3" class="c{level}" {highlight}/>')
    out.append(f'<rect class="ring" x="{x-2}" y="{y-2}" width="20" height="20" rx="4" fill="none" stroke="#85ffff" stroke-width="2"/>')
    out.append(f'<g class="scan"><rect y="{top}" width="70" height="136" fill="url(#beam)"/><path d="M70 {top}v136" stroke="#73fbff" opacity=".62" stroke-width="2"/></g>')
    out.append(f'<text x="{left}" y="349">Updated {end:%d %b %Y}</text>')
    legend = left + weeks * pitch - 173
    out.append(f'<text x="{legend-58}" y="349">Less</text>')
    for i in range(len(LEVEL_COLORS)):
        out.append(f'<rect x="{legend+i*22}" y="334" width="16" height="16" rx="3" class="c{i}"/>')
    out.append(f'<text x="{legend+117}" y="349">More</text>')
    out.append('</svg>')
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    days = get_days()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(render(days), encoding="utf-8")
    print(f"wrote {OUT} ({len(days)} days, {sum(c for _, c, _ in days)} contributions)")

