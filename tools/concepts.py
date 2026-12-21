#!/usr/bin/env python3
"""20 logo concepts for Frame (symbol 256x256 + horizontal lockup). Letters are Poppins ExtraBold outlines."""
import math, os
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'brand', 'concepts')
F = TTFont(os.path.join(ROOT, 'fonts', 'poppins-latin-800-normal.woff2')); GS = F.getGlyphSet(); CM = F.getBestCmap()
BG, W, G, GREY = '#121212', '#ffffff', '#ffc800', '#3a3a3a'
def glyph(ch, x, y, s):
    p = SVGPathPen(GS); GS[CM[ord(ch)]].draw(TransformPen(p, (s, 0, 0, -s, x, y))); return p.getCommands()
def adv(ch): return GS[CM[ord(ch)]].width
def word(text, x, y, s, track=-20):
    out = ''
    for ch in text:
        out += glyph(ch, x, y, s); x += (adv(ch) + track) * s
    return out, x
def P(d, fill=W, extra=''): return f'<path d="{d}" fill="{fill}"{extra}/>'
def f_centered(cx, base, h, fill=W):  # f glyph is 789 tall, x 13..359
    s = h / 789; return P(glyph('f', cx - 186 * s, base, s), fill)
# f stem + hook only (no crossbar), font units, flipped into place
STEM = [(74,0),(271,0),(271,561),(288,607.5),(335,622),(357,621),(357,788),(320,789),(201,789),(137.5,731.5),(74,566)]
def stem_hook(x, base, s, fill=W):
    d = 'M74 0 H271 V561 Q273 593 288 607.5 Q303 622 335 622 Q349 622 357 621 V788 Q344 789 320 789 Q201 789 137.5 731.5 Q74 674 74 566 Z'
    return f'<g transform="translate({x},{base}) scale({s},{-s})"><path d="{d}" fill="{fill}"/></g>'
def tile(inner, bg=BG): return f'<rect width="256" height="256" rx="56" fill="{bg}"/>' + inner
C = []
def add(key, name, idea, sym, lock=None):
    C.append((key, name, idea, sym, lock))

# 1 viewfinder
add('01', 'Viewfinder', 'The f framed by a camera viewfinder: the game is about one framed moment.',
    tile('<g fill="none" stroke="#ffc800" stroke-width="14" stroke-linecap="round"><path d="M48 92V48h44M164 48h44v44M208 164v44h-44M92 208H48v-44"/></g>' + f_centered(128, 186, 116)))
# 2 aperture
ap = '<circle cx="128" cy="128" r="84" fill="#fff"/>'
hexr = 30; pts = [(128 + hexr*math.cos(math.radians(30+60*i)), 128 + hexr*math.sin(math.radians(30+60*i))) for i in range(6)]
ap += P('M' + ' L'.join(f'{x:.1f} {y:.1f}' for x, y in pts) + ' Z', BG)
for i, (x, y) in enumerate(pts):
    a = math.radians(30 + 60*i + 90); ap += f'<line x1="{x:.1f}" y1="{y:.1f}" x2="{x+90*math.cos(a):.1f}" y2="{y+90*math.sin(a):.1f}" stroke="{BG}" stroke-width="7"/>'
