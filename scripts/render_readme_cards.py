#!/usr/bin/env python3
"""
Render the profile README's cards as animated SVGs into cards/.

Design: "Warm Minimal", matched to purnima-portfolio.onrender.com (warm cream
canvas #faf7f2, charcoal ink #1c1917, warm amber accent #f97316; Fraunces,
Inter, and JetBrains Mono).

Every card is a standalone SVG shown through <img>, so it uses only what GitHub
allows there: inline CSS animations, SMIL, and fonts embedded as base64 WOFF
data URIs (no JS, no external requests).

Live numbers come from data/contributions.json (scripts/fetch_contributions.py).
Run with STATIC=1 to render every animation at its final state for previews.
"""
import base64
import datetime
import json
import os
import re
from html import escape

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
DATA = os.path.join(ROOT, "data", "contributions.json")
OUT = os.path.join(ROOT, "cards")
FONTS = os.path.join(ROOT, "fonts")
PORTRAIT = os.path.join(ROOT, "purnima-ascii.svg")

# ---- Portfolio Warm Minimal tokens (from D:\Portfolio\src\app\globals.css) ----
PAPER = "#faf7f2"        # --background
SURFACE = "#ffffff"      # --surface
PAPER_DEEP = "#f3ede4"   # --surface-muted
INK = "#1c1917"          # --foreground
INK_SOFT = "#44403c"     # warm charcoal secondary body
MUTED = "#6b625b"        # --muted-foreground
RULE = "#e7ddd0"         # --border
RULE_STRONG = "#d8cbb8"  # --border-strong
ACCENT = "#f97316"       # --accent (warm amber/coral)
ACCENT_DEEP = "#ea580c"  # --chart-1 (burnt amber)
ACCENT_SOFT = "#fdecd8"  # --accent-soft
SUCCESS = "#16a34a"      # --success

W = 880  # full card width matching GitHub's README column at 100%

SERIF = "'Fraunces', Georgia, serif"
SANS = "'Inter', system-ui, -apple-system, sans-serif"
MONO = "'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, monospace"

FONT_FILES = {
    "serif": ("Fraunces", "normal", 400, "fraunces-400.woff"),
    "serif-i": ("Fraunces", "italic", 400, "fraunces-italic.woff"),
    "sans": ("Inter", "normal", 400, "inter-400.woff"),
    "sans-b": ("Inter", "normal", 600, "inter-600.woff"),
    "mono": ("JetBrains Mono", "normal", 400, "jetbrains-400.woff"),
}

