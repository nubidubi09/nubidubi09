"""Draws the README tiles into assets/. Run: pip install fonttools uharfbuzz && python3 build.py

Text becomes shapes because GitHub blocks web fonts inside images.
One square of the grid is 100 units. Every tile gets 4 files: light/dark, desktop/phone.
"""
import io, math, pathlib, re, urllib.request
import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

OUT = pathlib.Path(__file__).parent / "assets"
FONTS = {"display": "Funnel+Display:wght@800", "sans": "Funnel+Sans:wght@500", "bold": "Funnel+Sans:wght@700",
         "dot": "Doto:wght@900", "mono": "Azeret+Mono:wght@400", "neon": "Monoton"}
B1, B2, B3, B4, PAPER, INK, NIGHT = "#0d2fd9", "#3d5afe", "#c3ccff", "#0a1660", "#e8e9ea", "#15181b", "#0b0f1a"
THEMES = {
    "light": dict(bg=PAPER, ink=INK, spark=B1, tks=(B3, INK), voronda=(B3, INK), halo=("#dfe4ff", INK),
                  oss=(B4, "#fff"), next=(INK, PAPER)),
    "dark": dict(bg=NIGHT, ink=PAPER, spark=B2, tks=(B4, "#fff"), voronda=(B4, "#fff"), halo=("#121830", PAPER),
                 oss=(B3, INK), next=(PAPER, INK)),
}
CLOUD = re.search(r'd="([^"]+)"', (OUT / "bloub-cloud.svg").read_text()).group(1)


def load(spec):
    css = urllib.request.urlopen(f"https://fonts.googleapis.com/css2?family={spec}").read().decode()
    data = urllib.request.urlopen(re.search(r"https://[^)]+\.ttf", css).group()).read()
    return TTFont(io.BytesIO(data)), hb.Font(hb.Face(data))


LOADED = {k: load(v) for k, v in FONTS.items()}


def num(v):
    return f"{v:.1f}".rstrip("0").rstrip(".")


def shape(font, size, s, x=0, y=0, track=0):
    """Text as one path string, plus its width."""
    tt, hf = LOADED[font]
    buf = hb.Buffer(); buf.add_str(s); buf.guess_segment_properties(); hb.shape(hf, buf)
    k, glyphs, pen, cx = size / tt["head"].unitsPerEm, tt.getGlyphSet(), None, x
    pen = SVGPathPen(glyphs, ntos=num)
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        assert info.codepoint, f"{font} has no glyph for a letter in {s!r}"
        glyphs[tt.getGlyphName(info.codepoint)].draw(TransformPen(pen, (k, 0, 0, -k, cx + pos.x_offset * k, y)))
        cx += pos.x_advance * k + track * size
    return pen.getCommands(), cx - x


def text(font, size, x, y, s, fill, max_w=None, track=0):
    d, w = shape(font, size, s, x, y, track)
    assert max_w is None or w <= max_w, f"{s!r} is {w:.0f} wide, has {max_w}"
    return f'<path fill="{fill}" d="{d}"/>'


def lines(font, size, x, last_y, rows, fill, lead, max_w):
    n = len(rows) - 1
    return "".join(text(font, size, x, last_y - (n - i) * lead, r, fill, max_w) for i, r in enumerate(rows))


def rect(x, y, w, h, fill, extra=""):
    return f'<rect x="{num(x)}" y="{num(y)}" width="{num(w)}" height="{num(h)}" fill="{fill}"{extra}/>'


def cell(x, y, w, h, fill, ink):
    return rect(x, y, w, h, fill, f' stroke="{ink}" stroke-width="1.4"')


def grid(x, y, w, h, step, ink, op):
    d = "".join(f"M{num(x + i * step)} {y}v{h}" for i in range(int(w / step) + 1))
    d += "".join(f"M{x} {num(y + i * step)}h{w}" for i in range(int(h / step) + 1))
    return f'<path d="{d}" stroke="{ink}" stroke-opacity="{op}" stroke-width="1.2" fill="none"/>'


def save(name, theme, phone, w, h, body, css=""):
    css = f"<style>{css}@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>" if css else ""
    f = OUT / f'{name}-{theme}{"-phone" if phone else ""}.svg'
    f.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
                 f'preserveAspectRatio="none">{css}{body}</svg>\n')


# ---- the live layer: squares split finer where the cursor is, like on benrebernik.com ----

MOUSE = [1, 1, 2, 3, 4, 5, 6, 7, 4]  # pixels per row of the cursor


