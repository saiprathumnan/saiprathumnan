#!/usr/bin/env python3
"""One-off: turn the name and the dossier lines into Stark-style lettering as SVG paths.

Uses Inter Display (SIL Open Font License): Black, slanted and widened, for the
name; Light, upright and widely spaced, for the dossier lines; and writes assets/brand/wordmark.json, which build_profile.py draws.
Drawn as shapes, the lettering looks the same on every device.
Run again after changing the name or the dossier text in profile.json:
    pip install fonttools
    python scripts/make_wordmark.py /path/to/folder/with/InterDisplay-*.otf
"""
import json, math, sys
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.boundsPen import BoundsPen

ROOT = Path(__file__).resolve().parent.parent
P = json.loads((ROOT / "profile.json").read_text(encoding="utf-8"))
FONTS = Path(sys.argv[1])


def shape(text, font_file, size, slant=13, stretch=1.07, track=-0.01):
    font = TTFont(FONTS / font_file)
    gs, cmap, upm = font.getGlyphSet(), font.getBestCmap(), font["head"].unitsPerEm
    s, k = size / upm, math.tan(math.radians(slant))
    pen, bounds, x = SVGPathPen(gs), BoundsPen(gs), 0.0
    for ch in text:
        g = cmap.get(ord(ch)) or cmap[ord("?")]
        # font units are y-up; flip to SVG y-down, lean the tops right (forward italic), widen a little
        t = (s * stretch, 0, s * k, -s, x, 0)
        gs[g].draw(TransformPen(pen, t))
        gs[g].draw(TransformPen(bounds, t))
        x += (gs[g].width * stretch + track * upm) * s
    b = bounds.bounds or (0, 0, x, 0)
    return {"d": pen.getCommands(), "minx": round(b[0], 2), "maxx": round(b[2], 2),
            "top": round(b[1], 2), "bottom": round(b[3], 2)}


out = shape(P["name"], "InterDisplay-Black.otf", 56)
out["font"] = "Inter Display Black / Light (SIL OFL)"
out["dossier"] = {v: shape(v.upper(), "InterDisplay-Light.otf", 15, slant=0, stretch=1.0, track=0.14)
                  for _, v in P["dossier"]}
(ROOT / "assets/brand/wordmark.json").write_text(json.dumps(out), encoding="utf-8")
print("name width", out["maxx"], "| dossier widths", [d["maxx"] for d in out["dossier"].values()])
