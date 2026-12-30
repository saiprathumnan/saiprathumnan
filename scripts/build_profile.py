#!/usr/bin/env python3
"""SP-OS profile builder.

Reads profile.json plus live data from the GitHub API and writes the HUD
graphics in assets/ and README.md. Runs in GitHub Actions on a schedule, so
the profile refreshes itself as you push to your repos.

Standard library only. Set GITHUB_TOKEN (Actions does this) for higher limits.
For an offline run, pass --repos repos.json (a list of repo objects).
"""
import json, os, re, sys, math, datetime as dt, urllib.request
from html import escape as esc
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
A = ROOT / "assets"
P = json.loads((ROOT / "profile.json").read_text(encoding="utf-8"))
USER = P["username"]
NOW = dt.datetime.now(dt.timezone.utc)

# ---------- palette and type ----------
BG, PANEL, GRID, LINE = "#04070D", "#0A1322", "#0C1A2B", "#123B52"
CY, CY2, GOLD, RED, INK, MUTE = "#00E5FF", "#8DF7FF", "#F2B84B", "#D7263D", "#D9E6F2", "#6E819A"
MONO = "'JetBrains Mono','SFMono-Regular',Consolas,'Liberation Mono',Menlo,monospace"
SANS = "'Segoe UI','Helvetica Neue',Arial,sans-serif"
W = 1000

LANG_COL = {"Python": "#3776AB", "TypeScript": "#3178C6", "JavaScript": "#F1E05A", "C": "#A8B9CC",
            "HTML": "#E34C26", "CSS": "#663399", "Java": "#B07219", "Kotlin": "#A97BFF", "Shell": "#89E051"}


# ---------- GitHub data ----------
def api(url, data=None):
    h = {"Accept": "application/vnd.github+json", "User-Agent": "sp-os-profile"}
    tok = os.environ.get("GITHUB_TOKEN")
    if tok:
        h["Authorization"] = f"Bearer {tok}"
    req = urllib.request.Request(url, data=data, headers=h)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def load_repos():
    if "--repos" in sys.argv:
        return [r for r in json.loads(Path(sys.argv[sys.argv.index("--repos") + 1]).read_text()) if not r.get("private")]
    repos, page = [], 1
    while True:  # this endpoint lists public repos only; private ones are dropped again below
        batch = api(f"https://api.github.com/users/{USER}/repos?per_page=100&page={page}&sort=pushed")
        repos += batch
        if len(batch) < 100:
            break
        page += 1
    return [r for r in repos if not r.get("private")]


def load_contrib():
    """Daily contribution counts for the last year (needs a token). None if unavailable."""
    if "--repos" in sys.argv or not os.environ.get("GITHUB_TOKEN"):
        return None
    q = {"query": "query($u:String!){user(login:$u){contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{contributionCount}}}}}}",
         "variables": {"u": USER}}
    try:
        d = api("https://api.github.com/graphql", json.dumps(q).encode())
        cal = d["data"]["user"]["contributionsCollection"]["contributionCalendar"]
        weeks = [sum(x["contributionCount"] for x in w["contributionDays"]) for w in cal["weeks"]]
        return {"total": cal["totalContributions"], "weeks": weeks[-52:]}
    except Exception as e:  # keep the build green if GraphQL is unavailable
        print("contributions skipped:", e)
        return None


def ago(iso):
    if not iso:
        return "—"
    t = dt.datetime.fromisoformat(iso.replace("Z", "+00:00"))
    s = (NOW - t).total_seconds()
    for unit, n in (("y", 31536000), ("mo", 2592000), ("d", 86400), ("h", 3600), ("m", 60)):
        if s >= n:
            return f"{int(s // n)}{unit} ago"
    return "just now"