ap = f'<clipPath id="ac"><circle cx="128" cy="128" r="84"/></clipPath><g clip-path="url(#ac)">{ap}</g><rect x="117" y="121" width="22" height="14" rx="2" fill="#ffc800"/>'
add('02', 'Aperture', 'A lens aperture closed down to one small gold frame.', tile(ap))
# 3 film-strip f
fs = '<path d="M120 112 V92 Q120 56 158 56 H176" fill="none" stroke="#fff" stroke-width="40"/><rect x="100" y="104" width="40" height="104" fill="#fff"/>'
fs += ''.join(f'<rect x="114" y="{y}" width="12" height="10" rx="2" fill="{BG}"/>' for y in (116, 140, 164, 188))
fs += '<rect x="74" y="112" width="96" height="22" fill="#ffc800"/>'
add('03', 'Film-strip f', 'The stem of the f is a strip of film with its sprocket holes.', tile(fs))
# 4 letterbox
lb = '<rect x="28" y="86" width="200" height="84" rx="10" fill="#fff"/>' + f_centered(128, 160, 66, BG)
add('04', 'Letterbox', 'A widescreen cinema picture with the f inside, like a still on screen.', tile(lb))
# 5 three stages
ts = '<rect x="30" y="104" width="48" height="48" rx="8" fill="#ffc800"/>'
ts += ''.join(f'<rect x="{x}" y="{y}" width="21" height="21" rx="4" fill="#fff"/>' for x in (96, 121) for y in (104, 131))
ts += '<path d="M170 104 L222 128 L170 152 Z" fill="#fff"/>'
add('05', 'Three rounds', 'The game itself: one frame, four frames, then the clip.', tile(ts))
# 6 progress f
pf = stem_hook(64, 208, 0.2) + f'<rect x="{64+0.2*13:.1f}" y="{208-0.2*561:.1f}" width="{0.2*258:.1f}" height="{0.2*163:.1f}" fill="#fff"/>' + ''.join(f'<rect x="{x}" y="{208-0.2*561:.1f}" width="34" height="{0.2*163:.1f}" rx="16" fill="{c}"/>' for x, c in ((128, G), (166, GREY), (204-4, GREY)))
add('06', 'Progress f', 'The crossbar of the f is Tenth’s three-step bar: same family, first step lit.', tile(pf))
# 7 frame in frame
ff = '<rect x="40" y="40" width="176" height="176" rx="22" fill="none" stroke="#fff" stroke-width="12"/><rect x="72" y="72" width="112" height="112" rx="14" fill="none" stroke="#fff" stroke-width="12"/><rect x="102" y="102" width="52" height="52" rx="8" fill="#ffc800"/>'
add('08', 'Zoom in', 'Frames inside frames, zooming in to one gold still.', tile(ff))
# 7 cut f (V's own direction, refined: curl cut off, gold 1 inside, crossbar kept on the right)
CUT_HOOK = open(os.path.join(ROOT, 'brand', 'frame-symbol.svg')).read()
import re as _re
_paths = _re.findall(r'<path fill="[^"]+" d="([^"]+)"', CUT_HOOK)
_tr = _re.search(r'<g transform="([^"]+)">', CUT_HOOK).group(1)
cut = f'<g transform="{_tr}"><path fill="#fff" d="{_paths[0]}"/><path fill="#ffc800" d="{_paths[1]}"/><path fill="#fff" d="M305 -398 H420 V-561 H305 Z"/></g>'
add('07', 'Cut f', 'Your earlier idea, refined: the curl cut off so a gold 1 sits inside the f.', tile(cut))
# 9 spotlight
sp = '<path d="M46 48 L120 150 L120 206 Z" fill="#ffc800"/><rect x="120" y="150" width="96" height="56" rx="6" fill="#fff"/>'
add('09', 'Projector', 'A beam of gold light landing on a small white screen.', tile(sp))
# 10 four corners
fc = '<g fill="none" stroke-width="22" stroke-linecap="square">'
fc += '<path d="M60 116V60h56" stroke="#ffc800"/><path d="M140 60h56v56" stroke="#fff"/><path d="M196 140v56h-56" stroke="#fff"/><path d="M116 196H60v-56" stroke="#fff"/></g>'
add('10', 'First corner', 'Four corners of a frame; the first one lit, like the first clue.', tile(fc))
# 11 ticket
tk = '<path d="M40 76 H216 V112 A16 16 0 0 0 216 144 V180 H40 V144 A16 16 0 0 0 40 112 Z" fill="#ffc800"/>' + f_centered(128, 164, 76, BG)
tk += '<line x1="176" y1="84" x2="176" y2="172" stroke="#121212" stroke-width="4" stroke-dasharray="6 6"/>'
add('11', 'Ticket', 'A cinema ticket with the f punched in: nod to Finnkino nights.', tile(tk))
# 12 freeze (pause)
fz = stem_hook(64, 200, 0.18) + f'<rect x="{64+0.18*13:.1f}" y="{200-0.18*561:.1f}" width="{0.18*346:.1f}" height="{0.18*163:.1f}" fill="#fff"/>' + '<rect x="150" y="{0}" width="{1}" height="{2}" rx="0" fill="#ffc800"/>'.format(200-0.18*622, 0.18*197, 0.18*622)
add('12', 'Freeze frame', 'The f and a gold bar make a pause sign: a frozen frame.', tile(fz))
# 13 play f
pl = stem_hook(70, 206, 0.2) + f'<path d="M{70+0.2*271:.1f} {206-0.2*600:.1f} L{70+0.2*271+64:.1f} {206-0.2*480:.1f} L{70+0.2*271:.1f} {206-0.2*360:.1f} Z" fill="#ffc800"/>'
add('13', 'Play f', 'The crossbar becomes a play button: the clip round, built into the letter.', tile(pl))
# 14 gold bar wordmark
wd, wx = word('frame', 0, 0, 1)
add('14', 'Marquee bar', 'The name knocked out of a gold bar, like a cinema marquee or ticket stub.',
    tile('<rect x="36" y="86" width="184" height="84" rx="14" fill="#ffc800"/>' + f_centered(128, 158, 60, BG)),
    ('gold-bar', wx))
