#!/usr/bin/env python3
"""Draws the race bib at the top of github.com/iSparshP.

A small runner jogs past the checkpoints of my last few years (college, Refyne, the first
marathon, Cognite, open source, the things I am building) and stops in front of the next
start line. The strip under the tear line is live: it is read from my GitHub contribution
calendar every time this script runs.

Output is card-{light,dark}.svg, the bib, and results-{light,dark}.svg, the sheet under it:
merged pull requests as results, open ones as still on the course, and lanes-{light,dark}.svg,
the four areas I work in, and builds-{light,dark}.svg, the two projects I am building.
All are plain SVG with CSS animation, fonts
inlined, no scripts, so GitHub can show them as images. Standard library only.

    GITHUB_TOKEN=... python3 card/build.py            # write both cards
    GITHUB_TOKEN=... python3 card/build.py --sheet d   # also write frozen frames into d/
"""
import base64, datetime as dt, json, math, os, re, sys, urllib.request

USER = "iSparshP"
MY_ORGS = ["alephgrid", "chopmark", "CSI-SRM-NCR-Chapter"]   # merged PRs here are not "upstream"
ULTRA = dt.date(2027, 2, 21)                                  # Tata Ultra, Lonavala, 50 km
HERE = os.path.dirname(os.path.abspath(__file__))

INK, PAPER, BLUE, VOLT, WHITE = "#101214", "#E4E5E1", "#1F45FF", "#C8F02C", "#FFFFFF"
BOARD, BOARD_SUB = "#F6F6F2", "#54575B"
NIGHT = "#0B0C0E"
RUNNER = dict(K=NIGHT, H=NIGHT, F=WHITE, S=VOLT, B=WHITE, L=WHITE, O=VOLT, A=VOLT, T=NIGHT)
THEMES = {   # the scene is the same blue field in both; only the bib around it changes
    "light": dict(card=PAPER, edge="#BDBFBA", text=INK, muted="#5C5F63", faint="#A6A8A3", frame=INK,
                  accent=BLUE, on_accent=WHITE),
    "dark": dict(card="#0E1013", edge="#2C3036", text=PAPER, muted="#8E9196", faint="#454950", frame="#2C3036",
                 accent=VOLT, on_accent=INK),
}
for _t in THEMES.values():
    _t.update(field=BLUE, sun=VOLT, dot=WHITE, far=.22, near=.45, ground=NIGHT, sprite=RUNNER)
# the two things I am building right now: (owner, repo, line under the name, stack, site, where it installs from)
PROJECTS = [
    ("chopmark", "chopmark", "Agents propose Postgres row changes. A person approves each cell.",
     "RUST · POSTGRES · MCP", "CHOPMARK.DEV", "NPM"),
    ("alephgrid", "alephgrid", "A spreadsheet for tables too big for Excel. One binary, one file.",
     "RUST · TYPESCRIPT · DUCKDB · MCP", "ALEPHGRID.DEV", "NPM · PYPI"),
]
# the lanes card: (name, how the work moves there, tools, which little animation runs along the lane)
LANES = [
    ("DATA INFRASTRUCTURE", "columnar, in batches", "batch",
     ["Parquet", "Arrow", "Iceberg", "Hudi", "Delta Lake", "DataFusion", "DuckDB", "Spark", "Redshift"]),
    ("STREAMING + CDC", "one event at a time", "stream",
     ["Kafka", "Amazon MSK", "Debezium", "Kafka Connect", "Temporal", "Airflow"]),
    ("AI + INFERENCE", "one token at a time", "token",
     ["LLM agents", "MCP servers", "Evals", "LiteLLM", "Langfuse", "SIMD vector kernels"]),
    ("SYSTEMS", "close to the metal", "zip",
     ["Rust", "Python", "C++", "SQL", "TypeScript", "Postgres", "Docker", "AWS", "Azure"]),
]
STARTS = [("21 FEB 2027", "50K TATA ULTRA"), ("PREPARING", "HYROX PRO"), ("IN TRAINING", "IRONMAN 70.3")]