# ---------- SVG helpers ----------
STYLE = f"""<style>
.m{{font-family:{MONO}}} .s{{font-family:{SANS}}}
@keyframes spin{{to{{transform:rotate(360deg)}}}}
@keyframes spinr{{to{{transform:rotate(-360deg)}}}}
@keyframes pulse{{0%,100%{{opacity:.55}}50%{{opacity:1}}}}
@keyframes scan{{0%{{transform:translateY(-40px)}}100%{{transform:translateY(var(--h))}}}}
@keyframes in{{from{{opacity:0;transform:translateX(-8px)}}to{{opacity:1;transform:none}}}}
@keyframes blink{{50%{{opacity:0}}}}
@keyframes fill{{from{{transform:scaleX(0)}}to{{transform:scaleX(1)}}}}
@keyframes sweep{{0%{{transform:translateX(-160px)}}100%{{transform:translateX(560px)}}}}
@keyframes tick{{to{{transform:translateX(-50%)}}}}
.spin{{transform-box:fill-box;transform-origin:center;animation:spin 18s linear infinite}}
.spinr{{transform-box:fill-box;transform-origin:center;animation:spinr 11s linear infinite}}
.pulse{{animation:pulse 2.4s ease-in-out infinite}}
.scan{{animation:scan 5s linear infinite}}
.in{{opacity:0;animation:in .5s ease-out forwards}}
.blink{{animation:blink 1.1s steps(1) infinite}}
.fill{{transform-box:fill-box;transform-origin:left;animation:fill 1.6s cubic-bezier(.2,.8,.2,1) both}}
.sweep{{animation:sweep 2.8s ease-in-out infinite}}
.tick{{transform-box:fill-box;animation:tick 40s linear infinite}}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important;opacity:1!important}}}}
</style>"""


def defs(h, uid):
    return f"""<defs>
<pattern id="g{uid}" width="24" height="24" patternUnits="userSpaceOnUse"><path d="M24 0H0V24" fill="none" stroke="{GRID}" stroke-width="1"/></pattern>
<linearGradient id="sc{uid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{CY}" stop-opacity="0"/><stop offset="1" stop-color="{CY}" stop-opacity=".10"/></linearGradient>
<linearGradient id="ar{uid}" x1="0" x2="1"><stop offset="0" stop-color="{RED}"/><stop offset="1" stop-color="{GOLD}"/></linearGradient>
<radialGradient id="core{uid}"><stop offset="0" stop-color="#FFFFFF"/><stop offset=".35" stop-color="{CY2}"/><stop offset="1" stop-color="{CY}" stop-opacity="0"/></radialGradient>
<filter id="gl{uid}" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="3.2" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
<clipPath id="cp{uid}"><rect x="1" y="1" width="{W-2}" height="{h-2}" rx="14"/></clipPath>
</defs>"""


def brackets(w, h, c=CY, L=22, pad=8):
    p = []
    for x, y, dx, dy in ((pad, pad, 1, 1), (w - pad, pad, -1, 1), (pad, h - pad, 1, -1), (w - pad, h - pad, -1, -1)):
        p.append(f"M{x} {y + dy * L}V{y}H{x + dx * L}")
    return f'<path d="{" ".join(p)}" fill="none" stroke="{c}" stroke-width="2" opacity=".9"/>'


def frame(h, uid, title, tag, body, accent=True):
    """A HUD panel: grid ground, scan line, corner brackets, title tab."""
    head = ""
    if title:
        tw = 26 + len(title) * 10.2
        head = (f'<path d="M0 0H{tw + 30}L{tw + 6} 34H0Z" fill="{PANEL}"/>'
                f'<rect x="0" y="0" width="5" height="34" fill="url(#ar{uid})"/>'
                f'<text x="20" y="22" class="m" font-size="14" font-weight="700" fill="{CY}" letter-spacing="3">{esc(title)}</text>'
                f'<text x="{W - 24}" y="22" class="m" font-size="11" fill="{MUTE}" text-anchor="end" letter-spacing="1.5">{esc(tag)}</text>')
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" viewBox="0 0 {W} {h}" role="img" aria-label="{esc(title or tag)}">
{STYLE}{defs(h, uid)}
<g clip-path="url(#cp{uid})">
<rect width="{W}" height="{h}" fill="{BG}"/><rect width="{W}" height="{h}" fill="url(#g{uid})" opacity=".75"/>
<rect class="scan" style="--h:{h + 40}px" x="0" y="0" width="{W}" height="40" fill="url(#sc{uid})"/>
{head}{body}
</g>
<rect x="1" y="1" width="{W - 2}" height="{h - 2}" rx="14" fill="none" stroke="{LINE}" stroke-width="1.5"/>
{brackets(W, h) if accent else ""}
</svg>"""


def wrap(text, n):
    out, line = [], ""
    for w in text.split():
        if len(line) + len(w) + 1 > n and line:
            out.append(line)
            line = w
        else:
            line = (line + " " + w).strip()
    return out + ([line] if line else [])


def reactor(cx, cy, s, uid):
    """Arc reactor: counter-rotating rings around a pulsing core."""
    return f"""<g filter="url(#gl{uid})">