BASE_CSS = """
@keyframes rise{from{opacity:0;transform:translateY(16px)}to{opacity:1;transform:none}}
@keyframes fade{from{opacity:0}to{opacity:1}}
@keyframes grow{from{transform:scaleY(0)}to{transform:scaleY(1)}}
@keyframes pop{0%{opacity:0;transform:scale(.3)}70%{opacity:1;transform:scale(1.15)}100%{opacity:1;transform:none}}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.28}}
@keyframes nudge{0%,100%{transform:none}50%{transform:translateX(4px)}}
@keyframes nudgeup{0%,100%{transform:none}50%{transform:translate(3px,-3px)}}
.r{opacity:0;animation:rise .8s cubic-bezier(.2,.7,.2,1) both;transform-box:fill-box}
.f{opacity:0;animation:fade .9s ease-out both}
.g{transform-box:fill-box;transform-origin:bottom;transform:scaleY(0);animation:grow .8s cubic-bezier(.2,.7,.2,1) both}
.p{opacity:0;transform-box:fill-box;transform-origin:center;animation:pop .4s ease-out both}
.live{animation:pulse 1.8s ease-in-out infinite}
.n{transform-box:fill-box;animation:nudge 1.8s ease-in-out infinite}
.nu{transform-box:fill-box;animation:nudgeup 1.8s ease-in-out infinite}
@keyframes tilein{0%{opacity:0;transform:translateY(90px) scale(.6) rotate(-9deg)}55%{opacity:1;transform:translateY(-10px) scale(1.05) rotate(2deg)}75%{transform:translateY(3px) scale(.98) rotate(-.8deg)}90%{transform:translateY(-1px) scale(1.01) rotate(.2deg)}100%{opacity:1;transform:none}}
@keyframes slidein{from{opacity:0;transform:translateX(-26px)}to{opacity:1;transform:none}}
@keyframes arrowin{0%{opacity:0;transform:translateX(-30px)}60%{opacity:1;transform:translateX(6px)}100%{opacity:1;transform:none}}
@keyframes roll{from{transform:translateY(60px)}to{transform:none}}
@keyframes sheen{0%{transform:translateX(-260px) skewX(-20deg)}22%,100%{transform:translateX(420px) skewX(-20deg)}}
@keyframes ring{0%{opacity:.7;transform:scale(.2)}100%{opacity:0;transform:scale(2.4)}}
@keyframes spin{from{transform:rotate(0deg)}to{transform:rotate(360deg)}}
@keyframes floatmark{0%,100%{transform:translateY(0)}50%{transform:translateY(-5px)}}
.ti{opacity:0;transform-box:fill-box;transform-origin:50% 60%;animation:tilein 1.1s cubic-bezier(.2,.8,.2,1) both}
.sl{opacity:0;transform-box:fill-box;animation:slidein .6s cubic-bezier(.2,.7,.2,1) both}
.ai{opacity:0;transform-box:fill-box;animation:arrowin .7s cubic-bezier(.2,.7,.2,1) both}
.ro{transform-box:fill-box;animation:roll .8s cubic-bezier(.15,.8,.2,1) both}
.sh{animation:sheen 5s ease-in-out infinite}
.rg{opacity:0;transform-box:fill-box;transform-origin:center;animation:ring 1s ease-out both}
.orbit{transform-box:fill-box;transform-origin:center;animation:spin 28s linear infinite}
.orbit-rev{transform-box:fill-box;transform-origin:center;animation:spin 42s linear infinite reverse}
.fl{transform-box:fill-box;animation:floatmark 5s ease-in-out infinite}
@media (prefers-reduced-motion: reduce){.r,.f,.g,.p,.live,.n,.nu,.ti,.sl,.ai,.ro,.rg,.orbit,.orbit-rev,.fl{animation:none!important;opacity:1!important;transform:none!important}.sh,.rg{display:none}}
"""


def font_face(keys):
    out = []
    for k in keys:
        fam, style, weight, fn = FONT_FILES[k]
        with open(os.path.join(FONTS, fn), "rb") as fp:
            b64 = base64.b64encode(fp.read()).decode()
        out.append(
            f"@font-face{{font-family:'{fam}';font-style:{style};font-weight:{weight};"
            f"src:url(data:font/woff;base64,{b64}) format('woff')}}"
        )
    return "".join(out)


GAP = 12
BOTTOM = 12


def svg(w, h, body, fonts, label, extra_css="", left=0, right=0, bottom=BOTTOM):
    """Card of w x h drawn at x=left inside a transparent canvas, padded so rows tile cleanly."""
    if left:
        body = f'<g transform="translate({left:.3f} 0)">{body}</g>'
    w, h = w + left + right, h + bottom
    css = font_face(fonts) + BASE_CSS + extra_css
    if os.environ.get("STATIC"):
        css += (
            ".r,.f,.g,.p,.live,.n,.nu,.ti,.sl,.ai,.ro,.orbit,.orbit-rev,.fl"
            "{animation:none!important;opacity:1!important;transform:none!important}"
            ".sh,.rg{display:none}"
        )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.3f}" height="{h}" viewBox="0 0 {w:.3f} {h}" '
        f'role="img" aria-label="{escape(label)}"><title>{escape(label)}</title>'
        f"<style>{css}</style>{body}</svg>"
    )


def write(name, content):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"wrote cards/{name} ({len(content) // 1024} KB)")


def d(s):
    return f'style="animation-delay:{s:.2f}s"'


def wrap(text, n):
    lines, line = [], ""
    for word in text.split():
        if line and len(line) + 1 + len(word) > n:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    return lines + [line] if line else lines


def wrap_slug(slug, n):
    """Wrap hyphenated repository names cleanly at '-' boundaries."""
    parts = slug.split("-")
    lines, line = [], ""
    for idx, part in enumerate(parts):
        tok = part + ("-" if idx < len(parts) - 1 else "")
        if line and len(line) + len(tok) > n:
            lines.append(line.rstrip("-"))
            line = tok
        else:
            line += tok
    if line:
        lines.append(line)
    return lines