# ---------------------------------------------------------------- live numbers
def fetch(token):
    query = ("query($login:String!,$m:String!,$o:String!){user(login:$login){contributionsCollection{contributionCalendar"
             "{totalContributions weeks{contributionDays{date contributionCount}}}}}"
             "merged:search(query:$m,type:ISSUE,first:50){issueCount nodes{...on PullRequest{number title mergedAt repository{name}}}}"
             "open:search(query:$o,type:ISSUE,first:20){nodes{...on PullRequest{number repository{name}}}}"
             + "".join(f'p{i}:repository(owner:"{o}",name:"{n}"){{defaultBranchRef{{target{{...on Commit{{history{{totalCount}}}}}}}}'
                       f'releases(first:1,orderBy:{{field:CREATED_AT,direction:DESC}}){{totalCount nodes{{tagName}}}}}}'
                       for i, (o, n, *_) in enumerate(PROJECTS)) + "}")
    mine = f"author:{USER} -user:{USER} " + " ".join(f"-org:{o}" for o in MY_ORGS)
    since = (dt.date.today() - dt.timedelta(days=150)).isoformat()      # older open ones are abandoned, not in review
    variables = {"login": USER, "m": "is:pr is:merged " + mine, "o": f"is:pr is:open draft:false created:>={since} " + mine}
    req = urllib.request.Request(
        "https://api.github.com/graphql", data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {token}", "User-Agent": "race-bib"})
    data = json.load(urllib.request.urlopen(req, timeout=30))["data"]
    cal = data["user"]["contributionsCollection"]["contributionCalendar"]
    weeks = [[(d["date"], d["contributionCount"]) for d in w["contributionDays"]] for w in cal["weeks"]]
    days = [d for w in weeks for d in w]
    if len(days) < 300:
        raise SystemExit(f"only {len(days)} days came back, leaving the card as it is")
    streak = 0
    for k, (_, n) in enumerate(reversed(days)):
        if n:
            streak += 1
        elif k:                     # an empty today does not break yesterday's streak
            break
    today = dt.date.fromisoformat(days[-1][0])
    return dict(year=cal["totalContributions"], week=sum(n for _, n in days[-7:]), streak=streak,
                splits=[sum(n for _, n in w) for w in weeks][-53:], upstream=data["merged"]["issueCount"],
                to_ultra=(ULTRA - today).days, today=today,
                finished=sorted(((n["mergedAt"][:10], n["repository"]["name"], n["number"], n["title"])
                                 for n in data["merged"]["nodes"] if n), reverse=True),
                on_course=[(n["repository"]["name"], n["number"]) for n in data["open"]["nodes"] if n],
                projects=[dict(commits=data[f"p{i}"]["defaultBranchRef"]["target"]["history"]["totalCount"],
                               releases=data[f"p{i}"]["releases"]["totalCount"],
                               version=(data[f"p{i}"]["releases"]["nodes"] or [{"tagName": ""}])[0]["tagName"])
                          for i in range(len(PROJECTS))])


# ---------------------------------------------------------------- the runner, 16 x 20 pixels
HEAD = ["......HHHHHH....",
        "....HHHHHHHHH...",
        "...HHHHHHHHHHH..",
        "...AAAAAAAAAAA..",
        "...HHFFFFFFFFK..",
        "...HHFFFKFFKFK..",
        "...HKFFFKFFKFK..",
        "...KFFFFFKKFFK..",
        "...KFFFFFFFFFK..",
        "....KKKKKKKKK..."]
BODY = [".....KSSSSSK....",
        ".....KSBBBSK....",
        ".....KSBBBSK....",
        ".....KSSSSSK....",
        ".....KTTTTTK...."]
STRIDE = [".....LL..LL.....",
          "....LL....LL....",
          "...LL......LL...",
          "..OO........LL..",
          "............OOO."]
PASS = ["......LL.LL.....",
        "......LL..LL....",
        "......LL...LL...",
        "......LL..OO....",
        "......OOO......."]
# (band tail, arms) per frame: pixels as (row, col, colour key)
TAIL_UP = [(2, 1, "A"), (3, 2, "A"), (2, 0, "A")]
TAIL_DOWN = [(3, 2, "A"), (3, 1, "A"), (4, 0, "A")]
ARMS_A = [(11, 12, "L"), (11, 13, "L"), (10, 14, "L"), (12, 4, "L"), (12, 3, "L"), (13, 2, "L")]
ARMS_B = [(12, 12, "L"), (12, 13, "L"), (13, 14, "L"), (11, 4, "L"), (11, 3, "L"), (10, 2, "L")]
ARMS_MID = [(12, 12, "L"), (13, 12, "L"), (12, 4, "L"), (13, 4, "L")]
FRAMES = [(STRIDE, ARMS_A, TAIL_UP, -1), (PASS, ARMS_MID, TAIL_DOWN, 0),
          (STRIDE, ARMS_B, TAIL_UP, -1), (PASS, ARMS_MID, TAIL_DOWN, 0)]
PX = 4


def sprite(frame, colours):
    legs, arms, tail, lift = frame
    grid = [list(r) for r in HEAD + BODY + legs]
    for r, c, k in arms + tail:
        grid[r][c] = k
    out = []
    for r, row in enumerate(grid):
        c = 0
        while c < len(row):
            k = row[c]
            s = c
            while c < len(row) and row[c] == k:
                c += 1
            if k != ".":
                out.append(f'<rect x="{s * PX}" y="{(r + lift) * PX}" width="{(c - s) * PX}" height="{PX}" fill="{colours[k]}"/>')
    return "".join(out)


# ---------------------------------------------------------------- one clock for everything
class Reel:
    """Every moving part is a CSS animation of the same length, so the parts stay in step."""

    def __init__(self, seconds):
        self.seconds, self.frames = seconds, {}

    def play(self, *stops):
        stops = list(stops)
        if stops[0][0] > 0:
            stops.insert(0, (0, stops[0][1]))
        if stops[-1][0] < self.seconds:
            stops.append((self.seconds, stops[-1][1]))
        body = "".join(f"{100 * t / self.seconds:.3f}%{{{css}}}" for t, css in stops)
        name = self.frames.setdefault(body, f"a{len(self.frames)}")
        return f"animation:{name} {self.seconds:g}s linear infinite"

    def on(self, *spans):
        """Shown inside the spans, hidden outside, with no fade."""
        cuts = {0.0: 0}
        for a, b in spans:
            cuts[a] = 1
            if b < self.seconds:
                cuts[b] = 0
        return self.play(*[(t, f"opacity:{v};animation-timing-function:step-end") for t, v in sorted(cuts.items())])

    def css(self):
        return "".join(f"@keyframes {n}{{{b}}}" for b, n in self.frames.items())


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def font(name):
    raw = open(os.path.join(HERE, "fonts", name), "rb").read()
    return "data:font/woff2;base64," + base64.b64encode(raw).decode()


def hills(width, base, amp, seed, step=16):
    """A soft ridge line, closed down to the bottom of the scene."""
    pts = []
    for x in range(0, int(width) + step, step):
        h = (math.sin(x / 97 + seed) + .6 * math.sin(x / 41 + seed * 2.3) + .35 * math.sin(x / 23 + seed * 5.1) + 1.95) / 3.9
        pts.append((x, base - amp * h))
    d = f"M0 {base + 60}" + "".join(f"L{x} {y:.1f}" for x, y in pts) + f"L{pts[-1][0]} {base + 60}Z"
    return d


def base_css():
    css = ("@font-face{font-family:AC;src:url(%s) format('woff2')}@font-face{font-family:MM;src:url(%s) format('woff2')}"
           % (font("archivo-cond-800.woff2"), font("martian-mono-500.woff2")))
    return css + (".d{font-family:AC,'Arial Narrow',Impact,sans-serif;font-weight:800;letter-spacing:.01em}"
                  ".m{font:500 9px MM,ui-monospace,Menlo,monospace;letter-spacing:.09em}"
                  ".s{font:500 7.6px MM,ui-monospace,Menlo,monospace;letter-spacing:.02em}")


# ---------------------------------------------------------------- drawing
W, H = 840, 410
SX, SY, SW, SH = 28, 66, 784, 184          # the scene window
GY = 152                                   # ground line inside the scene
RUN_X = 118                                # left edge of the runner inside the scene
BW, GAP, FIRST = 250, 420, 520             # checkpoint boards along the course
CYCLE, T_GO, T_STOP = 22.0, 1.4, 20.0


def draw(theme, st, freeze=None):
    th = THEMES[theme]
    sp = th["sprite"]
    reel = Reel(CYCLE)
    boards = [
        ("2021 → 2025", "SRM · B.TECH CSE", "AI & ML · one IEEE paper", {}),
        ("2025 → 2026", "REFYNE", "data & AI platform · 20M+ events a day", {}),
        ("27 SEP 2026", "FIRST MARATHON", "42.2 km · Bengaluru, before sunrise", {"finish": True}),
        ("NOV 2026 → NOW", "COGNITE", "platform team · serverless functions", {}),
        ("OPEN SOURCE", f"{st['upstream']} PRS MERGED", "Hudi · Iceberg · DataFusion Comet · Lance", {}),
        ("SHIPPING", "CHOPMARK + ALEPHGRID", "Rust · agents propose, people approve", {}),
        ("NEXT START", "50K ULTRA", "Lonavala · 21 Feb 2027 · then Ironman 70.3", {"next": True}),
    ]
    xs = [FIRST + GAP * i for i in range(len(boards))]
    scroll = xs[-1] - 330                               # the last board stops a little right of the runner
    speed = scroll / (T_STOP - T_GO)
    mid = RUN_X + 8 * PX                                # the runner's middle, in scene x

    def reach(world_x):
        """When the runner's middle passes this point of the course."""
        return T_GO + (world_x - mid) / speed

    def move(factor):
        return reel.play((0, "transform:translateX(0)"), (T_GO, "transform:translateX(0)"),
                         (T_STOP, f"transform:translateX({-scroll * factor:.1f}px)"))

    o = []
    # the bib
    o.append(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="3" fill="{th["card"]}" stroke="{th["edge"]}"/>')
    for cx, cy in ((17, 17), (W - 17, 17), (17, H - 17), (W - 17, H - 17)):
        o.append(f'<circle cx="{cx}" cy="{cy}" r="4.5" fill="{th["edge"]}"/>')
    sig = open(os.path.join(HERE, "signature.path")).read().strip()
    o.append(f'<g transform="translate(38 10) scale(.31)" fill="{th["text"]}" stroke="{th["text"]}" stroke-width="2.2" stroke-linejoin="round"><path d="{sig}"/></g>')
    o.append(f'<text class="m" x="{W - 40}" y="32" text-anchor="end" fill="{th["text"]}">BUILDER · DATA + AI INFRASTRUCTURE · RUNS LONG</text>')
    o.append(f'<text class="m" x="{W - 40}" y="48" text-anchor="end" fill="{th["muted"]}">BENGALURU · SPARSH.BUILD</text>')

    # the scene
    far_w, near_w, world_w = SW + scroll * .12 + 40, SW + scroll * .3 + 40, SW + scroll + 40
    o.append(f'<defs><clipPath id="win"><rect width="{SW}" height="{SH}"/></clipPath>'
             f'<pattern id="p1" width="7" height="7" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1.1" fill="{th["dot"]}"/></pattern>'
             f'<pattern id="p2" width="5" height="5" patternUnits="userSpaceOnUse"><circle cx="1.5" cy="1.5" r="1.25" fill="{th["dot"]}"/></pattern>'
             f'<pattern id="p3" width="5" height="5" patternUnits="userSpaceOnUse" x="2.5" y="2.5"><circle cx="1.5" cy="1.5" r="1.25" fill="{th["dot"]}"/></pattern>'
             f'<pattern id="lane" width="46" height="3" patternUnits="userSpaceOnUse"><rect width="22" height="3" fill="{VOLT}"/></pattern>'
             f'<pattern id="chk" width="12" height="12" patternUnits="userSpaceOnUse"><rect width="12" height="12" fill="{WHITE}"/>'
             f'<rect width="6" height="6" fill="{INK}"/><rect x="6" y="6" width="6" height="6" fill="{INK}"/></pattern></defs>')
    o.append(f'<g transform="translate({SX} {SY})" clip-path="url(#win)">')
    o.append(f'<rect width="{SW}" height="{SH}" fill="{th["field"]}"/>')
    o.append(f'<circle cx="690" cy="46" r="27" fill="{th["sun"]}"/>')
    o.append(f'<g style="{move(.12)}" opacity="{th["far"]}"><path d="{hills(far_w, GY - 6, 92, 1.7)}" fill="url(#p1)"/></g>')
    near = hills(near_w, GY, 54, 4.2)
    o.append(f'<g style="{move(.3)}" opacity="{th["near"]}"><path d="{near}" fill="url(#p2)"/>'
             f'<path d="{near}" fill="url(#p3)" transform="translate(0 18)"/></g>')

    # the course: start flag, trees, boards, lane marks. It all slides left under the runner.
    c = []
    c.append(f'<rect x="64" y="{GY - 96}" width="3" height="96" fill="{INK}"/>'
             f'<rect x="67" y="{GY - 96}" width="58" height="19" fill="{INK}"/>'
             f'<text class="m" x="75" y="{GY - 83}" fill="{VOLT}">START</text>')
    for i, x in enumerate(xs[:-1]):
        tx, r = x + BW + (GAP - BW) / 2, (17, 13, 15)[i % 3]
        top = GY - 34 - r
        c.append(f'<rect x="{tx - 1.5:.1f}" y="{top + r:.1f}" width="3" height="{GY - top - r:.1f}" fill="{INK}"/>'
                 f'<circle cx="{tx:.1f}" cy="{top:.1f}" r="{r}" fill="{th["field"]}"/>'
                 f'<circle cx="{tx:.1f}" cy="{top:.1f}" r="{r}" fill="url(#p2)" stroke="{INK}" stroke-width="1.5"/>')
    for x, (tag, title, sub, opt) in zip(xs, boards):
        y, h = 8, 64
        t = reach(x + BW / 2)
        tag_w = len(tag) * 6.1 + 14
        c.append(f'<rect x="{x + 28}" y="{y + h}" width="3" height="{GY - y - h}" fill="{INK}"/>'
                 f'<rect x="{x + BW - 31}" y="{y + h}" width="3" height="{GY - y - h}" fill="{INK}"/>'
                 f'<rect x="{x + 3}" y="{y + 3}" width="{BW}" height="{h}" fill="{INK}" opacity=".28"/>'
                 f'<rect x="{x}" y="{y}" width="{BW}" height="{h}" fill="{BOARD}" stroke="{INK}" stroke-width="1.5"/>')
        if opt.get("next"):
            blink = reel.on((0, T_STOP + .1), (T_STOP + .3, T_STOP + .5), (T_STOP + .7, T_STOP + .9), (T_STOP + 1.1, CYCLE))
            c.append(f'<g style="{blink}"><rect x="{x + 12}" y="{y + 9}" width="{tag_w:.0f}" height="15" fill="{BLUE}"/>'
                     f'<text class="m" x="{x + 19}" y="{y + 20}" fill="{WHITE}">{esc(tag)}</text></g>')
        else:
            c.append(f'<rect x="{x + 12}" y="{y + 9}" width="{tag_w:.0f}" height="15" fill="{INK}"/>'
                     f'<text class="m" x="{x + 19}" y="{y + 20}" fill="{VOLT}">{esc(tag)}</text>')
            bx, by = x + BW - 27, y + 9
            c.append(f'<rect x="{bx}" y="{by}" width="15" height="15" fill="none" stroke="{INK}" stroke-width="1.5"/>'
                     f'<g style="opacity:0;{reel.on((t, CYCLE))}"><rect x="{bx}" y="{by}" width="15" height="15" fill="{BLUE}"/>'
                     f'<path d="M{bx + 3.5} {by + 7.5}l3 3 5-6" fill="none" stroke="{WHITE}" stroke-width="2"/></g>')
        if opt.get("finish"):
            c.append(f'<text class="d" x="{x + 12}" y="{y + 43}" font-size="21" fill="{INK}">{esc(title)}</text>'
                     f'<text class="s" x="{x + 12}" y="{y + 53}" fill="{BOARD_SUB}">{esc(sub)}</text>'
                     f'<rect x="{x + .75}" y="{y + h - 6.75}" width="{BW - 1.5}" height="6" fill="url(#chk)"/>')
            t_medal = reach(x + BW / 2 - 20)
        else:
            c.append(f'<text class="d" x="{x + 12}" y="{y + 47}" font-size="23" fill="{INK}">{esc(title)}</text>'
                     f'<text class="s" x="{x + 12}" y="{y + 58}" fill="{BOARD_SUB}">{esc(sub)}</text>')
    o.append(f'<g style="{move(1)}">{"".join(c)}</g>')
    o.append(f'<rect y="{GY}" width="{SW}" height="{SH - GY}" fill="{th["ground"]}"/>')
    o.append(f'<g style="{move(1)}"><rect y="{GY + 8}" width="{world_w:.0f}" height="3" fill="url(#lane)"/></g>')

    passed = [reach(x + BW / 2) for x in xs[:-1]]
    for k in range(len(passed) + 1):
        span = (passed[k - 1] if k else 0, passed[k] if k < len(passed) else CYCLE)
        o.append(f'<text class="m" x="{SW - 12}" y="{SH - 8}" text-anchor="end" fill="{VOLT}" '
                 f'style="opacity:{int(k == 0)};{reel.on(span)}">CHECKPOINT {k} / {len(passed)}</text>')

    # the runner: four frames on a 0.4 s loop, a hop and a medal after the tape
    hop = reel.play((0, "transform:translateY(0)"),
                    (t_medal, "transform:translateY(0);animation-timing-function:cubic-bezier(.2,.8,.4,1)"),
                    (t_medal + .2, "transform:translateY(-24px);animation-timing-function:cubic-bezier(.6,0,.8,.4)"),
                    (t_medal + .44, "transform:translateY(0);animation-timing-function:cubic-bezier(.2,.8,.4,1)"),
                    (t_medal + .6, "transform:translateY(-10px);animation-timing-function:cubic-bezier(.6,0,.8,.4)"),
                    (t_medal + .78, "transform:translateY(0)"))
    o.append(f'<g transform="translate({RUN_X} {GY - 20 * PX})"><g style="{hop}" shape-rendering="crispEdges">')
    for k in (0, 1):
        o.append(f'<rect class="puff{k}" x="{4 - k * 6}" y="{20 * PX - 7 - k * 3}" width="4" height="4" fill="{WHITE}"/>')
    for i, fr in enumerate(FRAMES):
        o.append(f'<g class="f{i}" style="opacity:{1 if i == 1 else 0}">{sprite(fr, sp)}</g>')
    o.append(f'<g style="opacity:0;{reel.on((t_medal + .25, CYCLE))}" shape-rendering="geometricPrecision">'
             f'<path d="M28 41l6 9 6-9" fill="none" stroke="{INK}" stroke-width="2"/>'
             f'<circle cx="34" cy="53" r="5" fill="{th["field"]}" stroke="{INK}" stroke-width="1.6"/></g>')
    o.append('</g></g>')

    # confetti at the tape
    bits = [(-58, -66, WHITE), (-30, -84, INK), (-6, -70, sp["S"]), (22, -88, WHITE), (46, -64, INK),
            (70, -78, sp["S"]), (-44, -40, sp["S"]), (58, -40, WHITE), (10, -52, INK), (86, -52, WHITE)]
    for dx, dy, col in bits:
        fly = reel.play((0, "opacity:0;transform:translate(0,0)"),
                        (t_medal, "opacity:0;transform:translate(0,0);animation-timing-function:cubic-bezier(.1,.7,.3,1)"),
                        (t_medal + .04, "opacity:1;animation-timing-function:cubic-bezier(.1,.7,.3,1)"),
                        (t_medal + .5, f"opacity:1;transform:translate({dx}px,{dy}px);animation-timing-function:cubic-bezier(.5,0,.9,.5)"),
                        (t_medal + 1.15, f"opacity:0;transform:translate({dx * 1.25:.0f}px,{dy + 62}px)"))
        o.append(f'<rect x="{mid - 3}" y="{GY - 44}" width="6" height="6" fill="{col}" style="opacity:0;{fly}"/>')

    # "GO" before the first step
    go = reel.play((0, "opacity:0;transform:scale(.3)"),
                   (.65, "opacity:0;transform:scale(.3);animation-timing-function:cubic-bezier(.3,1.6,.5,1)"),
                   (.9, "opacity:1;transform:scale(1)"), (2.0, "opacity:1;transform:scale(1);animation-timing-function:ease-in"),
                   (2.3, "opacity:0;transform:scale(1) translateX(-50px)"))
    o.append(f'<g style="opacity:0;transform-box:fill-box;transform-origin:left bottom;{go}">'
             f'<rect x="{RUN_X + 72}" y="{GY - 104}" width="54" height="30" fill="{INK}"/>'
             f'<text class="d" x="{RUN_X + 81}" y="{GY - 80}" font-size="26" fill="{VOLT}">GO!</text></g>')

    won = reel.play((0, "opacity:0;transform:scale(.3)"),
                    (t_medal + .1, "opacity:0;transform:scale(.3);animation-timing-function:cubic-bezier(.3,1.6,.5,1)"),
                    (t_medal + .35, "opacity:1;transform:scale(1)"), (t_medal + 2.0, "opacity:1;transform:scale(1);animation-timing-function:ease-in"),
                    (t_medal + 2.3, "opacity:0;transform:scale(1) translateX(-50px)"))
    o.append(f'<g style="opacity:0;transform-box:fill-box;transform-origin:left bottom;{won}">'
             f'<rect x="{RUN_X + 74}" y="{GY - 62}" width="104" height="30" fill="{INK}"/>'
             f'<text class="d" x="{RUN_X + 83}" y="{GY - 39}" font-size="24" fill="{VOLT}">FINISHER!</text></g>')

    # the loop's cut: the scene dips to the field colour and starts over
    cut = reel.play((0, "opacity:1"), (.45, "opacity:0"), (CYCLE - .65, "opacity:0"), (CYCLE - .15, "opacity:1"))
    o.append(f'<rect width="{SW}" height="{SH}" fill="{th["field"]}" style="opacity:0;{cut}"/>')
    o.append('</g>')
    o.append(f'<rect x="{SX}" y="{SY}" width="{SW}" height="{SH}" fill="none" stroke="{th["frame"]}" stroke-width="1.5"/>')

    # the tear line and the strip of live numbers
    ty = SY + SH + 17
    o.append(f'<path d="M30 {ty}H{W - 30}" stroke="{th["faint"]}" stroke-width="1.5" stroke-dasharray="2 6"/>')
    o.append(f'<text class="m" x="40" y="{ty + 26}" fill="{th["muted"]}">CONTRIBUTIONS · 12 MONTHS</text>')
    o.append(f'<text class="d" x="37" y="{ty + 100}" font-size="80" fill="{th["text"]}">{st["year"]:,}</text>')
    cells = [("THIS WEEK", f'{st["week"]:,}'), ("STREAK", f'{st["streak"]} DAYS') if st["streak"] > 1 else ("BEST WEEK", f'{max(st["splits"]):,}'),
             ("MERGED UPSTREAM", f'{st["upstream"]} PRS'), ("LONGEST RUN", "42.2 KM"), ("NEXT START", "50K ULTRA")]
    x0, pitch = 228, 114
    for k, (label, value) in enumerate(cells):
        x = x0 + k * pitch
        if label == "NEXT START" and st["to_ultra"] > 0:
            label = f'IN {st["to_ultra"]} DAY' + ("" if st["to_ultra"] == 1 else "S")
            o.append(f'<rect x="{x}" y="{ty + 14}" width="{len(label) * 6.1 + 14:.0f}" height="17" fill="{th["accent"]}"/>'
                     f'<text class="m" x="{x + 7}" y="{ty + 26}" fill="{th["on_accent"]}">{label}</text>')
        else:
            o.append(f'<text class="m" x="{x}" y="{ty + 26}" fill="{th["muted"]}">{label}</text>')
        o.append(f'<text class="d" x="{x}" y="{ty + 57}" font-size="28" fill="{th["text"]}">{value}</text>')
    # weekly splits, a year of them, on a log scale so one big week does not flatten the rest
    top = max(st["splits"]) or 1
    by, bh, bp = ty + 110, 36, 10.8
    for k, n in enumerate(st["splits"]):
        hgt = 2 if not n else 4 + (bh - 4) * math.log1p(n) / math.log1p(top)
        if k == len(st["splits"]) - 1:
            hgt = max(hgt, 4)
        last = k == len(st["splits"]) - 1
        col = th["accent"] if last else (th["text"] if n else th["faint"])
        o.append(f'<rect x="{x0 + k * bp:.1f}" y="{by - hgt:.1f}" width="8" height="{hgt:.1f}" fill="{col}"/>')
    o.append(f'<text class="m" x="{x0}" y="{by + 15}" fill="{th["muted"]}">WEEKLY SPLITS · ONE BAR PER WEEK OF COMMITS</text>')
    css = base_css()
    for i in range(4):
        css += (f"@keyframes f{i}{{0%{{opacity:{int(i == 0)}}}{i * 25}%{{opacity:1}}{i * 25 + 25}%{{opacity:0}}100%{{opacity:0}}}}"
                f".f{i}{{animation:f{i} .4s step-end infinite}}")
    css += ("@keyframes puff{0%{opacity:.7;transform:translate(0,0)}100%{opacity:0;transform:translate(-18px,-6px)}}"
            ".puff0{animation:puff .4s ease-out infinite}.puff1{animation:puff .4s ease-out infinite;opacity:0}")
    css += reel.css()
    css += "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
    if freeze is not None:
        css += f"*{{animation-play-state:paused!important;animation-delay:-{freeze}s!important}}"

    title = (f"A race bib for Sparsh Prakash. A small runner jogs past seven checkpoints: SRM, Refyne, a first marathon, "
             f"Cognite, {st['upstream']} pull requests merged upstream, Chopmark and Alephgrid, and the next start, a 50 km ultra. "
             f"{st['year']:,} contributions in the last 12 months, {st['week']} this week.")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" '
            f'aria-label="{esc(title)}"><title>{esc(title)}</title><style>{css}</style>{"".join(o)}</svg>')


MONTHS = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split()


def day(iso, year=False):
    d = dt.date.fromisoformat(iso) if isinstance(iso, str) else iso
    return f"{d.day:02d} {MONTHS[d.month - 1]}" + (f" {d.year}" if year else "")


def plain(title, limit=38):
    """A pull request title without its 'fix(scope):' prefix and '(#123)' tail, cut to fit the row."""
    t = re.sub(r"^[A-Za-z]+(\([^)]*\))?:\s*", "", title)
    t = re.sub(r"\s*\(#\d+\)$", "", t)
    return t if len(t) <= limit else t[:limit - 1].rstrip() + "…"


def draw_board(theme, st):
    """The sheet under the bib: what is finished, what is still on the course, what starts next."""
    th = THEMES[theme]
    rows, shown = st["finished"], 7
    ax, bx, right = 40, 580, W - 40
    y0, pitch = 106, 23
    o = []
    o.append(f'<text class="d" x="38" y="47" font-size="32" fill="{th["text"]}">RESULTS</text>')
    o.append(f'<text class="m" x="{right - 14}" y="41" text-anchor="end" fill="{th["muted"]}">LIVE FROM GITHUB · {day(st["today"], True)}</text>'
             f'<rect class="live" x="{right - 7}" y="33" width="7" height="7" fill="{th["accent"]}"/>')
    o.append(f'<path d="M30 62H{W - 30}" stroke="{th["faint"]}" stroke-width="1.5" stroke-dasharray="2 6"/>')

    o.append(f'<text class="m" x="{ax}" y="84" fill="{th["muted"]}">FINISHED · {st["upstream"]} MERGED UPSTREAM</text>')
    for k, (when, repo, num, title) in enumerate(rows[:shown]):
        y = y0 + k * pitch
        o.append(f'<g class="r" style="animation-delay:{k * .07:.2f}s">'
                 f'<text class="m" x="{ax}" y="{y}" fill="{th["muted"]}">{day(when)}</text>'
                 f'<text class="d" x="{ax + 58}" y="{y + 1}" font-size="15" fill="{th["text"]}">{esc(repo.upper())}</text>'
                 f'<text class="m" x="{ax + 214}" y="{y}" fill="{th["accent"]}">#{num}</text>'
                 f'<text class="s" x="{ax + 272}" y="{y - .5}" fill="{th["muted"]}">{esc(plain(title))}</text>'
                 f'<rect x="{bx - 46}" y="{y - 10}" width="12" height="12" fill="{th["accent"]}"/>'
                 f'<path d="M{bx - 43} {y - 4}l2.5 2.5 4-5" fill="none" stroke="{th["on_accent"]}" stroke-width="1.8"/>'
                 f'<path d="M{ax} {y + 8}H{bx - 34}" stroke="{th["faint"]}" stroke-width="1" opacity=".45"/></g>')
    a_end = y0 + min(len(rows), shown) * pitch
    if len(rows) > shown:
        o.append(f'<text class="m" x="{ax}" y="{a_end + 2}" fill="{th["muted"]}">+ {len(rows) - shown} MORE</text>')
        a_end += pitch

    o.append(f'<text class="m" x="{bx}" y="84" fill="{th["muted"]}">ON COURSE · {len(st["on_course"])} IN REVIEW</text>')
    y = y0
    for k, (repo, num) in enumerate(st["on_course"][:4]):
        o.append(f'<text class="d" x="{bx}" y="{y + 1}" font-size="15" fill="{th["text"]}">{esc(repo.upper())}</text>'
                 f'<text class="m" x="{right}" y="{y}" text-anchor="end" fill="{th["accent"]}">#{num}</text>'
                 f'<path d="M{bx} {y + 11}H{right}" stroke="{th["faint"]}" stroke-width="1.5" stroke-dasharray="2 5"/>'
                 f'<rect class="lap" style="animation-duration:{3.4 + k * .9:.1f}s" x="{bx}" y="{y + 7.5}" width="7" height="7" fill="{th["accent"]}"/>')
        y += 31
    y += 12
    o.append(f'<text class="m" x="{bx}" y="{y}" fill="{th["muted"]}">START LIST</text>')
    for when, what in STARTS:
        y += 22
        o.append(f'<text class="m" x="{bx}" y="{y}" fill="{th["muted"]}">{when}</text>'
                 f'<text class="d" x="{right}" y="{y + 1}" font-size="15" text-anchor="end" fill="{th["text"]}">{what}</text>')
    h = int(max(a_end, y + 14) + 16)

    css = base_css()
    css += ("@keyframes in{from{opacity:0;transform:translateX(-12px)}to{opacity:1;transform:translateX(0)}}"
            ".r{animation:in .6s cubic-bezier(.16,1,.3,1) both}"
            "@keyframes live{0%,55%{opacity:1}56%,100%{opacity:.15}}.live{animation:live 1.6s linear infinite}"
            f"@keyframes lap{{0%{{transform:translateX(0);opacity:0}}6%{{opacity:1}}92%{{opacity:1}}100%{{transform:translateX({right - bx - 7}px);opacity:0}}}}"
            ".lap{animation:lap 4s cubic-bezier(.45,0,.55,1) infinite}"
            "@media (prefers-reduced-motion:reduce){*{animation:none!important}}")
    title = (f"Results sheet. Finished: {st['upstream']} pull requests merged upstream, the latest in "
             + ", ".join(dict.fromkeys(r[1] for r in rows[:shown])) + f". On course: {len(st['on_course'])} in review. "
             "Start list: " + ", ".join(w.lower() for _, w in STARTS) + ".")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" viewBox="0 0 {W} {h}" role="img" '
            f'aria-label="{esc(title)}"><title>{esc(title)}</title><style>{css}</style>'
            f'<rect x=".5" y=".5" width="{W - 1}" height="{h - 1}" rx="3" fill="{th["card"]}" stroke="{th["edge"]}"/>{"".join(o)}</svg>')