<circle cx="{cx}" cy="{cy}" r="{96 * s}" fill="none" stroke="{CY}" stroke-opacity=".18" stroke-width="1"/>
<circle class="spin" cx="{cx}" cy="{cy}" r="{86 * s}" fill="none" stroke="{CY}" stroke-opacity=".55" stroke-width="{2 * s}" stroke-dasharray="{4 * s} {9 * s}"/>
<circle class="spinr" cx="{cx}" cy="{cy}" r="{68 * s}" fill="none" stroke="{CY}" stroke-width="{15 * s}" stroke-dasharray="{24 * s} {8.7 * s}" opacity=".85"/>
<circle cx="{cx}" cy="{cy}" r="{50 * s}" fill="none" stroke="{GOLD}" stroke-opacity=".8" stroke-width="{2 * s}"/>
<circle class="spin" cx="{cx}" cy="{cy}" r="{42 * s}" fill="none" stroke="{CY2}" stroke-width="{1.5 * s}" stroke-dasharray="{60 * s} {12 * s}"/>
<circle class="pulse" cx="{cx}" cy="{cy}" r="{34 * s}" fill="url(#core{uid})"/>
<circle cx="{cx}" cy="{cy}" r="{12 * s}" fill="#FFFFFF"/>
</g>"""


# ---------- panels ----------
def wordmark(x, base, uid):
    """The name as a heavy italic wordmark with a swoosh over it (assets/brand/wordmark.json)."""
    f = A / "brand" / "wordmark.json"
    if not f.exists():
        return (f'<text x="{x}" y="{base}" class="s in" style="animation-delay:.3s" font-size="50" font-weight="900" '
                f'font-style="italic" fill="#FFFFFF" letter-spacing="2">{esc(P["name"])}</text>')
    w = json.loads(f.read_text())
    right = x + w["maxx"]
    ax, ay = right + 94, base - 58          # apex of the swoosh, past the last letter
    lx, ly = x - 8, base - 50               # line starts just left of the first letter
    ex, ey = right + 2, base + 12           # tail ends below the baseline
    # thin line rising to the apex, then a long tapering tail back down to the left
    mx, my = ax + (ex - ax) * .38, ay + (ey - ay) * .38
    line = f"M{lx} {ly}L{ax} {ay}L{ax - 6} {ay + 3.4}L{lx} {ly + 1.6}Z"
    tail = f"M{ax} {ay}L{mx + 3.2} {my + 2.4}L{ex} {ey}L{mx - 3.2} {my - 2.4}Z"
    return (f'<g filter="url(#gl{uid})">'
            f'<path class="fill" style="animation-delay:.2s" d="{line}" fill="url(#ar{uid})"/>'
            f'<path class="in" style="animation-delay:1s" d="{tail}" fill="{GOLD}"/></g>'
            f'<g transform="translate({x} {base})"><path class="in" style="animation-delay:.35s" d="{w["d"]}" fill="#FFFFFF"/></g>')



def header():
    h, u = 330, "h"
    b = [reactor(170, 150, 1.25, u)]
    b.append(f'<text x="330" y="56" class="m in" style="animation-delay:.1s" font-size="13" fill="{GOLD}" letter-spacing="4">IDENTITY CONFIRMED  //  WELCOME BACK, {esc(P["callsign"])}</text>')
    b.append(wordmark(330, 138, u))
    b.append(f'<text x="330" y="182" class="m in" style="animation-delay:.6s" font-size="14" fill="{CY2}" letter-spacing="2.5">{esc(P["role"])}</text>')
    for i, (k, v) in enumerate(P["boot"]):
        y, d = 214 + i * 22, 0.9 + i * 0.35
        col = GOLD if v == "ARMED" else CY
        dots = "." * (34 - len(k))
        b.append(f'<g class="in" style="animation-delay:{d}s"><text x="330" y="{y}" class="m" font-size="13" fill="{INK}"><tspan fill="{col}">▸</tspan> {esc(k)} <tspan fill="{MUTE}">{dots}</tspan> <tspan fill="{col}" font-weight="700">[{esc(v)}]</tspan></text></g>')
    # power meter
    b.append(f'<text x="{W - 40}" y="40" class="m" font-size="11" fill="{MUTE}" text-anchor="end" letter-spacing="2">ARC OUTPUT  100%</text>')
    for i in range(10):
        b.append(f'<rect x="{W - 160 + i * 12}" y="50" width="8" height="16" rx="1.5" fill="{CY}" class="in" style="animation-delay:{.2 + i * .12}s"/>')
    # ticker
    t = "   ◆   ".join(P["ticker"]) + "   ◆   "
    b.append(f'<rect x="0" y="{h - 38}" width="{W}" height="38" fill="{PANEL}"/><rect x="0" y="{h - 38}" width="{W}" height="1" fill="{LINE}"/>')
    b.append(f'<g class="tick"><text x="0" y="{h - 14}" class="m" font-size="13" fill="{CY2}" letter-spacing="3" xml:space="preserve">{esc(t * 4)}</text></g>')
    return frame(h, u, "", P["name"], "".join(b))


def value_shape(v, x, base):
    """Dossier value as light, widely spaced HUD lettering if it was made, else plain text."""
    f = A / "brand" / "wordmark.json"
    shp = json.loads(f.read_text()).get("dossier", {}).get(v) if f.exists() else None
    if not shp:
        return f'<text x="{x}" y="{base}" class="s" font-size="16" fill="{INK}">{esc(v)}</text>'
    return f'<path transform="translate({x} {base})" d="{shp["d"]}" fill="{CY2}"/>'


def dossier():
    rows = P["dossier"]
    h, u = 64 + len(rows) * 40 + 18, "d"
    b = []
    for i, (k, v) in enumerate(rows):
        y = 70 + i * 40
        b.append(f'<g class="in" style="animation-delay:{.15 * i}s"><rect x="28" y="{y - 24}" width="{W - 56}" height="34" rx="4" fill="{PANEL}" opacity=".7"/>'
                 f'<rect x="28" y="{y - 24}" width="3" height="34" fill="{CY}"/>'
                 f'<text x="46" y="{y - 2}" class="m" font-size="12" fill="{GOLD}" letter-spacing="2.5">{esc(k)}</text>'
                 f'{value_shape(v, 230, y - 2)}</g>')
    return frame(h, u, "OPERATOR PROFILE", "SP-OS://operator", "".join(b))


def armory():
    groups = P["armory"]
    h, u = 64 + len(groups) * 52 + 10, "a"
    b = []
    for i, (k, items) in enumerate(groups):
        y = 72 + i * 52
        b.append(f'<text x="34" y="{y + 4}" class="m" font-size="12" fill="{GOLD}" letter-spacing="2.5">{esc(k)}</text>')
        x = 230
        for j, it in enumerate(items):
            w = 26 + len(it) * 8.6
            b.append(f'<g class="in" style="animation-delay:{.08 * (i * 4 + j)}s"><path d="M{x + 8} {y - 15}H{x + w}V{y + 9}L{x + w - 8} {y + 17}H{x}V{y - 7}Z" fill="{PANEL}" stroke="{CY}" stroke-opacity=".55"/>'
                     f'<text x="{x + w / 2}" y="{y + 6}" class="m" font-size="13" fill="{INK}" text-anchor="middle">{esc(it)}</text></g>')
            x += w + 12
    return frame(h, u, "ARMORY", "SP-OS://loadout", "".join(b))


def suit(mark, name, repo, blurb, stack, live, i):
    w, h, u = 490, 230, f"s{i}"
    lines = wrap(blurb, 54)
    if len(lines) > 3:
        lines = lines[:3]; lines[2] = lines[2].rstrip(".,") + "…"
    lang = live.get("language") or "—"
    lc = LANG_COL.get(lang, CY)
    b = [f'<rect width="{w}" height="{h}" fill="{BG}"/><rect width="{w}" height="{h}" fill="url(#g{u})" opacity=".75"/>',
         f'<rect class="scan" style="--h:{h + 40}px" width="{w}" height="40" fill="url(#sc{u})"/>',
         f'<rect x="0" y="0" width="{w}" height="4" fill="url(#ar{u})"/>',
         f'<text x="24" y="40" class="m" font-size="13" fill="{GOLD}" font-weight="700" letter-spacing="3">{esc(mark)}</text>',
         f'<circle class="pulse" cx="{w - 30}" cy="35" r="5" fill="{CY}"/><text x="{w - 44}" y="40" class="m" font-size="11" fill="{CY}" text-anchor="end" letter-spacing="2">ONLINE</text>',
         f'<text x="24" y="78" class="s" font-size="27" font-weight="800" fill="#FFFFFF" letter-spacing="1">{esc(name)}</text>']
    for k, ln in enumerate(lines):
        b.append(f'<text x="24" y="{108 + k * 20}" class="s" font-size="14" fill="{INK}" opacity=".9">{esc(ln)}</text>')
    x = 24
    for s in stack:
        sw = 18 + len(s) * 7.4
        b.append(f'<rect x="{x}" y="174" width="{sw}" height="22" rx="3" fill="{PANEL}" stroke="{CY}" stroke-opacity=".45"/><text x="{x + sw / 2}" y="189" class="m" font-size="11.5" fill="{CY2}" text-anchor="middle">{esc(s)}</text>')
        x += sw + 8
    b.append(f'<line x1="24" x2="{w - 24}" y1="207" y2="207" stroke="{LINE}"/>')
    b.append(f'<circle cx="30" cy="219" r="4" fill="{lc}"/><text x="40" y="223" class="m" font-size="11" fill="{MUTE}">{esc(lang)}  ·  ★ {live.get("stargazers_count", 0)}  ·  updated {esc(ago(live.get("pushed_at")))}</text>')
    b.append(f'<text x="{w - 24}" y="223" class="m" font-size="11" fill="{CY}" text-anchor="end">OPEN ▸</text>')
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(mark)} {esc(name)}">
{STYLE}{defs(h, u).replace(f'width="{W-2}"', f'width="{w-2}"')}
<g clip-path="url(#cp{u})">{"".join(b)}</g>
<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="14" fill="none" stroke="{LINE}" stroke-width="1.5"/>{brackets(w, h, L=16)}
</svg>"""