def text_lines(x, y, lines, lh, attrs):
    return "".join(
        f'<text x="{x}" y="{y + i * lh}" {attrs}>{escape(l)}</text>'
        for i, l in enumerate(lines)
    )


# ---- 1 · hero (Warm Minimal + Animated ASCII Portrait) -----------------------
def hero():
    h = 420
    with open(PORTRAIT, "r", encoding="utf-8") as pf:
        src = pf.read()
    rows = re.findall(
        r'<text xml:space="preserve"[^>]*\by="([\d.]+)"[^>]*>(.*?)</text>',
        src,
        re.S,
    )
    portrait = []
    for i, (y, txt) in enumerate(rows):
        # Rows print in top to bottom like a terminal
        portrait.append(
            f'<text class="f" style="animation-delay:{0.25 + i * 0.018:.3f}s;animation-duration:.35s" '
            f'xml:space="preserve" x="20" y="{y}" fill="{INK}" font-size="7.2" '
            f'textLength="800" lengthAdjust="spacing">{txt}</text>'
        )
    s = 0.435

    body = f"""
<defs>
  <radialGradient id="paper-glow-tr" cx="92%" cy="6%" r="55%">
    <stop offset="0%" stop-color="{ACCENT_SOFT}" stop-opacity="0.95"/>
    <stop offset="100%" stop-color="{PAPER}" stop-opacity="0"/>
  </radialGradient>
  <radialGradient id="paper-glow-bl" cx="6%" cy="94%" r="48%">
    <stop offset="0%" stop-color="{ACCENT}" stop-opacity="0.08"/>
    <stop offset="100%" stop-color="{PAPER}" stop-opacity="0"/>
  </radialGradient>
  <linearGradient id="shine" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="640" y2="0">
    <stop offset="0" stop-color="{ACCENT_DEEP}"/><stop offset=".42" stop-color="{ACCENT_DEEP}"/>
    <stop offset=".5" stop-color="#fdba74"/><stop offset=".58" stop-color="{ACCENT_DEEP}"/>
    <stop offset="1" stop-color="{ACCENT_DEEP}"/>
    <animateTransform attributeName="gradientTransform" type="translate" values="-640 0;640 0;640 0"
      keyTimes="0;.45;1" dur="7s" begin="1.5s" repeatCount="indefinite"/>
  </linearGradient>
</defs>

<!-- Warm cream canvas + soft radial editorial washes -->
<rect width="{W}" height="{h}" rx="16" fill="{PAPER}"/>
<rect width="{W}" height="{h}" rx="16" fill="url(#paper-glow-tr)"/>
<rect width="{W}" height="{h}" rx="16" fill="url(#paper-glow-bl)"/>
<rect x="0.5" y="0.5" width="{W - 1}" height="{h - 1}" rx="15.5" fill="none" stroke="{RULE}"/>

<!-- Location kicker -->
<g class="f" {d(0.05)}>
  <text x="48" y="58" font-family="{MONO}" font-size="11.5" letter-spacing="1.6" fill="{MUTED}">ANDHRA PRADESH, INDIA</text>
</g>

<!-- Editorial display name in Fraunces -->
<text class="r" {d(0.18)} x="46" y="170" font-family="{SERIF}" font-size="88" letter-spacing="-2" fill="{INK}">Chopperla</text>
<text class="r" {d(0.32)} x="46" y="256" font-family="{SERIF}" font-style="italic" font-size="96" letter-spacing="-2.5" fill="url(#shine)">Purnima.</text>

<!-- Tagline -->
<g class="r" {d(0.52)}>
  {text_lines(48, 304, ["B.Tech (IT) undergraduate at ACET · Web Developer", "& DSA enthusiast building clean software."], 25, f'font-family="{SANS}" font-size="16.5" fill="{INK_SOFT}"')}
</g>

<!-- Bottom-left portfolio link -->
<g class="f" {d(0.75)}>
  <text x="48" y="378" font-family="{MONO}" font-size="12.5" fill="{INK}">purnima-portfolio.onrender.com</text>
  <text class="nu" x="284" y="378" font-family="{MONO}" font-size="13" fill="{ACCENT}">&#8599;</text>
</g>

<!-- Right: Monochrome charcoal-ink ASCII portrait printing in row by row -->
<g transform="translate(512 52) scale({s}) translate(-20 -37)" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace">
  {''.join(portrait)}
</g>
"""
    write(
        "hero.svg",
        svg(
            W,
            h,
            body,
            ["serif", "serif-i", "sans", "mono"],
            "Chopperla Purnima. B.Tech IT student, Web Developer and DSA enthusiast.",
        ),
    )


