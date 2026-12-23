#!/usr/bin/env python3
"""Weekly check of the clues players see: frames (dark, blank, title readable, Movieclips end card, same picture twice, missing) and clips
(removed, not embeddable, blocked in Finland, age-restricted).

Checks the films of the next 14 Daily 5 days, then a share of all films that changes every week (all of them in 5 weeks).
Clear faults go to tools/bad-frames.json and out of the game at once. Anything unsure goes to the picture sheets
that a person or Claude looks through (branch clue-check: report.json, daily-*.jpg, review-*.jpg).

Run: YT_KEY=... python3 tools/clue_check.py OUT_DIR [--all]     needs Pillow and tesseract
"""
import datetime as dt
import io
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from PIL import Image, ImageDraw, ImageFont, ImageStat

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bad_frames
import build

ROOT = bad_frames.ROOT
DAYS, WEEKS, LOOK = 14, 5, 8       # daily days ahead, weeks for a full round, frames checked per film
SHOWN = 5                          # frames a player can see


def frame_ids(f):
    """Same order as framesOf() in index.src.html."""
    yt = [f'y:{c[0]}:{k}' for k in (2, 1, 3) for c in f[7] if len(c) < 3]
    tm = ['t:' + p for p in reversed(f[6])]
    return tm if f[8] == 'ja' else yt + tm


def urls(i):
    if i[0] == 't':
        return ['https://image.tmdb.org/t/p/w780' + i[2:]]
    _, v, k = i.split(':')
    return [f'https://i.ytimg.com/vi/{v}/sd{k}.jpg', f'https://i.ytimg.com/vi/{v}/hq{k}.jpg']


def fetch(i):
    """The picture, None when it is gone, or 'net' on network trouble (never counted as a fault)."""
    gone = False
    for u in urls(i):
        for n in range(3):
            try:
                with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'frame-clue-check'}), timeout=20) as r:
                    im = Image.open(io.BytesIO(r.read())).convert('RGB')
                if im.width > 200:
                    return im
                gone = True
                break
            except urllib.error.HTTPError as e:
                if e.code in (404, 410):
                    gone = True
                    break
            except Exception:
                pass
            time.sleep(1 + n)
    return None if gone else 'net'


def trim(im):
    """Without the black bars around the picture."""
    box = im.convert('L').point(lambda v: 255 if v > 18 else 0).getbbox()
    if not box or (box[2] - box[0]) < im.width * .3 or (box[3] - box[1]) < im.height * .3:
        return im
    return im.crop(box)


def dhash(im):
    g = im.convert('L').resize((9, 8))
    p = list(g.getdata())
    return sum(1 << (y * 8 + x) for y in range(8) for x in range(8) if p[y * 9 + x] > p[y * 9 + x + 1])


def read_text(im):
    """Words in the picture, read twice: as it is, and with only the near-white parts (titles are mostly white)."""
    g = im.convert('L')
    if g.width < 700:
        g = g.resize((g.width * 2, g.height * 2))
    words = []
    for pic in (g, g.point(lambda v: 0 if v > 200 else 255)):
        b = io.BytesIO()
        pic.save(b, 'PNG')
        try:
            r = subprocess.run(['tesseract', 'stdin', 'stdout', '--psm', '11', '-l', 'eng', 'tsv'], input=b.getvalue(),
                               capture_output=True, timeout=60, env={**os.environ, 'OMP_THREAD_LIMIT': '1'})
        except subprocess.TimeoutExpired:
            continue
        got = []
        for line in r.stdout.decode('utf-8', 'replace').splitlines()[1:]:
            c = line.split('\t')
            if len(c) == 12 and c[11].strip() and float(c[10]) >= 70:
                w = build.norm(c[11]) or c[11].strip().lower()
                if len(w) >= 2 and w.isalnum():
                    got.append(w)
        words += ['/'] + got if words and got else got
    return words


