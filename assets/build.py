#!/usr/bin/env python3
"""Generate the README artwork (hero and section headings).

Lettering is converted to outlines, so it looks the same on every device.
Font: Unbounded (SIL Open Font License 1.1), e.g. from the npm package
@fontsource/unbounded.

    pip install fonttools brotli
    python3 assets/build.py path/to/unbounded-latin-700-normal.woff2
"""
import sys
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

OUT = Path(__file__).parent
TAGLINE = ["TypeScript", "React", "AWS", "Terraform"]

THEMES = {
    "light": dict(panel="#FFD23F", word="#1B1B1F", text="#1F2328", ring="#1F2328",
                  accent="#F2B705", line="#1F2328"),
    "dark": dict(panel="#232838", word="#FFD23F", text="#F0F6FC", ring="#FFD23F",
                 accent="#FFD23F", line="#8B949E"),
}
WHITE, PUPIL = "#FFFFFF", "#1B1B1F"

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
    r = (y1 - y0) * s * 0.33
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
    w, h, size, base = (600, 320, 92, 158) if narrow else (1200, 320, 170, 190)
    x = (w - advance("Hirost00", size)) / 2
    zero = advance("0", size)
    ex = x + advance("Hirost", size)
    look = zero * 0.15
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
    rows = [TAGLINE[:2], TAGLINE[2:]] if narrow else [TAGLINE]
    small = 26 if narrow else 28
    for i, row in enumerate(rows):
        gap = small * 1.4
        total = sum(advance(s, small) for s in row) + gap * (len(row) - 1)
        tx = (w - total) / 2
        for s in row:
            y = base + (62 if narrow else 72) + i * 44
            body += f'<path d="{outline(s, tx, y, small)}" fill="{t["word"]}"/>'
            tx += advance(s, small) + gap
    return svg(w, h, "Hirost00: " + ", ".join(TAGLINE), css, body)


def heading(theme, label, scene):
    t = THEMES[theme]
    h, size, base, es = 72, 30, 50, 48
    zero = advance("0", es)
    ex = advance(label, size) + 26
    sx = ex + 2 * zero + 16
    css, art, width = scene(t, sx)
    body = (
        f'<path d="{outline(label, 0, base, size)}" fill="{t["text"]}"/>'
        + eye(ex, 57, es, t["ring"], "a") + eye(ex + zero, 57, es, t["ring"], "b") + art
    )
    # Fixed width keeps all headings at the same scale.
    css = BLINK + ".lid{animation:blink 7s 5s infinite}" + css
    assert sx + width <= 520, (label, sx + width)
    return svg(520, h, label, css, body)


def stack_scene(t, x):
    css = (
        "@keyframes drop{from{transform:translateY(-76px)}70%{transform:translateY(0)}"
        "82%{transform:translateY(-4px)}to{transform:translateY(0)}}"
        "@keyframes follow{0%{transform:translate(4px,-5px)}100%{transform:translate(5px,4px)}}"
        ".b{animation:drop .6s cubic-bezier(.5,0,.8,1) both}"
        ".pupil{transform:translate(5px,1px);animation:follow .6s .5s 3 both}"
    )
    fills = [t["accent"], t["line"], t["accent"]]
    art = "".join(
        f'<rect class="b" style="animation-delay:{.5 + .6 * i}s" x="{x + dx}" y="{42 - 17 * i}" '
        f'width="40" height="15" rx="3" fill="{fills[i]}"/>'
        for i, dx in enumerate((4, 0, 6))
    )
    return css, art, 50


def badge_scene(t, x):
    css = (
        "@keyframes swing{0%{transform:translateY(-76px) rotate(0)}30%{transform:translateY(0) rotate(0)}"
        "45%{transform:rotate(14deg)}62%{transform:rotate(-10deg)}80%{transform:rotate(5deg)}100%{transform:rotate(0)}}"
        "@keyframes gaze{0%{transform:translate(4px,-6px)}30%,100%{transform:translate(5px,-2px)}"
        "45%{transform:translate(2px,-2px)}62%{transform:translate(6px,-2px)}}"
        f".m{{transform-origin:{x + 22}px 0;animation:swing 2.2s .5s ease-out both}}"
        ".pupil{transform:translate(5px,-2px);animation:gaze 2.2s .5s ease-out both}"
    )
    c = x + 22
    art = (
        f'<g class="m"><path d="M{c - 11} 0h9l8 27h-9zM{c + 11} 0h-9l-8 27h9z" fill="{t["line"]}"/>'
        f'<circle cx="{c}" cy="42" r="18" fill="{t["accent"]}"/>'
        f'<path d="M{c - 8} 42l6 6 11-12" fill="none" stroke="{PUPIL}" stroke-width="4" '
        'stroke-linecap="round" stroke-linejoin="round"/></g>'
    )
    return css, art, 44


def graph_scene(t, x):
    css = (
        "@keyframes draw{from{stroke-dashoffset:100}to{stroke-dashoffset:0}}"
        "@keyframes pop{from{transform:scale(0)}to{transform:scale(1)}}"
        "@keyframes track{0%{transform:translate(3px,5px)}45%{transform:translate(5px,1px)}"
        "70%{transform:translate(5px,3px)}100%{transform:translate(6px,-4px)}}"
        ".l{stroke-dasharray:100;animation:draw 2s .5s ease-in-out both}"
        f".d{{transform-origin:{x + 104}px 18px;animation:pop .3s 2.4s ease-out both}}"
        ".pupil{transform:translate(6px,-4px);animation:track 2s .5s ease-in-out both}"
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