def draw_builds(theme, st):
    """The two things I am building, each with the one move that explains it."""
    th = THEMES[theme]
    reel = Reel(8.0)
    tw, th_, ty, iw, ih = 372, 212, 78, 340, 92
    o = [f'<text class="d" x="38" y="47" font-size="32" fill="{th["text"]}">BUILDS</text>',
         f'<text class="m" x="{W - 40}" y="41" text-anchor="end" fill="{th["muted"]}">I TRY THINGS UNTIL THEY WORK</text>',
         f'<path d="M30 62H{W - 30}" stroke="{th["faint"]}" stroke-width="1.5" stroke-dasharray="2 6"/>',
         f'<defs><pattern id="st" width="5" height="5" patternUnits="userSpaceOnUse"><circle cx="1.5" cy="1.5" r="1.25" fill="{WHITE}"/></pattern>'
         f'<clipPath id="bar"><rect x="10" y="8" width="320" height="18"/></clipPath>'
         f'<clipPath id="grid"><rect x="10" y="32" width="320" height="50"/></clipPath></defs>']

    def pop(t, end, extra=""):
        return reel.play((0, f"opacity:0;transform:scale(.4){extra}"),
                         (t, f"opacity:0;transform:scale(.4){extra};animation-timing-function:cubic-bezier(.3,1.6,.5,1)"),
                         (t + .25, f"opacity:1;transform:scale(1){extra}"), (end, f"opacity:1;transform:scale(1){extra}"),
                         (end + .25, f"opacity:0;transform:scale(1){extra}"))

    for i, ((owner, repo, line, stack, site, where), live) in enumerate(zip(PROJECTS, st["projects"])):
        x = 40 + i * (tw + 16)
        o.append(f'<g transform="translate({x} {ty})">')
        o.append(f'<rect x=".5" y=".5" width="{tw - 1}" height="{th_ - 1}" fill="none" stroke="{th["faint"]}"/>')
        o.append(f'<text class="d" x="15" y="42" font-size="34" fill="{th["text"]}">{repo.upper()}</text>')
        if live["version"]:
            v = live["version"].upper()
            vw = len(v) * 6.55 + 12
            o.append(f'<rect x="{tw - 16 - vw:.0f}" y="19" width="{vw:.0f}" height="17" fill="{th["accent"]}"/>'
                     f'<text class="m" x="{tw - 16 - vw + 6:.0f}" y="31" fill="{th["on_accent"]}">{v}</text>')
        o.append(f'<text class="s" x="16" y="59" fill="{th["muted"]}">{esc(line)}</text>')
        o.append(f'<g transform="translate(16 72)"><rect width="{iw}" height="{ih}" fill="{BLUE}"/>')
        if repo == "chopmark":      # an agent proposes one cell, a person stamps it, it is applied once
            o.append(f'<text class="m" x="12" y="20" fill="{WHITE}" opacity=".85">TABLE CUSTOMERS · ID 4812</text>'
                     f'<rect x="12.5" y="30.5" width="58" height="24" fill="none" stroke="{WHITE}" opacity=".6"/>'
                     f'<text class="m" x="22" y="46" fill="{WHITE}">PLAN</text>'
                     f'<rect x="76.5" y="30.5" width="58" height="24" fill="none" stroke="{WHITE}" opacity=".6"/>'
                     f'<text class="m" x="86" y="46" fill="{WHITE}">FREE</text>'
                     f'<path d="M82 42.5H128" stroke="{VOLT}" stroke-width="2" style="{reel.on((3.8, 7.4))}"/>'
                     f'<g style="transform-box:fill-box;transform-origin:center;{pop(.7, 7.4)}">'
                     f'<path d="M142 42.5h14m-5-4l5 4-5 4" fill="none" stroke="{VOLT}" stroke-width="1.6"/>'
                     f'<rect x="164.5" y="30.5" width="58" height="24" fill="none" stroke="{VOLT}" stroke-width="1.5" stroke-dasharray="4 3"/>'
                     f'<text class="m" x="181" y="46" fill="{VOLT}">PRO</text></g>'
                     f'<g style="{reel.on((3.8, 7.4))}"><rect x="164" y="30" width="59" height="25" fill="{VOLT}"/>'
                     f'<text class="m" x="181" y="46" fill="{INK}">PRO</text></g>')
            for a, b, words in ((.7, 2.2, "THE AGENT PROPOSES ONE CELL"), (2.2, 3.6, "A PERSON READS BEFORE AND AFTER"), (3.6, 7.4, "APPROVED · WRITTEN ONCE")):
                o.append(f'<text class="m" x="12" y="78" fill="{VOLT}" style="opacity:{int(b > 7)};{reel.on((a, b))}">{words}</text>')
            stamp = reel.play((0, "opacity:0;transform:rotate(-8deg) scale(2.4)"),
                              (3.5, "opacity:0;transform:rotate(-8deg) scale(2.4);animation-timing-function:cubic-bezier(.6,0,.9,.4)"),
                              (3.68, "opacity:1;transform:rotate(-8deg) scale(1)"), (7.4, "opacity:1;transform:rotate(-8deg) scale(1)"),
                              (7.65, "opacity:0;transform:rotate(-8deg) scale(1)"))
            o.append(f'<g style="transform-box:fill-box;transform-origin:center;transform:rotate(-8deg);{stamp}">'
                     f'<rect x="240" y="27" width="88" height="32" fill="none" stroke="{VOLT}" stroke-width="2.5"/>'
                     f'<text class="d" x="249" y="49.5" font-size="18" fill="{VOLT}">APPROVED</text></g>')
        else:                       # a formula over the whole table, typed once, answered in one query
            formula = "=SUMIFS(orders[amount], orders[region], A2)"
            fw = len(formula) * 5.5
            typing = reel.play((0, f"transform:translateX(0);animation-timing-function:steps({len(formula)},end)"),
                               (2.3, f"transform:translateX({fw:.0f}px)"), (7.4, f"transform:translateX({fw:.0f}px)"),
                               (7.6, "transform:translateX(0)"))
            o.append(f'<rect x="10" y="8" width="320" height="18" fill="{NIGHT}"/>'
                     f'<text class="s" x="18" y="20.3" fill="{WHITE}">{esc(formula)}</text>'
                     f'<g clip-path="url(#bar)"><rect class="type" x="17" y="9" width="313" height="16" fill="{NIGHT}" style="{typing}"/></g>')
            rows = []
            for r in range(8):
                yy = 32 + r * 12.5
                rows.append(f'<path d="M10 {yy + 12.5}H330" stroke="{WHITE}" opacity=".35"/>')
                for c in range(4):
                    wdt = (34, 58, 22, 46, 64, 28, 52, 40)[(r % 4 * 3 + c * 5) % 8]
                    rows.append(f'<rect x="{16 + c * 80}" y="{yy + 3.5}" width="{wdt}" height="6" fill="url(#st)"/>')
            o.append(f'<g clip-path="url(#grid)"><g class="rows">{"".join(rows)}</g>'
                     + "".join(f'<path d="M{10 + c * 80}.5 32V82" stroke="{WHITE}" opacity=".35"/>' for c in range(1, 4))
                     + f'<rect x="10.5" y="32.5" width="319" height="49" fill="none" stroke="{WHITE}" opacity=".5"/></g>'
                     f'<rect x="212" y="62" width="118" height="17" fill="{NIGHT}"/>'
                     f'<text class="m" x="219" y="74" fill="{VOLT}">20,000,000 ROWS</text>')
            o.append(f'<g style="transform-box:fill-box;transform-origin:center;{pop(2.6, 7.4)}"><rect x="16" y="62" width="112" height="17" fill="{VOLT}"/>'
                     f'<text class="m" x="23" y="74" fill="{INK}">1 QUERY · 28 MS</text></g>')
        o.append('</g>')
        rel = f'{live["releases"]} RELEASE' + ("" if live["releases"] == 1 else "S")
        o.append(f'<text class="m" x="16" y="184" fill="{th["muted"]}">{stack}</text>'
                 f'<text class="m" x="16" y="200" fill="{th["text"]}">{live["commits"]:,} COMMITS · {rel}</text>'
                 f'<text class="m" x="{tw - 16}" y="184" text-anchor="end" fill="{th["accent"]}">{site}</text>'
                 f'<text class="m" x="{tw - 16}" y="200" text-anchor="end" fill="{th["muted"]}">{where}</text></g>')
    h = ty + th_ + 24
    css = base_css() + reel.css()
    css += ("@keyframes rows{from{transform:translateY(0)}to{transform:translateY(-50px)}}.rows{animation:rows .55s linear infinite}"
            "@media (prefers-reduced-motion:reduce){*{animation:none!important}.type{display:none}}")
    title = ("Builds. Chopmark: an MCP server where coding agents propose Postgres row changes and a person approves each cell. "
             "Alephgrid: a spreadsheet for tables too big for Excel, with formulas that run as one query over 20 million rows.")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" viewBox="0 0 {W} {h}" role="img" '
            f'aria-label="{esc(title)}"><title>{esc(title)}</title><style>{css}</style>'
            f'<rect x=".5" y=".5" width="{W - 1}" height="{h - 1}" rx="3" fill="{th["card"]}" stroke="{th["edge"]}"/>{"".join(o)}</svg>')