def live(free, path, word, t, T=18):
    """free: empty squares (col, row). path: (time 0..1, x, y) in squares. word: (text, col, row, cols)."""
    def at(p):
        for (a, x1, y1), (b, x2, y2) in zip(path, path[1:]):
            if a <= p <= b:
                k = (p - a) / (b - a); k = k * k * (3 - 2 * k)
                return x1 + (x2 - x1) * k, y1 + (y2 - y1) * k
    pts = [at(i / 400) for i in range(400)]
    lengths, out = set(), []

    def spans(c, r, need):
        on = [3.4 - 1.05 * max(0, math.hypot(x - c - .5, y - r - .5) - .35) >= need for x, y in pts]
        starts = [i for i in range(400) if on[i] and not on[i - 1]]
        for s in starts:
            n = next(n for n in range(1, 401) if not on[(s + n) % 400])
            n = max(8, 8 * round(n / 8)); lengths.add(n)
            yield f'class="a k{n}" style="animation-delay:{num(s / 400 * T - T)}s"'

    for c, r in free:
        for level in (1, 2, 3):
            out += [f'<use href="#s{level}" x="{c * 100}" y="{r * 100}" {a}/>' for a in spans(c, r, level - .3)]
        if (c * 7 + r * 3) % 4 == 0:  # a few squares also light one tiny blue square
            sx, sy = c * 100 + 12.5 * ((c * 5 + r) % 8), r * 100 + 12.5 * ((c + r * 3) % 8)
            out += [rect(sx, sy, 12.5, 12.5, t["spark"], " " + a) for a in spans(c, r, 2.7)]
    s, wc, wr, wn = word
    _, w1 = shape("neon", 100, s)
    size = min(100 * (wn * 100 - 24) / w1, 92)
    d, w = shape("neon", size, s)
    defs = f'<path id="w" fill="{t["spark"]}" d="{d}"/>'
    wx, wy = wc * 100 + (wn * 100 - w) / 2, wr * 100 + 50 + size * .36
    for c in range(wc, wc + wn):
        defs += f'<clipPath id="c{c}"><rect x="{c * 100}" y="{wr * 100}" width="100" height="100"/></clipPath>'
        out += [f'<g clip-path="url(#c{c})"><use href="#w" x="{num(wx)}" y="{num(wy)}" {a}/></g>' for a in spans(c, wr, 1.2)]
    for i, (n, op) in enumerate(((2, .55), (4, .4), (8, .28)), 1):
        st = 100 / n
        ds = "".join(f"M{num(j * st)} 0v100M0 {num(j * st)}h100" for j in range(1, n, 2))
        defs += f'<path id="s{i}" d="{ds}" stroke="{t["ink"]}" stroke-opacity="{op}" stroke-width="1.2" fill="none"/>'
    mouse = "".join(rect(4 * i, 4 * j, 3.2, 3.2, t["ink"]) for j, n in enumerate(MOUSE) for i in range(n))
    css = f".a{{opacity:0;animation:{T}s linear infinite}}"
    for n in sorted(lengths):
        p = n / 4
        css += f".k{n}{{animation-name:k{n}}}@keyframes k{n}{{0%,{num(p)}%,to{{opacity:0}}{num(p * .3)}%,{num(p * .7)}%{{opacity:1}}}}"
    css += f".m{{animation:m {T}s ease-in-out infinite}}@keyframes m{{" + "".join(
        f"{num(p * 100)}%{{transform:translate({num(x * 100)}px,{num(y * 100)}px)}}" for p, x, y in path) + "}"
    p0 = path[0]
    return (f'<defs>{defs}</defs>{"".join(out)}',
            f'<g class="m" transform="translate({num(p0[1] * 100)} {num(p0[2] * 100)})">{mouse}</g>', css)


def hatch(x, y, w, h, t):
    return (f'<defs><pattern id="h" width="14" height="14" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
            f'<rect width="2.6" height="14" fill="{t["spark"]}" fill-opacity=".6"/></pattern></defs>'
            + cell(x, y, w, h, t["bg"], t["ink"]) + rect(x, y, w, h, "url(#h)"))


