"""Draws the 3D contribution skyline in the profile README from public GitHub data.

Usage: GH_TOKEN=... python scripts/build_stats.py OUTPUT_DIR
Only the Python standard library is needed.
"""
import json
import math
import os
import sys
import urllib.request

LOGIN = "AdityaK0804"
TITLE, TOP = "My year on GitHub", 62
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
THEMES = {
    "dark": {"ink": "#f0f6fc", "mute": "#9198a1", "board": "#1c2f60", "floor": "#2a4079", "front": "#14234a", "side": "#0f1b3b", "edge": "#0b1533", "web": "#dfe9f8", "low": (70, 130, 232), "high": (146, 190, 250), "lit": (.74, .52)},
    "light": {"ink": "#17264f", "mute": "#59636e", "board": "#94c0e2", "floor": "#d3e6f6", "front": "#6f9fc9", "side": "#5b8ab5", "edge": "#17264f", "web": "#17264f", "low": (108, 155, 232), "high": (45, 98, 203), "lit": (.80, .60)},
}
BEST = (245, 191, 69)  # hoodie yellow for the busiest day
GLYPHS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "glyphs.json"), encoding="utf-8"))


def call(url, body=None):
    headers = {"Authorization": "Bearer " + os.environ["GH_TOKEN"], "User-Agent": "profile-stats"}
    data = json.dumps(body).encode() if body else None
    with urllib.request.urlopen(urllib.request.Request(url, data, headers), timeout=30) as r:
        return json.load(r)


def fetch():
    query = """query($login:String!){user(login:$login){
      repositories(first:100,ownerAffiliations:OWNER,privacy:PUBLIC,isFork:false){nodes{languages(first:20){edges{size node{name}}}}}
      contributionsCollection{totalCommitContributions contributionCalendar{totalContributions weeks{contributionDays{date weekday contributionCount}}}}}}"""
    res = call("https://api.github.com/graphql", {"query": query, "variables": {"login": LOGIN}})
    if res.get("errors"):
        raise SystemExit(res["errors"])
    user = res["data"]["user"]
    prs = call(f"https://api.github.com/search/issues?q=author:{LOGIN}+type:pr+is:public&per_page=1")["total_count"]
    sizes = {}
    for repo in user["repositories"]["nodes"]:
        for edge in repo["languages"]["edges"]:
            sizes[edge["node"]["name"]] = sizes.get(edge["node"]["name"], 0) + edge["size"]
    total = sum(sizes.values()) or 1
    c = user["contributionsCollection"]
    return {
        "numbers": [("contributions", c["contributionCalendar"]["totalContributions"]), ("commits", c["totalCommitContributions"]), ("pull requests", prs)],
        "languages": [(n.replace("Jupyter Notebook", "Jupyter"), s / total * 100) for n, s in sorted(sizes.items(), key=lambda kv: -kv[1])[:4]],
        "weeks": [w["contributionDays"] for w in c["contributionCalendar"]["weeks"]],
    }


def width(s, size, bold=False):
    return sum(GLYPHS["b" if bold else "r"][ch][0] for ch in s) * size / GLYPHS["upm"]


def text(s, x, y, size, color, bold=False, end=False):
    k = size / GLYPHS["upm"]
    x -= width(s, size, bold) if end else 0
    out, pen = [], 0
    for ch in s:
        adv, path = GLYPHS["b" if bold else "r"][ch]
        if path:
            out.append(f'<path transform="translate({pen})" d="{path}"/>')
        pen += adv
    return f'<g fill="{color}" transform="translate({x:.1f} {y:.1f}) scale({k:.5f})">{"".join(out)}</g>'


def shade(rgb, f):
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(v * f))) for v in rgb)


def busiest(stats):
    return max((d for w in stats["weeks"] for d in w), key=lambda d: d["contributionCount"], default={"contributionCount": 0, "date": ""})


def web(cx, cy, r, spokes=9):
    """Outline of a small spider web, also used by the other headings."""
    turn = [2 * math.pi * i / spokes - .35 for i in range(spokes)]
    at = lambda a, q: f"{cx + q * math.cos(a):.1f} {cy + q * math.sin(a):.1f}"
    d = "".join(f"M{cx} {cy}L{at(a, r)}" for a in turn)
    for q in (r * .34, r * .6, r * .86):
        for a in turn:
            b = a + 2 * math.pi / spokes
            d += f"M{at(a, q)}Q{at((a + b) / 2, q * .8)} {at(b, q)}"
    return d