def telemetry(repos, contrib):
    own = [r for r in repos if not r.get("fork")]
    stars = sum(r.get("stargazers_count", 0) for r in own)
    langs = {}
    for r in own:
        if r.get("language"):
            langs[r["language"]] = langs.get(r["language"], 0) + max(r.get("size", 1), 1)
    tot = sum(langs.values()) or 1
    top = sorted(langs.items(), key=lambda x: -x[1])[:6]
    last = max((r.get("pushed_at") or "" for r in own), default="")
    h = 330 if contrib else 230
    u = "t"
    stats = [("BUILDS ONLINE", str(len(own))), ("STARS", str(stars)), ("LAST PUSH", ago(last))]
    if contrib:
        stats.insert(1, ("CONTRIBUTIONS / YR", str(contrib["total"])))
    b = []
    cw = (W - 56 - (len(stats) - 1) * 14) / len(stats)
    for i, (k, v) in enumerate(stats):
        x = 28 + i * (cw + 14)
        b.append(f'<g class="in" style="animation-delay:{.12 * i}s"><rect x="{x}" y="52" width="{cw}" height="74" rx="6" fill="{PANEL}" stroke="{LINE}"/>'
                 f'<text x="{x + 18}" y="76" class="m" font-size="11" fill="{GOLD}" letter-spacing="2">{esc(k)}</text>'
                 f'<text x="{x + 18}" y="112" class="m" font-size="28" font-weight="700" fill="{CY}" filter="url(#gl{u})">{esc(v)}</text></g>')
    # language power distribution
    b.append(f'<text x="28" y="156" class="m" font-size="11" fill="{GOLD}" letter-spacing="2">POWER DISTRIBUTION</text>')
    x = 28
    for i, (lg, n) in enumerate(top):
        w = (W - 56) * n / tot
        b.append(f'<rect x="{x}" y="166" width="{max(w - 3, 2)}" height="12" rx="2" fill="{LANG_COL.get(lg, CY)}" class="fill" style="animation-delay:{.3 + i * .1}s"/>')
        x += w
    x = 28
    for lg, n in top:
        label = f"{lg} {round(100 * n / tot)}%"
        b.append(f'<circle cx="{x + 5}" cy="198" r="4" fill="{LANG_COL.get(lg, CY)}"/><text x="{x + 14}" y="202" class="m" font-size="12" fill="{INK}">{esc(label)}</text>')
        x += 30 + len(label) * 7.6
    if contrib:
        wk = contrib["weeks"]
        mx = max(wk) or 1
        b.append(f'<text x="28" y="236" class="m" font-size="11" fill="{GOLD}" letter-spacing="2">REACTOR OUTPUT  //  COMMITS PER WEEK, LAST 52 WEEKS</text>')
        bw = (W - 56) / len(wk)
        for i, v in enumerate(wk):
            bh = 2 + 58 * v / mx
            b.append(f'<rect x="{28 + i * bw}" y="{306 - bh}" width="{bw - 3}" height="{bh}" rx="1.5" fill="{CY if v else GRID}" opacity="{.35 + .65 * v / mx:.2f}"/>')
    stamp = NOW.strftime("%d %b %Y, %H:%M UTC")
    return frame(h, u, "TELEMETRY", f"live  //  synced {stamp}", "".join(b))