# ---- 2 · world tiles (BUILD / SOLVE / LEARN) ---------------------------------
TILE_W, TILE_H = 880 / 3 - 8, 210  # 285.33: two 12px gaps across the row


def count_up(num, word, x, y, attrs, begin, dur=1.1, frames=18):
    """Number counts up from 0 with SMIL <set> frames (works inside <img>)."""
    m = re.match(r"([\d.]+)(.*)", str(num))
    val, suf = float(m.group(1)), m.group(2)
    dec = len(m.group(1).split(".")[1]) if "." in m.group(1) else 0
    tail = f' <tspan font-style="italic">{escape(word)}</tspan>'
    if os.environ.get("STATIC"):
        return f'<text x="{x}" y="{y}" {attrs}>{escape(str(num))}{tail}</text>'
    out = []
    for i in range(frames + 1):
        e = 1 - (1 - i / frames) ** 3
        txt = str(num) if i == frames else f"{val * e:.{dec}f}{suf}"
        on = begin + dur * i / frames
        off = (
            ""
            if i == frames
            else f'<set attributeName="opacity" to="0" begin="{begin + dur * (i + 1) / frames:.3f}s"/>'
        )
        out.append(
            f'<text x="{x}" y="{y}" {attrs} opacity="0">{escape(txt)}{tail}'
            f'<set attributeName="opacity" to="1" begin="{on:.3f}s"/>{off}</text>'
        )
    return "".join(out)


def tile(name, label, bg, on, accent_num, num, word, blurb, delay, pos, border=None):
    lines = wrap(blurb, 33)
    blurb_svg = "".join(
        f'<text class="r" {d(delay + 0.75 + i * 0.1)} x="24" y="{148 + i * 20}" font-family="{SANS}" '
        f'font-size="13.5" fill="{on}" opacity=".90">{escape(l)}</text>'
        for i, l in enumerate(lines)
    )
    border_rect = (
        f'<rect x="0.5" y="0.5" width="{TILE_W - 1}" height="{TILE_H - 1}" rx="15.5" fill="none" stroke="{border}"/>'
        if border
        else ""
    )
    body = f"""
<defs>
  <clipPath id="card"><rect width="{TILE_W}" height="{TILE_H}" rx="16"/></clipPath>
  <clipPath id="slot"><rect x="0" y="60" width="{TILE_W}" height="64"/></clipPath>
  <linearGradient id="gl" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>
    <stop offset=".5" stop-color="#fff" stop-opacity=".28"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
</defs>
<g class="ti" {d(delay)}>
  <g clip-path="url(#card)">
    <rect width="{TILE_W}" height="{TILE_H}" fill="{bg}"/>
    <circle class="rg" {d(delay + 0.5)} cx="{TILE_W - 40}" cy="{TILE_H - 40}" r="60" fill="none" stroke="{accent_num}" stroke-opacity=".45" stroke-width="2"/>
    <rect class="sh" style="animation-delay:{delay + 1.4:.2f}s" x="0" y="-20" width="90" height="{TILE_H + 40}" fill="url(#gl)" transform="translate(-260 0)"/>
  </g>
  {border_rect}
  <text class="sl" {d(delay + 0.35)} x="24" y="38" font-family="{MONO}" font-size="11.5" letter-spacing="1.4" fill="{on}" opacity=".88">{label}</text>
  <g class="ai" {d(delay + 0.5)}><text class="n" style="animation-delay:{delay + 1.3:.2f}s" x="250" y="38" font-family="{MONO}" font-size="14" fill="{accent_num}">&#8594;</text></g>
  <g clip-path="url(#slot)"><g class="ro" {d(delay + 0.45)}>
    {count_up(num, word, 22, 110, f'font-family="{SERIF}" font-size="40" fill="{accent_num}"', delay + 0.45)}
  </g></g>
  {blurb_svg}
</g>
"""
    write(
        f"{name}.svg",
        svg(
            TILE_W,
            TILE_H,
            body,
            ["serif", "serif-i", "sans", "mono"],
            f"{label}: {num} {word}. {blurb}",
            left=4 * pos,
            right=8 - 4 * pos,
        ),
    )