def title(theme, W, dip):
    """Section heading: the name, then a web thread that ends in a small web."""
    c, x0, x1 = THEMES[theme], width(TITLE, 27, True) + 20, W - 20
    line = f'<path d="M{x0:.1f} 22Q{(x0 + x1) / 2:.1f} {22 + dip} {x1} 22" fill="none" stroke="{c["web"]}" stroke-width="1.6" stroke-linecap="round"/>'
    return text(TITLE, 0, 31, 27, c["ink"], True) + line + f'<path d="{web(x1, 22, 17)}" fill="none" stroke="{c["web"]}" stroke-width="1.3" stroke-linecap="round"/>'


def hero(stats, theme, x0, y0, size, tall, W, dip):
    """The banner's hero, hung where the blocks leave the most room. Left out if there is none."""
    turn, rise = math.radians(34), math.sin(math.radians(29))
    peak, scale, best = busiest(stats)["contributionCount"] or 1, .41, (0, 0)
    tops = []
    for w, days in enumerate(stats["weeks"]):
        for d in days:
            n, k = d["contributionCount"], d["weekday"]
            up = size * .35 + tall * (n / peak) ** .5 if n else 0
            tops.append((x0 + size * (w * math.cos(turn) - k * math.sin(turn)), y0 + size * rise * (w * math.sin(turn) + k * math.cos(turn)) - up))
    left = width(TITLE, 27, True) + 20
    for x in range(int(left) + 30, 471, 10):
        room = min((y for bx, y in tops if abs(bx + 6 - x) < 54), default=0)
        best = max(best, (min(room, 150), -abs(x - 300), x)[:3] if room else best)
    if best[0] < 124:
        return ""
    x, line = best[2], best[0] - 122
    t = (x - left) / (W - 20 - left)
    start = 22 + dip * 2 * t * (1 - t) - TOP  # where the heading's thread passes above him
    return f'<g class="h"><path d="M{x} {start:.1f}V{line + 8}" stroke="{THEMES[theme]["web"]}" stroke-width="1.6"/><g transform="translate({x} {line + 78:.1f}) scale({scale} -{scale})">{GLYPHS["hero"]}</g></g>'


def skyline(stats, theme, x0, y0, size, tall, label_size):
    """Orthographic view of a solid board: camera turned 34 degrees and raised 29 degrees."""
    c, out = THEMES[theme], []
    turn, rise = math.radians(34), math.sin(math.radians(29))
    week = size * math.cos(turn), size * math.sin(turn) * rise
    day = -size * math.sin(turn), size * math.cos(turn) * rise
    peak = busiest(stats)["contributionCount"] or 1
    count, f, slab = len(stats["weeks"]), .86, size * .42

    def at(w, d, up=0):
        return x0 + w * week[0] + d * day[0], y0 + w * week[1] + d * day[1] - up

    def poly(points, fill, extra=""):
        return f'<path fill="{fill}"{extra} d="M' + "L".join(f"{x:.1f} {y:.1f}" for x, y in points) + 'z"/>'

    g, m = .35, 1 - f
    a, b, e, h = at(-g, -g), at(count - m + g, -g), at(count - m + g, 7 - m + g), at(-g, 7 - m + g)
    low = lambda q: (q[0], q[1] + slab)
    out.append(poly([h, e, low(e), low(h)], c["front"]) + poly([b, e, low(e), low(b)], c["side"]) + poly([a, b, e, h], c["board"]))
    for d in range(7):
        for w, days in enumerate(stats["weeks"]):
            cell = next((q for q in days if q["weekday"] == d), None)
            if not cell:
                continue
            n = cell["contributionCount"]
            t = (n / peak) ** .5
            up = size * .35 + tall * t if n else 0
            a, b, e, h = at(w, d, up), at(w + f, d, up), at(w + f, d + f, up), at(w, d + f, up)
            if not n:
                out.append(poly([a, b, e, h], c["floor"]))
                continue
            top = n == peak
            rgb = BEST if top else tuple(lo + (hi - lo) * t for lo, hi in zip(c["low"], c["high"]))
            lit = (.88, .70) if top else c["lit"]
            b0, e0, h0 = at(w + f, d), at(w + f, d + f), at(w, d + f)
            edge = f' stroke="{c["edge"]}" stroke-width="{size * .065:.2f}" stroke-linejoin="round"'
            out.append(f'<g class="t" style="animation-delay:{w * 14}ms">' + poly([h, e, e0, h0], shade(rgb, lit[0]), edge) + poly([b, e, e0, b0], shade(rgb, lit[1]), edge) + poly([a, b, e, h], shade(rgb, 1), edge) + "</g>")
    seen = None
    for w, days in enumerate(stats["weeks"]):
        m = int(days[0]["date"][5:7])
        if m != seen and seen is not None and w < count - 1:
            x, y = at(w, 7.3)
            out.append(text(MONTHS[m - 1], x - label_size * .9, y + slab + label_size * 1.1, label_size, c["mute"]))
        seen = m
    return "".join(out)


