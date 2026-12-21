#!/usr/bin/env python3
"""Builds Frame's logo (f whose curl is cut off, leaving a gold 1) from Poppins ExtraBold outlines.
python3 tools/logo_build.py FLAG_TIP_X OUT_PREFIX   (flag tip x in font units; stem left edge is x=74)"""
import ast, sys, os
from shapely.geometry import Polygon, box
from shapely.ops import unary_union
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def q(p0, c, p1, n=24): return [((1-t)**2*p0[0]+2*(1-t)*t*c[0]+t*t*p1[0], (1-t)**2*p0[1]+2*(1-t)*t*c[1]+t*t*p1[1]) for t in [i/n for i in range(1, n+1)]]
def build(tipx, prefix, rame, gold='#ffc800', drop=0):
    pts = [(74,0),(271,0),(271,561)] + q((271,561),(273,593),(288,607.5)) + q((288,607.5),(303,622),(335,622)) + q((335,622),(349,622),(357,621),6)
    pts += [(357,788)] + q((357,788),(344,789),(320,789),6) + q((320,789),(201,789),(137.5,731.5)) + q((137.5,731.5),(74,674),(74,566))
    F = Polygon(pts).buffer(0)
    # the cut keeps the same height at the stem whatever the flag length: it passes through (74, 541)
    slope, th, gap = 0.36, 105, 34
    yat = lambda x: 541 + (x-74)*slope
    hook = F.intersection(Polygon([(74,yat(74)+gap),(800,yat(800)+gap),(800,1200),(74,1200)])).simplify(0.6)
    one = unary_union([Polygon([(tipx,yat(tipx)),(271,yat(271)),(271,0),(74,0),(74,yat(74)-th),(tipx,yat(tipx)-th)]), box(-10,0,355,78)]).simplify(0.1)
    d = lambda p: 'M' + ' L'.join(f'{x:.1f} {-y:.1f}' for x, y in list(p.exterior.coords)[:-1]) + ' Z'
    xmin = min(tipx, -10) - 10; W = 405 + 2731 - xmin
    # drop > 0 lowers the f so its top lines up with the other letters and its foot hangs below the baseline
    top = max(800, 790 - drop + 12) if not drop else 590; H = top + drop + 10
    word = lambda bg: (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W:.0f} {H:.0f}"><title>Frame logo</title>' + (f'<rect width="{W:.0f}" height="{H:.0f}" fill="{bg}"/>' if bg else '') +
        f'<g transform="translate({-xmin:.0f},{top:.0f})"><g transform="translate(0,{drop})"><path fill="#fff" d="{d(hook)}"/><path fill="{gold}" d="{d(one)}"/></g><path fill="#fff" transform="translate(405,0)" d="{rame}"/></g></svg>')
    lo, hi = min(tipx, -10), 357; sc = 0.26; gx = 128 - (lo+hi)/2*sc; gy = 128 + 789/2*sc - 2
    sym = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256"><title>Frame logo</title><rect width="256" height="256" rx="56" fill="#121212"/>'
        f'<g transform="translate({gx:.1f},{gy:.1f}) scale({sc})"><path fill="#fff" d="{d(hook)}"/><path fill="{gold}" d="{d(one)}"/></g></svg>')
    open(prefix + '-wordmark.svg', 'w').write(word(None)); open(prefix + '-wordmark-on-dark.svg', 'w').write(word('#121212')); open(prefix + '-symbol.svg', 'w').write(sym)
    return d(hook), d(one), W, xmin
if __name__ == '__main__':
    g = ast.literal_eval(open(os.path.join(ROOT, 'tools', 'glyphs.txt')).read())
    gold = sys.argv[3] if len(sys.argv) > 3 else '#ffc800'
    drop = float(sys.argv[4]) if len(sys.argv) > 4 else 0
    print(build(float(sys.argv[1]), sys.argv[2], g['rame'], gold, drop)[2:])