# 15 brackets
add('15', 'Crop marks', 'Two gold crop marks around the f: framing the shot.',
    tile('<g fill="none" stroke="#ffc800" stroke-width="14" stroke-linecap="round"><path d="M56 104V56h48M200 152v48h-48"/></g>' + f_centered(128, 186, 116)), ('brackets', wx))
# 16 fr ligature
s = 0.13; lig = f'<g transform="translate(40,190)">' + P(glyph('f', 0, 0, s)) + P(glyph('r', 300*s, 0, s)) + f'<rect x="{13*s}" y="{-561*s:.1f}" width="{(360)*s:.1f}" height="{163*s:.1f}" fill="#fff"/></g>'
add('16', 'fr ligature', 'f and r joined by one crossbar: a custom ligature, simple and ownable.', tile(lig))
# 17 countdown leader
cd = '<circle cx="128" cy="128" r="86" fill="none" stroke="#fff" stroke-width="8"/><path d="M128 128 L128 42 A86 86 0 0 1 214 128 Z" fill="#ffc800"/>'
cd += '<line x1="28" y1="128" x2="228" y2="128" stroke="#fff" stroke-width="3"/><line x1="128" y1="28" x2="128" y2="228" stroke="#fff" stroke-width="3"/>'
cd += P(glyph('1', 128 - 172*0.13, 128 + 365*0.13, 0.13), '#fff', ' stroke="#121212" stroke-width="40" paint-order="stroke"')
add('17', 'Countdown', 'An old film countdown leader stopped at 1: the first frame.', tile(cd))
# 18 peel
pe = '<path d="M56 56 H162 L200 94 V200 H56 Z" fill="#fff"/><path d="M162 56 V94 H200 Z" fill="#ffc800"/>' + f_centered(124, 178, 96, BG)
add('18', 'Peek', 'A picture with one corner folded back: something hidden to uncover.', tile(pe))
# 19 corner-built f
cf = '<path d="M90 214 V60 H184" fill="none" stroke="#fff" stroke-width="30"/><path d="M90 132 H162" fill="none" stroke="#ffc800" stroke-width="30"/>'
add('19', 'Corner f', 'An f built from the corner of a picture frame, with a gold crossbar.', tile(cf))
# 20 sprocket frame
sk = '<rect x="32" y="64" width="192" height="128" rx="12" fill="#fff"/>' + ''.join(f'<rect x="{x}" y="{y}" width="14" height="10" rx="2" fill="{BG}"/>' for x in range(46, 220, 26) for y in (72, 174))
sk += f_centered(128, 162, 74, BG) + '<rect x="32" y="64" width="192" height="128" rx="12" fill="none"/>'
add('20', 'Film frame', 'A single frame of film, sprockets and all, with the f in the picture.', tile(sk))

def lockup(key, sym, lock):
    wd_s = 0.13; wpath, wend = word('frame', 0, 0, wd_s)
    ww = wend
    if lock and lock[0] == 'gold-bar':
        w = ww + 80
        body = f'<rect x="0" y="40" width="{w:.0f}" height="176" rx="24" fill="#ffc800"/><g transform="translate(40,{128+600*wd_s/2:.0f})">{P(wpath, BG)}</g>'
        return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:.0f} 256"><title>Frame</title>{body}</svg>'
    if lock and lock[0] == 'brackets':
        w = ww + 120
        body = f'<g fill="none" stroke="#ffc800" stroke-width="14" stroke-linecap="round"><path d="M10 100V40h60M{w-10:.0f} 156v60h-60"/></g><g transform="translate(60,{128+600*wd_s/2:.0f})">{P(wpath)}</g>'
        return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:.0f} 256"><title>Frame</title><rect width="{w:.0f}" height="256" fill="{BG}"/>{body}</svg>'
    w = 256 + 36 + ww + 20
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:.0f} 256"><title>Frame</title><rect width="{w:.0f}" height="256" fill="{BG}"/>{sym}'
            f'<g transform="translate(292,{128+580*wd_s/2:.0f})">{P(wpath)}</g></svg>')
os.makedirs(OUT, exist_ok=True)
for key, name, idea, sym, lock in C:
    open(f'{OUT}/{key}-symbol.svg', 'w').write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256"><title>Frame · {name}</title>{sym}</svg>')
    open(f'{OUT}/{key}-lockup.svg', 'w').write(lockup(key, sym.replace('id="', 'id="L'), lock).replace('url(#', 'url(#L'))
open(f'{OUT}/index.tsv', 'w').write('\n'.join(f'{k}\t{n}\t{i}' for k, n, i, _, _ in sorted(C)))
print(len(C), 'concepts')