# ---- 3 · activity (monthly bars) ----------------------------------------------
def activity(data):
    h = 340
    monthly = data["monthly"][-12:]
    best = max(monthly[:-1] or monthly, key=lambda m: m["total"])
    top = max(best["total"], 1)
    x0, x1, base, maxh, gap = 40, 600, 292, 140, 10
    bw = (x1 - x0 - gap * (len(monthly) - 1)) / len(monthly)
    bars = []
    for i, m in enumerate(monthly):
        partial = i == len(monthly) - 1
        is_best = m is best and m["total"] > 0
        bh = max(4, round(m["total"] / top * maxh))
        x = x0 + i * (bw + gap)
        fill = ACCENT if is_best else (RULE_STRONG if partial else INK)
        label = datetime.date.fromisoformat(m["month"] + "-01").strftime("%b")
        bars.append(
            f'<rect class="g" style="animation-delay:{2.2 + i * 0.07:.2f}s" x="{x:.1f}" y="{base - bh}" '
            f'width="{bw:.1f}" height="{bh}" rx="4" fill="{fill}"><title>{label}: {m["total"]:,}</title></rect>'
            f'<text class="f" style="animation-delay:{2.2 + i * 0.07:.2f}s" x="{x + bw / 2:.1f}" y="{base + 22}" '
            f'text-anchor="middle" font-family="{MONO}" font-size="11" fill="{MUTED}">{label}</text>'
        )
        if is_best:
            bars.append(
                f'<text class="p" style="animation-delay:3.2s" x="{x + bw / 2:.1f}" y="{base - bh - 10}" '
                f'text-anchor="middle" font-family="{MONO}" font-size="11" fill="{ACCENT_DEEP}">{m["total"]:,}</text>'
            )

    cs = data["current_streak"]["length"]
    ls = data["longest_streak"]["length"]
    day_word = "day" if cs == 1 else "days"
    streak_note = "current streak, and the longest" if cs >= ls and cs > 0 else f"current streak, longest {ls}"
    total_days = len(data["days"])
    stats = [
        (f'{cs} <tspan font-style="italic">{day_word}</tspan>', streak_note),
        (f'{data["active_days"]}<tspan fill="{MUTED}"> / {total_days}</tspan>', "days with a commit"),
        (f'{data["best_day"]["count"]}', "on the busiest day"),
    ]
    side = []
    for i, (big, small) in enumerate(stats):
        y = 104 + i * 92
        side.append(
            f'<g class="r" {d(2.6 + i * 0.15)}>'
            f'<text x="650" y="{y}" font-family="{SERIF}" font-size="38" fill="{INK}">{big}</text>'
            f'<text x="650" y="{y + 24}" font-family="{SANS}" font-size="13" fill="{MUTED}">{small}</text></g>'
        )
        if i < 2:
            side.append(
                f'<rect class="f" {d(2.6)} x="650" y="{y + 44}" width="190" height="1" fill="{RULE}"/>'
            )

    body = f"""
<rect width="{W}" height="{h}" rx="16" fill="{PAPER}"/>
<rect x="0.5" y="0.5" width="{W - 1}" height="{h - 1}" rx="15.5" fill="none" stroke="{RULE}"/>
<text class="f" {d(1.9)} x="40" y="58" font-family="{MONO}" font-size="11.5" letter-spacing="1.4" fill="{MUTED}">THE LAST 12 MONTHS ON GITHUB</text>
<text class="r" {d(2.0)} x="38" y="114" font-family="{SERIF}" font-size="50" fill="{INK}">{data["total_contributions"]:,} <tspan font-style="italic" fill="{ACCENT_DEEP}">contributions</tspan></text>
{''.join(bars)}
{''.join(side)}
"""
    write(
        "activity.svg",
        svg(
            W,
            h,
            body,
            ["serif", "serif-i", "sans", "mono"],
            f'{data["total_contributions"]:,} contributions in the last year, {cs}-day streak',
        ),
    )


