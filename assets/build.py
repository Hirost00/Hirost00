#!/usr/bin/env python3
"""Generate the README artwork (hero and section headings).

Lettering is converted to outlines, so it looks the same on every device.
Font: Outfit (SIL Open Font License 1.1), e.g. from the npm package
@fontsource/outfit.

    pip install --require-hashes -r assets/requirements.txt
    python3 assets/build.py path/to/outfit-latin-700-normal.woff2
"""
import sys
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

OUT = Path(__file__).parent

THEMES = {
    "light": dict(panel="#FFD23F", word="#1B1B1F", text="#1F2328",
                  accent="#F2B705", line="#1F2328"),
    "dark": dict(panel="#232838", word="#FFD23F", text="#F0F6FC",
                 accent="#FFD23F", line="#8B949E"),
}
WHITE, PUPIL = "#FFFFFF", "#1B1B1F"
LOOP = "6s"  # cycle of the heading icons

font = TTFont(sys.argv[1])
glyphs, cmap = font.getGlyphSet(), font.getBestCmap()
upm = font["head"].unitsPerEm


def advance(text, size):
    return sum(glyphs[cmap[ord(c)]].width for c in text) * size / upm


def outline(text, x, y, size):
    """SVG path data for text with its baseline at (x, y)."""
    s, d = size / upm, []
    for c in text:
        g = glyphs[cmap[ord(c)]]
        pen = SVGPathPen(glyphs, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
        g.draw(TransformPen(pen, (s, 0, 0, -s, x, y)))
        d.append(pen.getCommands())
        x += g.width * s
    return "".join(d)


def zero_contours():
    """(outer, counter) contours of the glyph "0", largest first."""
    rec = DecomposingRecordingPen(glyphs)
    glyphs[cmap[ord("0")]].draw(rec)
    contours, cur = [], []
    for op, args in rec.value:
        cur.append((op, args))
        if op in ("closePath", "endPath"):
            box = BoundsPen(None)
            for o, a in cur:
                getattr(box, o)(*a)
            contours.append((cur, box.bounds))
            cur = []
    contours.sort(key=lambda c: c[1][0] - c[1][2])
    return contours[:2]


OUTER, COUNTER = zero_contours()


def eye(x, y, size, ring, uid):
    """A "0" whose counter is an eye. Its resting state is open, looking ahead."""
    s = size / upm

    def path(contour):
        pen = SVGPathPen(None, ntos=lambda v: f"{v:.1f}")
        t = TransformPen(pen, (s, 0, 0, -s, x, y))
        for op, args in contour[0]:
            getattr(t, op)(*args)
        return pen.getCommands()

    x0, y0, x1, y1 = COUNTER[1]
    cx, cy = x + (x0 + x1) / 2 * s, y - (y0 + y1) / 2 * s
    r = (x1 - x0) * s * 0.36
    white = path(COUNTER)
    return (
        f'<path d="{path(OUTER)}" fill="{ring}"/>'
        f'<clipPath id="{uid}"><path d="{white}"/></clipPath>'
        f'<g class="lid" style="transform-origin:{cx:.1f}px {cy:.1f}px">'
        f'<path class="white" d="{white}" fill="{WHITE}"/>'
        f'<g clip-path="url(#{uid})"><g class="pupil">'
        f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="{PUPIL}"/>'
        f'<circle cx="{cx + r * .35:.1f}" cy="{cy - r * .35:.1f}" r="{r * .28:.1f}" fill="{WHITE}"/>'
        f"</g></g></g>"
    )


def svg(w, h, label, css, body):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
        f'role="img" aria-label="{label}"><title>{label}</title><style>{css}'
        "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
        f"</style>{body}</svg>\n"
    )


BLINK = "@keyframes blink{0%,94%,100%{transform:scaleY(1)}97%{transform:scaleY(.04)}}"


def hero(theme, narrow):
    t = THEMES[theme]
    w, h, size, base = (600, 180, 122, 133) if narrow else (1200, 260, 224, 209)
    x = (w - advance("Hirost00", size)) / 2
    zero = advance("0", size)
    ex = x + advance("Hirost", size)
    look = (COUNTER[1][2] - COUNTER[1][0]) * size / upm * 0.2
    # Plain lettering first; then the zeros wake up, look around and settle.
    css = BLINK + (
        "@keyframes wake{0%,100%{transform:scaleY(1)}45%,55%{transform:scaleY(.04)}}"
        f"@keyframes whiten{{from{{fill:{t['panel']}}}to{{fill:{WHITE}}}}}"
        "@keyframes show{from{opacity:0}to{opacity:1}}"
        "@keyframes look{0%,100%{transform:translate(0,0)}"
        f"15%,40%{{transform:translate({-look:.1f}px,0)}}"
        f"55%,80%{{transform:translate({look:.1f}px,{look * .3:.1f}px)}}}}"
        ".lid{animation:wake .5s 1.8s ease-in-out,blink 7s 6s infinite}"
        ".white{animation:whiten .01s 2.05s both}"
        ".pupil{animation:show .01s 2.05s both,look 2.8s 2.6s ease-in-out}"
    )
    body = (
        f'<rect width="{w}" height="{h}" rx="20" fill="{t["panel"]}"/>'
        f'<path d="{outline("Hirost", x, base, size)}" fill="{t["word"]}"/>'
        + eye(ex, base, size, t["word"], "a") + eye(ex + zero, base, size, t["word"], "b")
    )
    return svg(w, h, "Hirost00", css, body)