def draw_lanes(theme):
    """Four lanes, like a track: what I work in, with the work moving along each lane the way it does there."""
    th = THEMES[theme]
    left, right, y0, pitch = 262, W - 40, 78, 58
    span = right - left
    o = [f'<text class="d" x="38" y="47" font-size="32" fill="{th["text"]}">LANES</text>',
         f'<text class="m" x="{right}" y="41" text-anchor="end" fill="{th["muted"]}">WHAT I TRAIN IN, EVERY WEEK</text>',
         f'<defs><pattern id="ev" width="26" height="7" patternUnits="userSpaceOnUse"><rect width="5" height="7" fill="{th["accent"]}"/></pattern></defs>']
    for k, (name, how, kind, tools) in enumerate(LANES):
        y = y0 + k * pitch
        o.append(f'<path d="M30 {y - 15.5}H{W - 30}" stroke="{th["faint"]}" '
                 + ('stroke-width="1.5" stroke-dasharray="2 6"' if k == 0 else 'stroke-width="1" opacity=".6"') + "/>")
        o.append(f'<text class="d" x="39" y="{y + 27}" font-size="38" fill="{th["accent"]}">{k + 1}</text>'
                 f'<text class="d" x="76" y="{y + 12}" font-size="17" fill="{th["text"]}">{name}</text>'
                 f'<text class="s" x="76" y="{y + 25}" fill="{th["muted"]}">{how}</text>')
        x = left
        for t in tools:
            w = len(t) * 6.55 + 10
            o.append(f'<rect x="{x + .5:.1f}" y="{y - 2.5}" width="{w:.0f}" height="17" fill="none" stroke="{th["faint"]}"/>'
                     f'<text class="m" x="{x + 5.5:.1f}" y="{y + 9.5}" fill="{th["text"]}">{esc(t.upper())}</text>')
            x += w + 4
        ty = y + 27
        o.append(f'<path d="M{left} {ty}H{right}" stroke="{th["faint"]}" stroke-width="1.5" stroke-dasharray="2 5"/>')
        o.append(f'<clipPath id="lane{k}"><rect x="{left}" y="{ty - 5}" width="{span}" height="10"/></clipPath><g clip-path="url(#lane{k})">')
        if kind == "batch":        # three column chunks travel together
            for d in (0, -1.9):
                o.append(f'<g class="batch" style="animation-delay:{d}s" fill="{th["accent"]}">'
                         + "".join(f'<rect x="{left - 30 + i * 9}" y="{ty - 3.5}" width="7" height="7"/>' for i in range(3)) + "</g>")
        elif kind == "stream":     # a steady stream of single events
            o.append(f'<rect class="stream" x="{left - 26}" y="{ty - 3.5}" width="{span + 26}" height="7" fill="url(#ev)"/>')
        elif kind == "token":      # tokens come out one after another, then the line clears
            n = 28
            step = span / n
            o.append("".join(f'<rect x="{left + i * step:.1f}" y="{ty - 3.5}" width="{step - 4:.1f}" height="7" fill="{th["accent"]}"/>' for i in range(n))
                     + f'<rect class="token" x="{left}" y="{ty - 5}" width="{span}" height="10" fill="{th["card"]}"/>')
        else:                      # one request, there and back, fast
            o.append(f'<rect class="zip" x="{left}" y="{ty - 3.5}" width="14" height="7" fill="{th["accent"]}"/>')
        o.append("</g>")
    h = y0 + len(LANES) * pitch - 4
    css = base_css()
    css += (f"@keyframes batch{{from{{transform:translateX(0)}}to{{transform:translateX({span + 40}px)}}}}.batch{{animation:batch 3.8s linear infinite}}"
            "@keyframes stream{from{transform:translateX(0)}to{transform:translateX(26px)}}.stream{animation:stream .7s linear infinite}"
            f"@keyframes token{{0%{{transform:translateX(0);animation-timing-function:steps(28,end)}}78%,96%{{transform:translateX({span}px)}}100%{{transform:translateX(0)}}}}"
            ".token{animation:token 5.6s linear infinite}"
            f"@keyframes zip{{0%,8%{{transform:translateX(0)}}46%,54%{{transform:translateX({span - 14}px)}}92%,100%{{transform:translateX(0)}}}}"
            ".zip{animation:zip 2.2s cubic-bezier(.7,0,.2,1) infinite}"
            "@media (prefers-reduced-motion:reduce){*{animation:none!important}.token{display:none}}")
    title = "Lanes. " + " ".join(f"{k + 1}: {n.title()}: {', '.join(t)}." for k, (n, _, _, t) in enumerate(LANES))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" viewBox="0 0 {W} {h}" role="img" '
            f'aria-label="{esc(title)}"><title>{esc(title)}</title><style>{css}</style>'
            f'<rect x=".5" y=".5" width="{W - 1}" height="{h - 1}" rx="3" fill="{th["card"]}" stroke="{th["edge"]}"/>{"".join(o)}</svg>')