# Movieclips ends its clips with a card of links, often with the film's poster on it. Their small logo alone
# ("fandango movieclips") is on every scene and doesn't count.
END_CARD = set('subscribe trailers download app mashups originals click rent watch more clips wanna search related games favorite'.split())


def says_title(title, words):
    """The whole title in the picture, also when letters are spread or the words run together."""
    t, said = build.norm(title), ' '.join(words)
    if len(t) < 4:
        return False
    return f' {t} ' in f' {said} ' or (len(t) >= 7 and t.replace(' ', '') in said.replace(' ', ''))


def look(i, title):
    """(fault or '', words read, small picture, hash)"""
    im = fetch(i)
    if im == 'net':
        return 'net', [], None, None
    if im is None:
        return 'missing', [], None, None
    im = trim(im)
    st = ImageStat.Stat(im.convert('L'))
    hist = im.convert('L').histogram()
    n, acc, p95 = sum(hist), 0, 255
    for v, c in enumerate(hist):
        acc += c
        if acc >= n * .95:
            p95 = v
            break
    small = im.copy()
    small.thumbnail((300, 170))
    if st.mean[0] < 16 and p95 < 60:
        return 'too dark', [], small, None
    if st.stddev[0] < 7:
        return 'blank', [], small, None
    words = read_text(im)
    if says_title(title, words):
        return 'title visible', words, small, dhash(im)
    if len(END_CARD & set(words)) >= 2 or 'hottrailers' in words:
        return 'end card', words, small, dhash(im)
    return '', words, small, dhash(im)


def sheet(rows, path):
    """rows: [(label, [(id, picture, note), ...]), ...]"""
    font = ImageFont.load_default(size=15)
    tiny = ImageFont.load_default(size=12)
    W, H = 306, 206
    im = Image.new('RGB', (W * SHOWN, len(rows) * (H + 22)), '#111')
    d = ImageDraw.Draw(im)
    for y, (label, pics) in enumerate(rows):
        d.text((4, y * (H + 22) + 2), label, font=font, fill='#ffd23f')
        for x, (i, p, note) in enumerate(pics[:SHOWN]):
            if p:
                im.paste(p, (x * W + 3, y * (H + 22) + 22))
            d.text((x * W + 4, y * (H + 22) + 194), f'{i} {note}'[:44], font=tiny, fill='#bbb')
    im.save(path, quality=80)