def missions(repos):
    hidden = {re.sub(r"[^a-z0-9]", "", h.lower()) for h in P.get("hide", [])} | {USER.lower()}
    own = sorted([r for r in repos if not r.get("fork") and re.sub(r"[^a-z0-9]", "", r["name"].lower()) not in hidden],
                 key=lambda r: r.get("pushed_at") or "", reverse=True)[:5]
    h, u = 64 + len(own) * 40 + 12, "x"
    b = []
    for i, r in enumerate(own):
        y = 74 + i * 40
        lc = LANG_COL.get(r.get("language") or "", CY)
        b.append(f'<g class="in" style="animation-delay:{.12 * i}s">'
                 f'<text x="32" y="{y}" class="m" font-size="12" fill="{MUTE}">{esc(ago(r.get("pushed_at")).rjust(8))}</text>'
                 f'<text x="130" y="{y}" class="m" font-size="13" fill="{CY}">▸ push</text>'
                 f'<text x="210" y="{y}" class="s" font-size="17" font-weight="700" fill="#FFFFFF">{esc(r["name"])}</text>'
                 f'<circle cx="{W - 150}" cy="{y - 5}" r="4" fill="{lc}"/><text x="{W - 140}" y="{y}" class="m" font-size="12" fill="{INK}">{esc(r.get("language") or "—")}</text>'
                 f'<line x1="32" x2="{W - 32}" y1="{y + 14}" y2="{y + 14}" stroke="{LINE}" stroke-dasharray="2 6"/></g>')
    return frame(h, u, "MISSION LOG", "auto-updated from your latest pushes", "".join(b))