def legend(stats, theme, x, y):
    top, c = busiest(stats), THEMES[theme]
    if not top["contributionCount"]:
        return ""
    day = f'{int(top["date"][8:])} {MONTHS[int(top["date"][5:7]) - 1]}'
    return f'<rect x="{x}" y="{y - 12}" width="13" height="13" rx="2.5" fill="{shade(BEST, 1)}" stroke="{c["edge"]}" stroke-width="1.4"/>' + text(f'Busiest day: {top["contributionCount"]} on {day}', x + 25, y, 15, c["mute"])


def draw(stats, theme, wide):
    c, out = THEMES[theme], []
    if wide:
        W, H = 846, 424
        out.append(skyline(stats, theme, 72, 92, 17.05, 96, 11.5) + hero(stats, theme, 72, 92, 17.05, 96, W, 11) + legend(stats, theme, 190, H - 10))
        x = W
        for name, n in reversed(stats["numbers"]):
            w = max(width(name, 14), width(f"{n:,}", 38, True))
            out.append(text(f"{n:,}", x - w, 30, 38, c["ink"], True) + text(name, x - w, 50, 14, c["mute"]))
            x -= w + 34
        for i, (name, pct) in enumerate(stats["languages"]):
            y = H - 10 - (len(stats["languages"]) - 1 - i) * 23
            out.append(text(f"{pct:.0f}%", 40, y, 15, c["ink"], True, end=True) + text(name, 52, y, 15, c["mute"]))
    else:
        W, H = 400, 398
        for (name, n), x in zip(stats["numbers"], (0, 160, 285)):
            out.append(text(f"{n:,}", x, 30, 38, c["ink"], True) + text(name, x, 51, 15, c["mute"]))
        out.append(skyline(stats, theme, 34, 124, 8.05, 54, 11) + legend(stats, theme, 25, H - 8))
        for i, (name, pct) in enumerate(stats["languages"]):
            x, y = (i % 2) * 200, H - 60 + (i // 2) * 26
            out.append(text(f"{pct:.0f}%", x + 38, y, 15, c["ink"], True, end=True) + text(name, x + 50, y, 15, c["mute"]))
    css = "@media (prefers-reduced-motion:no-preference){.t{animation:r .7s cubic-bezier(.2,.8,.2,1) backwards}@keyframes r{from{transform:translateY(-14px);opacity:0}}.h{animation:h 1.3s cubic-bezier(.3,1.35,.5,1) .5s backwards}@keyframes h{from{transform:translateY(-260px)}}}"
    label = "Past year on GitHub: " + ", ".join(f"{n:,} {k}" for k, n in stats["numbers"]) + ". Languages: " + ", ".join(f"{n} {p:.0f}%" for n, p in stats["languages"])
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H + TOP}" width="{W}" height="{H + TOP}" role="img" aria-label="{label}"><style>{css}</style><g transform="translate(0 {TOP})">{"".join(out)}</g>{title(theme, W, 11 if wide else 6)}</svg>\n'


if __name__ == "__main__":
    folder = sys.argv[1]
    os.makedirs(folder, exist_ok=True)
    data = fetch()
    for theme in THEMES:
        for name, wide in (("wide", True), ("narrow", False)):
            with open(os.path.join(folder, f"stats-{name}-{theme}.svg"), "w", encoding="utf-8", newline="\n") as f:
                f.write(draw(data, theme, wide))
    print(data["numbers"], data["languages"])