# ---- 4 · repo cards -----------------------------------------------------------
REPO_W, REPO_H = 880 / 3 - 8, 188
REPOS = [
    (
        "AI-Healthcare-App",
        "AI-powered healthcare & nutrition assistant with symptom insights, diet plans, and dashboard.",
        "JavaScript",
        ACCENT,
    ),
    (
        "Student-Academic-Management-System",
        "Core Java & Oracle JDBC academic system managing students, courses, grades, and CGPA.",
        "Java",
        INK,
    ),
    (
        "Focus-Management-System",
        "Flask & MongoDB focus tracker for planning deep-work sessions and managing app block rules.",
        "Python · HTML",
        ACCENT_DEEP,
    ),
]


def repo_card(i, name, desc, lang, color, stars):
    delay = 4.6 + i * 0.12
    meta = f"{lang}  ·  ★ {stars}" if stars else f"{lang}  ·  repo"
    title_lines = wrap_slug(name, 22)
    title_svg = "".join(
        f'<text x="40" y="{39 + idx * 20}" font-family="{SANS}" font-weight="600" '
        f'font-size="16" fill="{INK}">{escape(line)}</text>'
        for idx, line in enumerate(title_lines)
    )
    desc_y = 66 + (len(title_lines) - 1) * 19
    body = f"""
<rect width="{REPO_W}" height="{REPO_H}" rx="16" fill="{PAPER}"/>
<rect x="0.5" y="0.5" width="{REPO_W - 1}" height="{REPO_H - 1}" rx="15.5" fill="none" stroke="{RULE}"/>
<g class="r" {d(delay)}>
  <rect x="24" y="30" width="8" height="8" rx="2" fill="{color}"/>
  {title_svg}
  {text_lines(24, desc_y, wrap(desc, 34), 20, f'font-family="{SANS}" font-size="13.5" fill="{INK_SOFT}"')}
  <text x="24" y="{REPO_H - 22}" font-family="{MONO}" font-size="11.5" fill="{MUTED}">{escape(meta)}</text>
</g>
"""
    write(
        f"repo-{name}.svg",
        svg(
            REPO_W,
            REPO_H,
            body,
            ["sans", "sans-b", "mono"],
            f"{name}: {desc}",
            left=4 * i,
            right=8 - 4 * i,
        ),
    )


def section_title(text, italic, theme):
    fg = "#f5efe7" if theme == "dark" else INK
    accent = "#fb923c" if theme == "dark" else ACCENT_DEEP
    body = (
        f'<text class="r" {d(4.4)} x="2" y="46" font-family="{SERIF}" font-size="34" fill="{fg}">{escape(text)} '
        f'<tspan font-style="italic" fill="{accent}">{escape(italic)}</tspan></text>'
    )
    write(
        f"title-coding-{theme}.svg",
        svg(W, 64, body, ["serif", "serif-i"], f"{text} {italic}", bottom=0),
    )


# ---- 5 · amber contribution graph ---------------------------------------------
AMBER = [PAPER_DEEP, ACCENT_SOFT, "#fdba74", "#fb923c", ACCENT, "#c2410c"]


def level_for(c):
    return 0 if c == 0 else 1 if c <= 2 else 2 if c <= 5 else 3 if c <= 10 else 4 if c <= 20 else 5


