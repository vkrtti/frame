#!/usr/bin/env python3
"""Frame logo (concept 20): one frame of film with the f cut out of the picture. Builds every master in brand/."""
import os
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = os.path.join(ROOT, 'brand'); os.makedirs(B, exist_ok=True)
F = TTFont(os.path.join(ROOT, 'fonts', 'poppins-latin-800-normal.woff2')); GS = F.getGlyphSet(); CM = F.getBestCmap()
BG, W, GOLD = '#121212', '#ffffff', '#ffc800'
def glyph(ch, x, y, s):
    p = SVGPathPen(GS); GS[CM[ord(ch)]].draw(TransformPen(p, (s, 0, 0, -s, x, y))); return p.getCommands()
def word(text, x, y, s, track=-20):
    out = ''
    for ch in text:
        out += glyph(ch, x, y, s); x += (GS[CM[ord(ch)]].width + track) * s
    return out, x
def rrect(x, y, w, h, r):
    return f'M{x+r} {y}H{x+w-r}A{r} {r} 0 0 1 {x+w} {y+r}V{y+h-r}A{r} {r} 0 0 1 {x+w-r} {y+h}H{x+r}A{r} {r} 0 0 1 {x} {y+h-r}V{y+r}A{r} {r} 0 0 1 {x+r} {y}Z'
def frame_mark(x=0, y=0, w=192, h=128, holes=True, f=True):
    """One film frame: rounded rectangle, sprocket holes along top and bottom, the f cut out (real holes, evenodd)."""
    r = h * 0.094; d = rrect(x, y, w, h, r)
    if holes:
        hw, hh = w * 0.073, h * 0.078; n = 7; gap = (w - 2 * w * 0.073 - n * hw) / (n - 1)
        for i in range(n):
            hx = x + w * 0.073 + i * (hw + gap)
            for hy in (y + h * 0.0625, y + h - h * 0.0625 - hh):
                d += rrect(round(hx, 2), round(hy, 2), round(hw, 2), round(hh, 2), round(hh * 0.2, 2))
    if f:
        fh = h * (0.58 if holes else 0.74); s = fh / 789; base = y + h / 2 + fh / 2
        d += glyph('f', x + w / 2 - 186 * s, base, s)
    return d
def svg(vb, body, title='Frame logo'): return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}"><title>{title}</title>{body}</svg>'
def mark(fill, **k): return f'<path fill="{fill}" fill-rule="evenodd" d="{frame_mark(**k)}"/>'
# master mark (transparent), small-size cut, app icon
open(f'{B}/frame-mark.svg', 'w').write(svg('0 0 192 128', mark(W)))
open(f'{B}/frame-mark-small.svg', 'w').write(svg('0 0 192 128', mark(W, holes=False)))
open(f'{B}/frame-mark-gold.svg', 'w').write(svg('0 0 192 128', mark(GOLD)))
# wordmark
ws = 0.16; wp, we = word('frame', 0, 0, ws)
WW = we; WH = 789 * ws
def wordmark(fill, x, base): return f'<path fill="{fill}" d="{word("frame", x, base, ws)[0]}"/>'
# horizontal lockup: mark + word, word height = mark picture height
mh = 128; gap = 40; hw = 192 + gap + WW + 4
for name, bgc, fg in (('frame-horizontal', None, W), ('frame-horizontal-black', None, '#000'), ('frame-horizontal-on-dark', BG, W)):
    pad = 32 if bgc else 0
    body = (f'<rect x="{-pad}" y="{-pad}" width="{hw+2*pad:.0f}" height="{mh+2*pad}" fill="{bgc}"/>' if bgc else '') + mark(fg) + wordmark(fg, 192 + gap, (mh + 789 * ws) / 2)
    open(f'{B}/{name}.svg', 'w').write(svg(f'{-pad} {-pad} {hw+2*pad:.0f} {mh+2*pad}', body))
# stacked lockup
sw = max(WW, 192) + 4; sh = 128 + 36 + 789 * ws + 4
body = mark(W, x=(sw - 192) / 2) + wordmark(W, (sw - WW) / 2, 128 + 36 + 789 * ws)
open(f'{B}/frame-stacked.svg', 'w').write(svg(f'0 0 {sw:.0f} {sh:.0f}', body))
# site lockup (like Tenth): wordmark over the three-frame progress bar
NB = 5; bg = 10; cw = (WW - (NB - 1) * bg) / NB; ch = cw / 1.5  # one film frame per level
cells = ''.join(f'<path fill="{c}" fill-rule="evenodd" d="{frame_mark(x=i*(cw+bg), y=WH+24, w=cw, h=ch, f=False)}"/>' for i, c in enumerate((GOLD,) + ('#323232',) * (NB - 1)))
open(f'{B}/frame-wordmark-bar.svg', 'w').write(svg(f'0 0 {WW+4:.0f} {WH+24+ch:.0f}', wordmark(W, 0, WH) + cells))
open(f'{B}/frame-wordmark.svg', 'w').write(svg(f'0 0 {WW+4:.0f} {WH:.0f}', wordmark(W, 0, WH)))
print('cell aspect', round(cw / ch, 2), 'word width', round(WW))