def heading(theme, label, scene):
    t = THEMES[theme]
    h, size, base = 72, 36, 50
    sx = round(advance(label, size) + 22, 1)
    css, art, width = scene(t, sx)
    body = f'<path d="{outline(label, 0, base, size)}" fill="{t["text"]}"/><g class="scene">{art}</g>'
    # Play, hold, fade out, repeat.
    css += (
        "@keyframes fade{0%{opacity:0}1%,93%{opacity:1}99%,100%{opacity:0}}"
        f".scene{{animation:fade {LOOP} infinite}}"
    )
    # Fixed width keeps all headings at the same scale.
    assert sx + width <= 520, (label, sx + width)
    return svg(520, h, label, css, body)


def stack_scene(t, x):
    # Each block lands 10% of the cycle after the one below it.
    css = "".join(
        f"@keyframes drop{i}{{0%,{10 * i}%{{transform:translateY(-76px);animation-timing-function:ease-in}}"
        f"{10 * i + 7}%{{transform:translateY(0)}}{10 * i + 8.5}%{{transform:translateY(-4px)}}"
        f"{10 * i + 10}%,100%{{transform:translateY(0)}}}}"
        f".b{i}{{animation:drop{i} {LOOP} infinite}}"
        for i in range(3)
    )
    fills = [t["accent"], t["line"], t["accent"]]
    art = "".join(
        f'<rect class="b{i}" x="{x + dx}" y="{42 - 17 * i}" '
        f'width="40" height="15" rx="3" fill="{fills[i]}"/>'
        for i, dx in enumerate((4, 0, 6))
    )
    return css, art, 50


def badge_scene(t, x):
    css = (
        "@keyframes swing{0%{transform:translateY(-76px) rotate(0)}11%{transform:translateY(0) rotate(0)}"
        "17%{transform:rotate(14deg)}23%{transform:rotate(-10deg)}30%{transform:rotate(5deg)}"
        "37%,100%{transform:rotate(0)}}"
        f".m{{transform-origin:{x + 22}px 0;animation:swing {LOOP} ease-out infinite}}"
    )
    c = x + 22
    art = (
        f'<g class="m"><path d="M{c - 13} 34L{c - 13} 66L{c} 57L{c + 13} 66L{c + 13} 34z" fill="{t["line"]}"/>'
        f'<circle cx="{c}" cy="27" r="20" fill="{t["accent"]}"/>'
        f'<path d="M{c - 8} 27l6 6 11-12" fill="none" stroke="{PUPIL}" stroke-width="4" '
        'stroke-linecap="round" stroke-linejoin="round"/></g>'
    )
    return css, art, 44


def graph_scene(t, x):
    css = (
        "@keyframes draw{0%{stroke-dashoffset:100}33%,100%{stroke-dashoffset:0}}"
        "@keyframes pop{0%,32%{transform:scale(0)}37%,100%{transform:scale(1)}}"
        f".l{{stroke-dasharray:100;animation:draw {LOOP} ease-in-out infinite}}"
        f".d{{transform-origin:{x + 104}px 18px;animation:pop {LOOP} ease-out infinite}}"
    )
    art = (
        f'<path class="l" pathLength="100" d="M{x + 2} 54L{x + 26} 38L{x + 50} 46L{x + 74} 28L{x + 104} 18" '
        f'fill="none" stroke="{t["line"]}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>'
        f'<circle class="d" cx="{x + 104}" cy="18" r="8" fill="{t["accent"]}"/>'
    )
    return css, art, 114


for theme in THEMES:
    (OUT / f"hero-wide-{theme}.svg").write_text(hero(theme, False))
    (OUT / f"hero-narrow-{theme}.svg").write_text(hero(theme, True))
    for name, label, scene in (
        ("stack", "Tech stack", stack_scene),
        ("certifications", "Certifications", badge_scene),
        ("activity", "Activity", graph_scene),
    ):
        (OUT / f"heading-{name}-{theme}.svg").write_text(heading(theme, label, scene))