if __name__ == "__main__":
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise SystemExit("set GITHUB_TOKEN")
    st = fetch(token)
    for name in THEMES:
        with open(os.path.join(HERE, f"card-{name}.svg"), "w", encoding="utf-8") as f:
            f.write(draw(name, st))
        with open(os.path.join(HERE, f"results-{name}.svg"), "w", encoding="utf-8") as f:
            f.write(draw_board(name, st))
        with open(os.path.join(HERE, f"builds-{name}.svg"), "w", encoding="utf-8") as f:
            f.write(draw_builds(name, st))
        with open(os.path.join(HERE, f"lanes-{name}.svg"), "w", encoding="utf-8") as f:
            f.write(draw_lanes(name))
    if "--sheet" in sys.argv:                       # frozen frames, to look at the story without waiting for it
        out = sys.argv[sys.argv.index("--sheet") + 1]
        os.makedirs(out, exist_ok=True)
        times = [float(t) for t in sys.argv[sys.argv.index("--sheet") + 2].split(",")]
        theme = sys.argv[sys.argv.index("--sheet") + 3] if len(sys.argv) > sys.argv.index("--sheet") + 3 else "light"
        for t in times:
            with open(os.path.join(out, f"{theme}-{t:05.2f}.svg"), "w", encoding="utf-8") as f:
                f.write(draw(theme, st, freeze=t))
    print({k: v for k, v in st.items() if k not in ("splits", "finished", "on_course")})