def comms_btn(label, text, i):
    w, h, u = 240, 56, f"c{i}"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(label)}">
{STYLE}<defs><linearGradient id="ar{u}" x1="0" x2="1"><stop offset="0" stop-color="{RED}"/><stop offset="1" stop-color="{GOLD}"/></linearGradient></defs>
<path d="M12 1H{w - 1}V{h - 13}L{w - 13} {h - 1}H1V13Z" fill="{PANEL}" stroke="{CY}" stroke-opacity=".6"/>
<rect x="1" y="13" width="4" height="{h - 14}" fill="url(#ar{u})"/>
<text x="22" y="24" class="m" font-size="11" fill="{GOLD}" letter-spacing="2.5">{esc(label)}</text>
<text x="22" y="43" class="m" font-size="12.5" fill="{INK}">{esc(text)}</text>
<circle class="pulse" cx="{w - 22}" cy="22" r="4" fill="{CY}"/>
</svg>"""


def footer():
    h, u = 120, "f"
    b = [reactor(W / 2, 46, .28, u),
         f'<text x="{W / 2}" y="96" class="m" font-size="14" fill="{CY2}" text-anchor="middle" letter-spacing="6">{esc(P["motto"])}</text>',
         f'<text x="{W / 2}" y="112" class="m" font-size="10" fill="{MUTE}" text-anchor="middle" letter-spacing="3">END OF TRANSMISSION</text>']
    return frame(h, u, "", "", "".join(b), accent=False)


# ---------- suit roster: synced with your public repos ----------
def roman(n):
    out = ""
    for v, r in ((1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"),
                 (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")):
        while n >= v:
            out, n = out + r, n - v
    return out


def roster(repos):
    """One suit per public repo you own. New repos get a card, deleted ones lose theirs.
    profile.json "suits" gives your own name, text and order for a repo; "hide" skips repos."""
    key = lambda n: re.sub(r"[^a-z0-9]", "", n.lower())   # "DB Sentinel" also hides db-sentinel, DBSentinel
    hide = {key(h) for h in P.get("hide", [])} | {key(USER)}
    live = {r["name"].lower(): r for r in repos
            if not r.get("fork") and not r.get("archived") and key(r["name"]) not in hide}
    out, seen = [], set()
    for name, repo, blurb, stack in P["suits"]:          # your hand-written cards first, in your order
        r = live.get(repo.lower())
        if r:
            out.append((name, r["name"], blurb, stack, r))
            seen.add(repo.lower())
    rest = sorted((r for k, r in live.items() if k not in seen), key=lambda r: r.get("pushed_at") or "", reverse=True)
    for r in rest:                                        # anything new, newest push first
        blurb = r.get("description") or f"A {r.get('language') or 'new'} build. Full briefing in the repo."
        stack = ([r["language"]] if r.get("language") else []) + [t for t in (r.get("topics") or [])][:2]
        out.append((r["name"], r["name"], blurb, stack or ["New build"], r))
    return [(f"MK-{roman(i + 1)}",) + s for i, s in enumerate(out)]


# ---------- build ----------
def main():
    repos = load_repos()
    by = {r["name"].lower(): r for r in repos}
    contrib = load_contrib()
    A.mkdir(exist_ok=True)
    files = {"header.svg": header(), "dossier.svg": dossier(), "armory.svg": armory(),
             "telemetry.svg": telemetry(repos, contrib),
             "missions.svg": missions(repos), "footer.svg": footer()}
    suits = roster(repos)
    for old in A.glob("suit-*.svg"):                      # cards for deleted repos go away
        old.unlink()
    for i, (mk, name, repo, blurb, stack, r) in enumerate(suits):
        files[f"suit-{i + 1}.svg"] = suit(mk, name, repo, blurb, stack, r, i)
    links = [(l, t, href) for l, t, href in P["comms"] if href]
    for i, (l, t, _) in enumerate(links):
        files[f"comms-{i + 1}.svg"] = comms_btn(l, t, i)
    for f, s in files.items():
        (A / f).write_text(s, encoding="utf-8")

    cards = []
    for i, (mk, name, repo, *_rest) in enumerate(suits):
        cards.append(f'<a href="https://github.com/{USER}/{repo}"><img src="assets/suit-{i + 1}.svg" width="49%" alt="{esc(mk)} {esc(name)}"/></a>')
    comms = " ".join(f'<a href="{esc(href)}"><img src="assets/comms-{i + 1}.svg" alt="{esc(l)}"/></a>'
                     for i, (l, _, href) in enumerate(links))
    readme = f"""<!-- Built by scripts/build_profile.py from profile.json. Edit profile.json, not this file. -->
<div align="center">

<img src="assets/header.svg" width="100%" alt="{esc(P['name'])}: {esc(P['role'])}"/>

<img src="assets/dossier.svg" width="100%" alt="Operator profile"/>

<img src="assets/armory.svg" width="100%" alt="Armory: languages, stack, hardware, AI and design tools"/>

<img src="assets/telemetry.svg" width="100%" alt="Live GitHub telemetry"/>

<img src="assets/missions.svg" width="100%" alt="Mission log: latest pushes"/>

{chr(10).join(cards)}

{comms}

<img src="assets/footer.svg" width="100%" alt="{esc(P['motto'])}"/>

</div>
"""
    (ROOT / "README.md").write_text(readme, encoding="utf-8")
    print(f"suits: {', '.join(m + ' ' + n for m, n, *_ in suits)}")
    print(f"built {len(files)} graphics, {len(repos)} repos, contributions={'yes' if contrib else 'no'}")


if __name__ == "__main__":
    main()
