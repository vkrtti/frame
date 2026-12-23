#!/usr/bin/env python3
"""The list of clues the game must not show, tools/bad-frames.json: {id: reason}.

ids   y:VIDEO:N   scene picture N (1-3) of a YouTube clip
      t:/PATH.jpg a TMDB still
      c:VIDEO     a whole clip (its scene pictures too)

  python3 tools/bad_frames.py add "y:abc123XYZ_-:2" "title visible"
  python3 tools/bad_frames.py remove "y:abc123XYZ_-:2"
  python3 tools/bad_frames.py apply          (copy the list into movies.json; add and remove do this too)
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIST, MOVIES = os.path.join(ROOT, 'tools', 'bad-frames.json'), os.path.join(ROOT, 'movies.json')
VALID = re.compile(r'^(y:[\w-]{11}:[123]|t:/[\w.-]+|c:[\w-]{11})$')


def load():
    try:
        return json.load(open(LIST))
    except (OSError, ValueError):
        return {}


def save(bad):
    json.dump(dict(sorted(bad.items())), open(LIST, 'w'), ensure_ascii=False, indent=0)


def apply(bad=None):
    """Only ids that the current films use go to the page, so movies.json stays small."""
    bad = load() if bad is None else bad
    m = json.load(open(MOVIES))
    used = set()
    for f in m['films']:
        used.update('t:' + p for p in f[6])
        for c in f[7]:
            used.add('c:' + c[0])
            used.update(f'y:{c[0]}:{k}' for k in (1, 2, 3))
    m['bad'] = sorted(b for b in bad if b in used)
    json.dump(m, open(MOVIES, 'w'), ensure_ascii=False, separators=(',', ':'))
    return len(m['bad'])


if __name__ == '__main__':
    a = sys.argv[1:]
    if not a or a[0] not in ('add', 'remove', 'apply'):
        sys.exit(__doc__)
    bad = load()
    if a[0] != 'apply':
        if len(a) < 2 or not VALID.match(a[1]):
            sys.exit('not a valid id: ' + (a[1] if len(a) > 1 else ''))
        if a[0] == 'add':
            bad[a[1]] = a[2] if len(a) > 2 else 'by hand'
        else:
            bad.pop(a[1], None)
        save(bad)
    print(len(bad), 'in the list,', apply(bad), 'on the page')