def hero(theme, t, phone):
    bg, ink = t["bg"], t["ink"]
    if phone:
        w, h, fs = 400, 500, 80
        taken = {(c, 0) for c in range(4)} | {(0, 1), (1, 1)} | {(c, r) for c in range(4) for r in (2, 3)} | {(2, 4), (3, 4)}
        path = [(0, .7, 4.3), (.12, 1.5, 4.5), (.3, 2.4, 1.4), (.55, 3.4, 1.5), (.7, 2.3, 1.3), (.88, .4, 4.6), (1, .7, 4.3)]
        word = ("HELLO", 2, 1, 2)
    else:
        w, h, fs = 1200, 600, 140
        taken = ({(c, 0) for c in range(4)} | {(c, 1) for c in range(3)} | {(c, 2) for c in range(6)}
                 | {(c, 3) for c in range(6)} | {(0, 4), (1, 4), (0, 5), (1, 5)}
                 | {(9, 4), (10, 4), (9, 5), (10, 5), (11, 3), (11, 4), (11, 5)})
        path = [(0, 6.6, 1.3), (.1, 8.2, 1.6), (.2, 9, 1.8), (.32, 9.2, 1.9), (.42, 10.8, 1.5), (.5, 8.2, 2.6), (.6, 7.4, 4.6),
                (.72, 3.6, 4.6), (.8, 3.4, 5.2), (.92, 6.6, 3.4), (1, 6.6, 1.3)]
        word = ("HELLO", 7, 1, 4)
    free = [(c, r) for r in range(h // 100) for c in range(w // 100) if (c, r) not in taken]
    layer, mouse, css = live(free, path, word, t)
    b = rect(0, 0, w, h, bg) + grid(0, 0, w, h, 100, ink, .32) + layer
    b += cell(0, 0, 100, 100, bg, ink) + text("dot", 46, 11, 88, "BR", ink)
    b += cell(100, 0, 300, 100, bg, ink) + text("bold", 25 if phone else 23, 112, 86, "benrebernik.com", ink, 270)
    # the name: capitals run exactly from line to line on desktop, like on the site
    for i, s in enumerate(("Ben", "Rebernik")):
        b += text("display", fs, 8, (i + 2) * 100 - 2, s, ink, w, -.04)
    if phone:
        b += cell(0, 300, 400, 100, bg, ink) + lines("sans", 23, 12, 364, ["I design and build AI assistants", "and software in Berlin."], ink, 28, 380)
        b += cell(200, 400, 100, 100, *t["tks"][:1], ink) + text("dot", 30, 209, 430, "TKS", t["tks"][1]) + text("mono", 13.4, 210, 489, "Innovator", t["tks"][1], 86)
        b += hatch(300, 400, 100, 100, t) + rect(304, 406, 74, 32, bg) + text("dot", 30, 309, 430, "Alps", ink) + rect(304, 474, 92, 20, bg) + text("mono", 13.4, 309, 489, "2027 next", ink, 86)
    else:
        b += cell(0, 300, 600, 100, bg, ink) + lines("sans", 30, 12, 372, ["I design and build AI assistants", "and software in Berlin."], ink, 37, 580)
        b += grid(0, 400, 200, 200, 12.5, ink, .42) + cell(0, 400, 200, 200, "none", ink)
        b += grid(500, 0, 200, 100, 25, ink, .42)
        b += cell(900, 400, 200, 200, t["tks"][0], ink) + text("dot", 38, 911, 438, "TKS", t["tks"][1]) + lines("mono", 16, 912, 585, ["Innovator at The", "Knowledge Society"], t["tks"][1], 22, 180)
        b += hatch(1100, 300, 100, 300, t) + rect(1106, 308, 88, 40, bg) + text("dot", 35, 1110, 337, "Alps", ink, 86) + rect(1106, 546, 80, 48, bg) + lines("mono", 17, 1112, 585, ["2027,", "next"], ink, 22, 80)
    save("hero", theme, phone, w, h, b + mouse, css)


# ---- project tiles ----

def frame(name, theme, t, phone, colours, title, desc, art, css=""):
    bg, fg = colours
    w, h = (200, 200) if phone else (600, 300)
    b = cell(0, 0, w, h, bg, t["ink"]) + art
    b += text("dot", 27 if phone else 46, 9 if phone else 14, 30 if phone else 48, title, fg, w - 14)
    b += lines("mono", 12.9 if phone else 17.4, 10 if phone else 16, 191 if phone else 283, desc[phone], fg, 15.5 if phone else 23, w - 14)
    save(name, theme, phone, w, h, b, css)


def bloub(theme, t, phone):
    k, cx = (2.75, 153) if phone else (6.2, 460)       # size and centre of the cloud
    nw, nh = (66, 13) if phone else (170, 30)          # the notch
    up, top = 34 * k, (8 if phone else 14) - 4.5 * k + nh * .3
    eye = lambda x, y, r: (f'<g transform="rotate({r} {x + 1.5} {y + 3})"><rect class="e" x="{x}" y="{y}" width="3" height="6.12" rx="1.5" fill="{NIGHT}"/></g>')
    art = (f'<g transform="translate({num(cx - 16 * k)} {num(top)}) scale({k})"><g class="c"><path fill="#fff" d="{CLOUD}"/>'
           f'{eye(12.64, 11.87, -6)}{eye(18.34, 11.26, -6)}</g></g>'
           f'<path fill="{NIGHT}" d="M{cx - nw / 2} 0h{nw}v{nh * .55}a{nh * .45} {nh * .45} 0 0 1-{nh * .45} {nh * .45}h-{nw - nh * .9}a{nh * .45} {nh * .45} 0 0 1-{nh * .45}-{nh * .45}z"/>')
    css = (".c{animation:c 11s ease-in-out infinite}@keyframes c{0%,72%,92%,to{transform:none}20%,52%{transform:translateY(.7px)}36%{transform:translateY(-.3px)}"
           "79%,85%{transform:translateY(-34px)}}"
           ".e{transform-box:fill-box;transform-origin:center;animation:e 11s infinite}@keyframes e{0%,17%,19%,44%,46%,48%,50%,to{transform:none}18%,45%,49%{transform:scaleY(.08)}}")
    frame("bloub", theme, t, phone, (B1, "#fff"), "Bloub",
          (["A Mac assistant that lives in the", "notch. It starts work before you ask."],
           ["A Mac assistant in the", "notch. It starts work", "before you ask."]), art, css)


def corner(phone):
    return (100, 40, 100, 12.5) if phone else (400, 0, 200, 25)  # x, y, side, small square


def voronda(theme, t, phone):
    bg, fg = t["voronda"]
    x, y, side, s = corner(phone)
    hot = B1 if theme == "light" else "#8fa0ff"
    art = rect(x, y, side, side, t["bg"]) + grid(x, y, side, side, s, t["ink"], .4)
    css, walks = "", [((1, 1), (5, 0), (0, 5), (-5, 0)), ((6, 6), (-4, 0), (0, -3), (4, 0)), ((2, 4), (0, 2), (4, 0), (0, -4))]
    for i, (start, *moves) in enumerate(walks):  # data walks around inside the machine and never leaves it
        px, py, stops = 0, 0, ["0%,8%{transform:none}"]
        for j, (dx, dy) in enumerate(moves):
            px += dx; py += dy
            assert 0 <= start[0] + px < 8 and 0 <= start[1] + py < 8, "data left the machine"
            stops.append(f"{22 + j * 25}%,{33 + j * 25}%{{transform:translate({num(px * s)}px,{num(py * s)}px)}}")
        css += f".v{i}{{animation:v{i} {9 + i * 2}s ease-in-out infinite}}@keyframes v{i}{{{''.join(stops)}to{{transform:none}}}}"
        art += rect(x + start[0] * s, y + start[1] * s, s, s, hot, f' class="v{i}"')
    b = 2.5 if phone else 5
    art += f'<rect x="{x + b / 2}" y="{y + b / 2}" width="{side - b}" height="{side - b}" fill="none" stroke="{t["ink"]}" stroke-width="{b}"/>'
    frame("voronda", theme, t, phone, (bg, fg), "Voronda",
          (["Private AI software for schools. It", "runs on hardware the school controls."],
           ["Private AI software", "for schools, on", "hardware they control."]), art, css)


def halo(theme, t, phone):
    bg, fg = t["halo"]
    cx, cy, s, n = (146, 84, 6.25, 5) if phone else (460, 128, 12.5, 6)
    planet = ""
    for i in range(-n, n):
        for j in range(-n, n):
            x, y = i + .5, j + .5
            if math.hypot(x, y) < n:
                shade = x * .7 + y * .7 + ((i * 3 + j * 5) % 4) * .5
                planet += rect(cx + i * s, cy + j * s, s + .2, s + .2, B3 if shade < -n * .45 else B2 if shade < n * .3 else B1)
    rx, ry = n * s * 1.75, n * s * .5
    arc = lambda sweep, x0, x1: f"M{num(x0)} {cy}A{num(rx)} {num(ry)} 0 0 {sweep} {num(x1)} {cy}"
    back, front = arc(1, cx - rx, cx + rx), arc(1, cx + rx, cx - rx)
    ring = lambda d: f'<path d="{d}" fill="none" stroke="{fg}" stroke-width="{1.6 if phone else 2.4}"/>'
    moon = lambda c: rect(-s * .8, -s * .8, s * 1.6, s * 1.6, fg, f' class="{c}"')
    orbit = back + front[front.index("A"):]
    css = (f".o,.p{{offset-path:path('{orbit}');offset-rotate:0deg;offset-distance:78%;animation:o 14s linear infinite}}.o{{opacity:0;animation-name:o,b}}.p{{animation-name:o,f}}"
           "@keyframes o{from{offset-distance:78%}to{offset-distance:178%}}@keyframes b{0%,22%{opacity:0}22.01%,72%{opacity:1}72.01%,to{opacity:0}}@keyframes f{0%,22%{opacity:1}22.01%,72%{opacity:0}72.01%,to{opacity:1}}")
    art = f'<g transform="rotate(-18 {cx} {cy})">{ring(back)}{moon("o")}</g>{planet}<g transform="rotate(-18 {cx} {cy})">{ring(front)}{moon("p")}</g>'
    frame("halo", theme, t, phone, (bg, fg), "HALO",
          (["An astronaut health dashboard for", "NASA Space Apps 2026. I did the design."],
           ["Astronaut health, NASA", "Space Apps 2026.", "I did the design."]), art, css)


def oss(theme, t, phone):
    bg, fg = t["oss"]
    x, y, side, s = corner(phone)
    code, fix = (B2, "#fff") if theme == "light" else (B1, INK)
    art = grid(x, y, side, side, s, fg, .3)
    rows = {0: (0, 5), 2: (1, 6), 4: (1, 4), 6: (0, 3)}  # lines of code: indent, length
    hole = (4, 2)
    for r, (a, n) in rows.items():
        for c in range(a, a + n):
            if (c, r) != hole:
                art += rect(x + c * s, y + r * s, s, s, code)
    art += rect(x + hole[0] * s, y + hole[1] * s, s, s, fix, ' class="x"')  # the fix lands in the gap
    css = (f".x{{animation:x 7s cubic-bezier(.3,0,.2,1) infinite}}@keyframes x{{0%,70%,to{{transform:none;opacity:1}}78%{{transform:none;opacity:0}}"
           f"79%{{transform:translate({num(3 * s)}px,{-s}px);opacity:0}}83%{{transform:translate({num(3 * s)}px,{-s}px);opacity:1}}90%{{transform:translate(0,{-s}px);opacity:1}}96%{{transform:none}}}}")
    frame("open-source", theme, t, phone, (bg, fg), "Open source",
          (["Fixes merged in SwiftFormat, SwiftTerm,", "Sourcery, XcodeGen and LinearMouse."],
           ["Fixes merged in", "SwiftFormat, XcodeGen,", "SwiftTerm and more."]), art, css)


def link(name, theme, t, phone, label, title, main=False):
    bg, fg = t["next"] if main else (t["bg"], t["ink"])
    w, h = (100, 60) if phone else (300, 100)
    b = cell(0, 0, w, h, bg, t["ink"])
    if phone:
        b += text("bold", 16, 9, 49, title, fg, 86)
    else:
        b += text("mono", 16, 15, 34, label, fg, 270) + text("bold", 30, 14, 84, title, fg, 270)
    a, ax, ay = (9, w - 20, 16) if phone else (18, w - 38, 32)
    d = f"M{ax - a} {ay}h{2 * a}m-{a * .8} -{a * .8}l{a * .8} {a * .8}l-{a * .8} {a * .8}" if main else f"M{ax - a * .4} {ay + a * .4}l{a} -{a}m-{a * .8} 0h{a * .8}v{a * .8}"
    b += f'<path d="{d}" fill="none" stroke="{fg}" stroke-width="{1.8 if phone else 3}"/>'
    save(name, theme, phone, w, h, b)


for theme, t in THEMES.items():
    for phone in (False, True):
        for tile in (hero, bloub, voronda, halo, oss):
            tile(theme, t, phone)
        link("linkedin", theme, t, phone, "Profile", "LinkedIn")
        link("substack", theme, t, phone, "Weekly letter", "Substack")
        link("email", theme, t, phone, "Say hello", "Email")
        link("portfolio", theme, t, phone, "See all the work", "Portfolio", main=True)