def heatmap(data):
    days = data["days"]
    first = datetime.date.fromisoformat(days[0]["date"])
    lead = (first.weekday() + 1) % 7  # sunday = 0
    cell, step, gx, gy = 12, 15, 44, 96
    cells, months, seen = [], [], set()
    for i, day in enumerate(days):
        k = i + lead
        col, row = divmod(k, 7)
        date = datetime.date.fromisoformat(day["date"])
        if date.day <= 7 and (date.year, date.month) not in seen and row == 0:
            seen.add((date.year, date.month))
            months.append((col, date.strftime("%b")))
        c = day["count"]
        delay = 1.0 + col * 0.03 + row * 0.02
        cells.append(
            f'<rect class="p" style="animation-delay:{delay:.2f}s" x="{gx + col * step}" y="{gy + row * step}" '
            f'width="{cell}" height="{cell}" rx="3" fill="{AMBER[level_for(c)]}">'
            f'<title>{day["date"]}: {c} contribution{"s" if c != 1 else ""}</title></rect>'
        )
    ncols = (len(days) + lead + 6) // 7
    right = gx + ncols * step - 3
    labels = "".join(
        f'<text x="{gx + col * step}" y="{gy + 7 * step + 16}" font-family="{MONO}" font-size="11" fill="{MUTED}">{m}</text>'
        for col, m in months
        if col < ncols - 12
    )
    legend_x = right - len(AMBER) * 14
    legend = "".join(
        f'<rect x="{legend_x + i * 14}" y="{gy + 7 * step + 6}" width="11" height="11" rx="2.5" fill="{c}"/>'
        for i, c in enumerate(AMBER)
    )
    h = gy + 7 * step + 44
    body = f"""
<rect width="{W}" height="{h}" rx="16" fill="{PAPER}"/>
<rect x="0.5" y="0.5" width="{W - 1}" height="{h - 1}" rx="15.5" fill="none" stroke="{RULE}"/>
<text class="r" {d(0.8)} x="42" y="62" font-family="{SERIF}" font-size="34" fill="{INK}">Every day, <tspan font-style="italic" fill="{ACCENT_DEEP}">in amber</tspan></text>
<text class="f" {d(0.8)} x="{right}" y="60" text-anchor="end" font-family="{MONO}" font-size="11.5" letter-spacing="1.2" fill="{MUTED}">REFRESHED DAILY</text>
{''.join(cells)}
<g class="f" {d(2.4)}>{labels}
<text x="{legend_x - 8}" y="{gy + 7 * step + 16}" text-anchor="end" font-family="{MONO}" font-size="11" fill="{MUTED}">less</text>
{legend}
<text x="{legend_x + len(AMBER) * 14 + 2}" y="{gy + 7 * step + 16}" font-family="{MONO}" font-size="11" fill="{MUTED}">more</text></g>
"""
    write(
        "heatmap.svg",
        svg(
            W,
            h,
            body,
            ["serif", "serif-i", "mono"],
            f'Contribution graph: {data["total_contributions"]:,} contributions in the last year',
        ),
    )


if __name__ == "__main__":
    with open(DATA, "r", encoding="utf-8") as f:
        data = json.load(f)
    pstats = data.get("portfolio_stats", {})
    public_repos = pstats.get("public_repos", 11)
    total_solved = pstats.get("total_solved", 1241)
    lc_solved = pstats.get("leetcode_solved", 145)
    cc_stars = pstats.get("codechef_stars", "2★")
    gfg_solved = pstats.get("gfg_solved", 221)
    hr_badges = pstats.get("hackerrank_badges", 5)
    stars = pstats.get("repo_stars", {})

    hero()
    tile(
        "build",
        "BUILD",
        ACCENT_DEEP,
        "#ffffff",
        "#ffffff",
        str(public_repos),
        "repos",
        "Web apps & systems in React, Next.js, Flask & Java — from AI Healthcare to FocusFlow.",
        3.1,
        0,
    )
    tile(
        "solve",
        "SOLVE",
        INK,
        PAPER,
        "#fb923c",
        f"{total_solved}+",
        "solved",
        f"LeetCode ({lc_solved}), CodeChef ({cc_stars}), GeeksforGeeks ({gfg_solved}) & HackerRank ({hr_badges} badges).",
        3.35,
        1,
    )
    tile(
        "learn",
        "LEARN",
        ACCENT_SOFT,
        INK,
        ACCENT_DEEP,
        "24",
        "certs",
        "Anthropic, Oracle, Red Hat, Cisco & LinkedIn — alongside an 8.96 B.Tech IT CGPA.",
        3.6,
        2,
        border=RULE_STRONG,
    )
    activity(data)
    for i, (name, desc, lang, color) in enumerate(REPOS):
        repo_card(i, name, desc, lang, color, stars.get(name, 0))
    section_title("Selected", "repositories", "dark")
    section_title("Selected", "repositories", "light")
    heatmap(data)