def main():
    out, every = sys.argv[1], '--all' in sys.argv
    os.makedirs(out, exist_ok=True)
    m = json.load(open(bad_frames.MOVIES))
    films = {f[0]: f for f in m['films']}
    daily = json.load(open(os.path.join(ROOT, 'daily.json')))
    today = dt.datetime.now(dt.timezone(dt.timedelta(hours=2))).date()
    at = (today - dt.date.fromisoformat(daily['start'])).days
    days = daily['days'][max(0, at):at + DAYS]
    soon = [i for d in days for i in d if i in films]
    week = today.toordinal() // 7
    rest = [f[0] for k, f in enumerate(m['films']) if (every or k % WEEKS == week % WEEKS) and f[0] not in soon]
    bad, new, unsure, few, net = bad_frames.load(), {}, [], [], 0

    # clips first: a dead clip takes its pictures with it
    ids = sorted({c[0] for f in films.values() for c in f[7]})
    alive = build.check_videos(ids)
    if len(alive) < len(ids) * .8:
        sys.exit(f'only {len(alive)} of {len(ids)} clips answered: YouTube trouble, nothing changed')
    for v in ids:
        if v not in alive and 'c:' + v not in bad:
            new['c:' + v] = 'clip gone or blocked'
    back = [b for b, why in bad.items() if b[0] == 'c' and why == 'clip gone or blocked' and b[2:] in alive]
    for b in back:
        del bad[b]
    bad.update(new)
    no_clip = [f'{f[1]} ({f[2]})' for f in films.values() if all('c:' + c[0] in bad for c in f[7])]

    def ok(i):
        return i not in bad and not (i[0] == 'y' and 'c:' + i.split(':')[1] in bad)

    def one(fid):
        f = films[fid]
        cand, seen, good, res = [i for i in frame_ids(f) if ok(i)], [], [], []
        for i in cand:
            if len(good) >= SHOWN or len(res) >= LOOK + 8:
                break
            why, words, pic, h = look(i, f[1])
            if not why and any(bin(h ^ s).count('1') <= 4 for s in seen):
                why = 'same picture twice'
            res.append((i, why, words, pic))
            if why in ('', 'net'):
                good.append((i, pic, ' '.join(words)[:24]))
                if h is not None:
                    seen.append(h)
        return fid, res, good

    todo, shown = list(dict.fromkeys(soon + rest)), {}
    print(f'{len(soon)} daily films, {len(rest)} others')
    with ThreadPoolExecutor(8) as ex:
        for n, (fid, res, good) in enumerate(ex.map(one, todo)):
            f, shown[fid] = films[fid], good
            net += sum(1 for r in res if r[1] == 'net')
            faults = {i: why for i, why, _, _ in res if why not in ('', 'net')}
            if len(good) >= SHOWN:
                new.update(faults)
                bad.update(faults)
            else:           # too few good frames: keep what there is, but tell
                few.append(f'{f[1]} ({f[2]}): {len(good)} good frames')
                worst = {i: w for i, w in faults.items() if w in ('missing', 'title visible', 'end card')}
                if len([1 for i, *_ in res if i not in worst]) >= SHOWN:
                    new.update(worst)
                    bad.update(worst)
            tw = {w for w in build.norm(f[1]).split() if len(w) >= 4}
            for i, pic, said in good:
                full = next(r[2] for r in res if r[0] == i)
                if pic and (tw & set(full) or sum(len(w) >= 4 for w in full) >= 3):
                    unsure.append((f'{f[1]} ({f[2]})', i, pic, said, bool(tw & set(full))))
            if n % 100 == 0:
                print(f'  {n}/{len(todo)}', flush=True)
    if net > len(todo):
        sys.exit(f'{net} pictures did not load: network trouble, nothing changed')

    bad_frames.save(bad)
    bad_frames.apply(bad)
    rows = [(f'{(today + dt.timedelta(days=k)).isoformat()} {build.LEVELS[l]}: {films[i][1]} ({films[i][2]})', shown[i])
            for k, d in enumerate(days) for l, i in enumerate(d) if i in films]
    for k in range(0, len(rows), 10):
        sheet(rows[k:k + 10], os.path.join(out, f'daily-{k // 10 + 1}.jpg'))
    unsure.sort(key=lambda u: not u[4])
    cells = [(i, pic, t) for t, i, pic, said, _ in unsure[:200]]
    rv = [('Text in the picture: does it give the film away?', cells[k:k + SHOWN]) for k in range(0, len(cells), SHOWN)]
    for k in range(0, len(rv), 8):
        sheet(rv[k:k + 8], os.path.join(out, f'review-{k // 8 + 1}.jpg'))
    why = {}
    for w in new.values():
        why[w] = why.get(w, 0) + 1
    rep = {'date': today.isoformat(), 'films': len(todo), 'all': every, 'daily_films': len(soon), 'clips_checked': len(ids),
           'removed': why, 'removed_ids': new, 'clips_back': len(back), 'films_without_clip': no_clip, 'few_frames': few,
           'unsure': [{'film': t, 'id': i, 'text': s, 'title_word': tw} for t, i, _, s, tw in unsure[:200]],
           'pictures_not_loaded': net, 'bad_total': len(bad)}
    json.dump(rep, open(os.path.join(out, 'report.json'), 'w'), ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in rep.items() if k not in ('removed_ids', 'unsure')}, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
