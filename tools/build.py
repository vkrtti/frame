#!/usr/bin/env python3
"""Builds Frame's film list (movies.json) and the Daily 5 schedule (daily.json).

Needs two free keys as environment variables:
  TMDB_KEY  TMDB API key (v3 key or v4 read token): themoviedb.org > Settings > API
  YT_KEY    YouTube Data API v3 key: Google Cloud Console > APIs > Credentials

Steps
  1. Read every upload of the Movieclips YouTube channel and parse the film and year from each title.
  2. Ask TMDB for English-language films with enough votes to be known (most voted first), plus Japanese animated films (anime).
  3. Match clips to films by title + year.
  4. Check each clip with the YouTube API: public, embeddable, not age-restricted, not blocked in Finland,
     long enough for a 10-second slice. Films without a working clip are dropped.
  5. Take textless stills (TMDB backdrops with no language) for the frame rounds; at least 5 per film.
  6. Difficulty = rank by TMDB vote count among playable films (Easy = best known).
  7. daily.json: 5 films a day (Easy to Impossible), past days kept, the year ahead filled in.

Quota: about 1 YouTube unit per 50 clips read or checked; a build stops reading playlists at 7,500 units (free limit 10,000 a day).
Run: TMDB_KEY=... YT_KEY=... python3 tools/build.py
"""
import datetime as dt
import hashlib
import json
import os
import random
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bad_frames

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMDB_KEY = os.environ.get('TMDB_KEY', '').strip()
YT_KEY = os.environ.get('YT_KEY', '').strip()
MOVIECLIPS_HANDLE = '@MOVIECLIPS'
MOVIECLIPS_ID = 'UC3gNmTGu-TTbFPpfSs5kNkg'
# anime films are barely on Movieclips; these official channels post English clips of them
# (checked by hand: the handle @GKIDSfilms is an old side channel, GKIDS Films is @gkidstv)
ANIME_CHANNELS = [('GKIDS Films', 'UCb9ME2w6Y_4jChUVlWdltVg'), ('Crunchyroll', 'UC6pGDc4bFGD1_36IKv3FnYg')]
MIN_VOTES_PLAY = 300      # a film must be this well known to be asked
MIN_VOTES_NAMES = 80      # smaller films still appear in the guess list, so the list gives nothing away
MAX_PAGES = 500           # TMDB discover stops at page 500 (10,000 films)
MIN_STILLS = 5
MIN_CLIP_S = 30
MIN_SHORT_S = 20          # shorts (anime only) run 15 to 60 s; a 10-second slice clear of the end card has to fit
CLIPS_PER_FILM = 4
REGION = 'FI'
LEVELS = ['easy', 'medium', 'hard', 'expert', 'impossible']
# share of the playable pool per level, best known first
SPLIT = [.12, .18, .25, .25, .20]


def get(url, headers=None, tries=5):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=headers or {})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            body = e.read().decode('utf-8', 'replace')[:300]
            if e.code in (429, 500, 502, 503, 504) and i < tries - 1:
                time.sleep(2 ** i)
                continue
            raise SystemExit(f'HTTP {e.code} for {url.split("?")[0]}: {body}')
        except (urllib.error.URLError, TimeoutError):
            if i < tries - 1:
                time.sleep(2 ** i)
                continue
            raise


def tmdb(path, **params):
    headers = {'accept': 'application/json'}
    if len(TMDB_KEY) > 60:  # v4 read access token
        headers['Authorization'] = 'Bearer ' + TMDB_KEY
    else:
        params['api_key'] = TMDB_KEY
    return get('https://api.themoviedb.org/3' + path + '?' + urllib.parse.urlencode(params), headers)


QUOTA = {'used': 0}
YT_BUDGET = 7500          # free quota is 10,000 units a day; leave room for the clip checks
CACHE = os.path.join(ROOT, 'tools', 'clips-cache.json')


def yt(path, **params):
    params['key'] = YT_KEY
    QUOTA['used'] += 1
    return get('https://www.googleapis.com/youtube/v3/' + path + '?' + urllib.parse.urlencode(params))


def norm(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    s = s.replace('&', ' and ')
    s = re.sub(r"['’`]", '', s)
    s = re.sub(r'[^a-z0-9]+', ' ', s).strip()
    s = re.sub(r'^(the|a|an) ', '', s)
    return s


# "The Dark Knight (2008) - Interrogation Scene (5/10) | Movieclips"
RE_NEW = re.compile(r'^(?P<t>.+?) \((?P<y>\d{4})\) - (?P<s>.+?)(?: \(\d+/\d+\))?\s*\|\s*Movieclips', re.I)
# older style: "The Dark Knight (5/10) Movie CLIP - Interrogation (2008) HD"
RE_OLD = re.compile(r'^(?P<t>.+?) \(\d+/\d+\) Movie CLIP - (?P<s>.+?) \((?P<y>\d{4})\)', re.I)


def parse_clip(title):
    m = RE_NEW.match(title) or RE_OLD.match(title)
    if not m:
        return None
    return norm(m.group('t')), int(m.group('y')), m.group('s').strip()


def iso_secs(d):
    m = re.match(r'P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?', d or '')
    if not m:
        return 0
    dd, h, mi, s = (int(x or 0) for x in m.groups())
    return dd * 86400 + h * 3600 + mi * 60 + s


def playlist_items(pid, out, limit=None):
    token, n = None, 0
    while True:
        p = dict(part='snippet', playlistId=pid, maxResults=50)
        if token:
            p['pageToken'] = token
        try:
            d = yt('playlistItems', **p)
        except SystemExit as e:  # a deleted or private playlist: skip it
            print(f'  skipped playlist {pid}: {e}')
            return n
        for it in d.get('items', []):
            sn = it['snippet']
            vid = sn.get('resourceId', {}).get('videoId')
            if vid:
                out[vid] = sn.get('title', '')
                n += 1
        token = d.get('nextPageToken')
        if not token or (limit and QUOTA['used'] >= limit):
            return n


def movieclips_uploads():
    """Every Movieclips clip we can reach. YouTube lists only the newest 20,000 uploads of a channel,
    so older clips come from the channel's playlists. Clips found are cached (tools/clips-cache.json),
    so each weekly build adds what the quota allowed and the pool keeps growing."""
    try:
        cache = json.load(open(CACHE))
    except (OSError, ValueError):
        cache = {}
    clips, done = cache.get('clips', {}), cache.get('playlists', {})
    ch = yt('channels', part='contentDetails', forHandle=MOVIECLIPS_HANDLE).get('items') or \
        yt('channels', part='contentDetails', id=MOVIECLIPS_ID).get('items')
    uploads = ch[0]['contentDetails']['relatedPlaylists']['uploads']
    before = len(clips)
    playlist_items(uploads, clips)
    print(f'  newest uploads read, {len(clips)} clips known')
    pls, token = [], None
    while True:
        p = dict(part='contentDetails', channelId=ch[0]['id'], maxResults=50)
        if token:
            p['pageToken'] = token
        d = yt('playlists', **p)
        pls += [(x['id'], x['contentDetails'].get('itemCount', 0)) for x in d.get('items', [])]
        token = d.get('nextPageToken')
        if not token:
            break
    todo = [(i, c) for i, c in pls if done.get(i) != c]
    print(f'  {len(pls)} playlists, {len(todo)} new or changed')
    for k, (pid, count) in enumerate(todo):
        if QUOTA['used'] >= YT_BUDGET:
            print(f'  quota budget reached; {len(todo) - k} playlists left for the next build')
            break
        playlist_items(pid, clips, YT_BUDGET)
        done[pid] = count
        if k % 50 == 0:
            print(f'  playlists read: {k + 1}/{len(todo)}, {len(clips)} clips known, quota used {QUOTA["used"]}')
    json.dump({'clips': clips, 'playlists': done}, open(CACHE, 'w'), separators=(',', ':'))
    print(f'  {len(clips)} clips known ({len(clips) - before} new this build)')
    return list(clips.items())


def anime_uploads():
    """Clip titles from the official anime channels (newest 20,000 uploads each), cached between builds."""
    try:
        cache = json.load(open(CACHE))
    except (OSError, ValueError):
        cache = {}
    ids = dict(ANIME_CHANNELS)
    clips = cache.get('anime', {}) if cache.get('anime_channels') == ids else {}
    for name, cid in ANIME_CHANNELS:
        ch = yt('channels', part='contentDetails', id=cid).get('items') or []
        if not ch:
            continue
        before = len(clips)
        playlist_items(ch[0]['contentDetails']['relatedPlaylists']['uploads'], clips)
        print(f'  {name}: {len(clips) - before} new uploads, quota used {QUOTA["used"]}')
    cache['anime_channels'], cache['anime'] = ids, clips
    json.dump(cache, open(CACHE, 'w'), separators=(',', ':'))
    return clips


SCENE_WORDS = re.compile(r'\b(clip|scene)\b', re.I)
NOT_SCENE = re.compile(r'\b(trailer|teaser|opening|ending|episode|ep\.?\s*\d|preview|reaction|interview|behind the scenes|featurette|music video|cast|dub cast|announcement|fest|unboxed|breakdown|first look|re-?release|in theat(?:er|re)s (?:on|april|may)|premiere|performs)\b', re.I)


# words in short-video captions that mean it is not a scene from the film
NOT_SHORT = re.compile(r'\b(shirts?|merch|steelbook|edition|blu-?ray|4k|director|interview|theat(?:er|re)s?|tickets?|soup|facts?|fans?|cosplay|award|oscar|live on stage|films?|movies?|voice|dub|pre-?order|vinyl|soundtrack|royalty|irl|cameo|thanks|expo)\b', re.I)


def match_anime(films, uploads):
    """Match anime clips to films. Two title styles count as a scene:
      "FILM | Official Clip - scene"  starts with the film and says clip or scene
      "scene | FILM"                  the part after the last bar is the film
    Trailers are left out: their title cards name the film. The longest film title wins, so a sequel's
    clip never lands on the first film; two films with one name are skipped."""
    tags = {}
    for f in films:
        tags.setdefault(norm(f['t']).replace(' ', ''), []).append(f)
        tags.setdefault(re.sub(r'[^a-z0-9]', '', f['t'].lower()), []).append(f)
    names = {}
    for f in films:
        n = norm(f['t'])
        if len(n) >= 3:
            names.setdefault(n, []).append(f)
    for vid, title in uploads.items():
        if NOT_SCENE.search(title):
            continue
        hits = []
        if SCENE_WORDS.search(title):
            t = norm(title)
            hits = [n for n in names if t == n or t.startswith(n + ' ')]
        if not hits and '|' in title:
            t = norm(title.rsplit('|', 1)[1])
            hits = [n for n in names if t == n or t == n + ' i']
        if hits:
            fs = names[max(hits, key=len)]
            if len(fs) == 1:
                have = fs[0].setdefault('vids', [])
                if vid not in have:
                    have.append(vid)
            continue
        # short vertical scenes tagged with one film: "Calcifer and Howl move the castle #howlsmovingcastle"
        found = {f['id']: f for h in re.findall(r'#(\w+)', title) if len(h) > 4 for f in tags.get(h.lower(), [])}
        if len(found) == 1 and not NOT_SHORT.search(re.sub(r'#\w+', '', title)):
            next(iter(found.values())).setdefault('shorts', []).append(vid)
    for f in films:
        # more clips than any film gets means a TV series with the film's name
        if len(f.get('vids', [])) > 12 and f['l'] == 'ja':
            f['vids'] = []
        # shorts only fill in when there are not enough proper clips
        f['shorts'] = f.get('shorts', [])[:12]


# Studios people recognise, best clue first. Within a group TMDB's own order decides.
STUDIO_TIERS = [re.compile('^(' + t + r')\b', re.I) for t in (
    # brands with a style of their own
    r'pixar|marvel studios|studio ghibli|walt disney animation|walt disney feature animation|walt disney productions|'
    r'dreamworks animation|illumination|lucasfilm|aardman|laika|blue sky studios|dc studios|dc films|sony pictures animation|'
    r'madhouse|toei animation|ufotable|comix wave films|mappa$|bones$|wit studio|production i\.g|studio chizu|trigger$',
    # the big studios
    r'warner bros\. pictures|warner bros\.?$|warner bros\. entertainment|warner bros\. animation|universal pictures|paramount pictures|paramount$|'
    r'20th century fox|20th century studios|twentieth century fox|columbia pictures|walt disney pictures|metro-goldwyn-mayer|'
    r'new line cinema|dreamworks pictures|dreamworks|united artists|tristar pictures|lionsgate|netflix|amazon mgm|apple studios|sony pictures',
    # well-known smaller ones
    r'miramax|a24|touchstone pictures|focus features|searchlight pictures|fox searchlight|orion pictures|blumhouse|summit entertainment|'
    r'dimension films|screen gems|hollywood pictures|working title|castle rock|legendary pictures|rko radio|hammer film|carolco|'
    r'the weinstein company|studiocanal|plan b|amblin entertainment|bad robot|happy madison|nickelodeon movies|bbc film|film4|gaumont|toho')]


def pick_studio(names, title=''):
    """The most recognisable of a film's companies, or the first one TMDB lists.
    A company named after the film ("The Princess Bride") would give the answer away, so it is left out."""
    t = norm(title)
    names = [n for n in names if not t or f' {t} ' not in f' {norm(n)} ']
    for tier in STUDIO_TIERS:
        for n in names:
            if tier.match(n.strip()):
                return n.strip()
    return names[0].strip() if names else ''


def details(fid):
    """Studio (the most recognisable company TMDB lists) and director(s), for the studio and director clues."""
    d = tmdb(f'/movie/{fid}', append_to_response='credits', language='en-US')
    studio = pick_studio([c['name'] for c in d.get('production_companies') or [] if c.get('name')], d.get('title', ''))
    directors = [c['name'] for c in d.get('credits', {}).get('crew', []) if c.get('job') == 'Director']
    return studio, ', '.join(dict.fromkeys(directors))


def check_videos(ids):
    ok = {}
    for i in range(0, len(ids), 50):
        d = yt('videos', part='status,contentDetails', id=','.join(ids[i:i + 50]))
        for v in d.get('items', []):
            st, cd = v.get('status', {}), v.get('contentDetails', {})
            rr = cd.get('regionRestriction', {})
            if not st.get('embeddable') or st.get('privacyStatus') != 'public':
                continue
            if cd.get('contentRating', {}).get('ytRating') == 'ytAgeRestricted':
                continue
            if REGION in rr.get('blocked', []) or ('allowed' in rr and REGION not in rr['allowed']):
                continue
            secs = iso_secs(cd.get('duration'))
            if secs >= MIN_SHORT_S:
                ok[v['id']] = secs
        print(f'\r  clips checked: {min(i + 50, len(ids))}/{len(ids)}', end='', flush=True)
    print()
    return ok


def english_films(lang='en', **extra):
    """Films in one original language, most voted first. Titles come in English (en-US), as Movieclips uses them."""
    films, page, total = [], 1, 1
    while page <= min(total, MAX_PAGES):
        d = tmdb('/discover/movie', with_original_language=lang, sort_by='vote_count.desc',
                 **{'vote_count.gte': MIN_VOTES_NAMES}, include_adult='false', page=page, language='en-US', **extra)
        total = d.get('total_pages', 1)
        for f in d.get('results', []):
            y = (f.get('release_date') or '')[:4]
            if f.get('title') and y.isdigit():
                films.append(dict(id=f['id'], t=f['title'], y=int(y), g=f.get('genre_ids', []),
                                  v=f.get('vote_count', 0), p=f.get('poster_path') or '', l=lang))
        print(f'\r  TMDB films read: {len(films)}', end='', flush=True)
        page += 1
    print()
    return films


def stills(fid):
    d = tmdb(f'/movie/{fid}/images', include_image_language='null')
    bs = [b for b in d.get('backdrops', []) if not b.get('iso_639_1') and b.get('width', 0) >= 1280]
    # best rated first, but stable, so a rebuild keeps the same frames
    bs.sort(key=lambda b: (-b.get('vote_count', 0), -b.get('vote_average', 0), b['file_path']))
    return [b['file_path'] for b in bs[:12]]


def build_daily(films, path):
    by_lvl = {l: [f['id'] for f in films if f['lvl'] == l] for l in LEVELS}
    ids = {f['id'] for f in films}
    old = {}
    try:
        old = json.load(open(path))
    except (OSError, ValueError):
        pass
    today = dt.datetime.now(dt.timezone(dt.timedelta(hours=2))).date()
    start = dt.date.fromisoformat(old['start']) if old.get('start') else today
    days = old.get('days', [])
    keep_upto = (today - start).days + 15  # today and the next 14 days never change: their clues have been checked
    days = [d for d in days[:max(0, keep_upto)]]
    # replace any film that dropped out of the list (clip removed, etc.) in kept days
    rnd = random.Random(int(hashlib.sha1(start.isoformat().encode()).hexdigest()[:8], 16) + len(days))
    recent = [i for d in days[-120:] for i in d]
    for d in days:
        for k, fid in enumerate(d):
            if fid not in ids:
                d[k] = rnd.choice(by_lvl[LEVELS[k]])
    while len(days) < keep_upto + 365:
        day = []
        for l in LEVELS:
            pool = [i for i in by_lvl[l] if i not in recent[-600:] and i not in day] or by_lvl[l]
            pick = rnd.choice(pool)
            day.append(pick)
            recent.append(pick)
        days.append(day)
    json.dump({'start': start.isoformat(), 'days': days}, open(path, 'w'), separators=(',', ':'))
    print(f'  daily.json: {len(days)} days from {start}')


def main():
    if not TMDB_KEY or not YT_KEY:
        sys.exit('Set TMDB_KEY and YT_KEY (see the top of this file).')
    print('1/5 Movieclips clips')
    clips = {}
    for vid, title in movieclips_uploads():
        p = parse_clip(title)
        if p:
            clips.setdefault((p[0], p[1]), []).append(vid)
    print(f'  {sum(map(len, clips.values()))} clips for {len(clips)} films')

    print('2/5 TMDB English films')
    films = english_films()
    # anime: Japanese animated films (English titles), shown as their own category in the game
    seen = {f['id'] for f in films}
    films += [f for f in english_films('ja', with_genres='16') if f['id'] not in seen]
    films.sort(key=lambda f: -f['v'])
    names = [[f['t'], f['y']] for f in films]

    print('3/5 matching')
    matched = []
    for f in films:
        if f['v'] < MIN_VOTES_PLAY:
            continue
        n = norm(f['t'])
        vids = clips.get((n, f['y'])) or clips.get((n, f['y'] - 1)) or clips.get((n, f['y'] + 1))
        if vids:
            f['vids'] = list(vids)
            matched.append(f)
    print(f'  {len(matched)} films have Movieclips scenes')
    anime = [f for f in films if f['l'] == 'ja' and f['v'] >= MIN_VOTES_PLAY]
    before = {f['id'] for f in matched}
    match_anime(anime, anime_uploads())
    matched += [f for f in anime if (f.get('vids') or f['shorts']) and f['id'] not in before]
    print(f'  {sum(1 for f in matched if f["l"] == "ja")} anime films have clips (Movieclips, GKIDS, Crunchyroll)')

    print('4/5 checking clips (embeddable, not blocked in Finland)')
    ok = check_videos(sorted({v for f in matched for v in f.get('vids', []) + f.get('shorts', [])}))
    bad = bad_frames.load()  # clues taken out by the weekly clue check
    for v in [v for v in ok if 'c:' + v in bad and bad['c:' + v] != 'clip gone or blocked']:
        del ok[v]
    for f in matched:
        f['c'] = ([[v, ok[v]] for v in f.get('vids', []) if ok.get(v, 0) >= MIN_CLIP_S] +
                  [[v, ok[v], 1] for v in f.get('shorts', []) if v in ok])[:CLIPS_PER_FILM]  # third value 1 = vertical short
    matched = [f for f in matched if f['c']]
    print(f'  {len(matched)} films have a working clip')

    print('5/5 stills')
    with ThreadPoolExecutor(8) as ex:
        for f, s in zip(matched, ex.map(lambda f: stills(f['id']), matched)):
            f['f'] = [p for p in s if 't:' + p not in bad][:8]
    playable = [f for f in matched if len(f['f']) >= MIN_STILLS]
    print(f'  {len(playable)} films have {MIN_STILLS}+ textless stills')
    print('   studios and directors')
    with ThreadPoolExecutor(8) as ex:
        for f, (st, di) in zip(playable, ex.map(lambda f: details(f['id']), playable)):
            f['st'], f['di'] = st, di

    playable.sort(key=lambda f: (-f['v'], f['id']))
    n, edges, acc = len(playable), [], 0
    for s in SPLIT:
        acc += s
        edges.append(round(acc * n))
    for i, f in enumerate(playable):
        f['lvl'] = LEVELS[next(k for k, e in enumerate(edges) if i < e)]

    gl = tmdb('/genre/movie/list', language='en-US').get('genres', [])
    genres = {str(g['id']): g['name'] for g in gl if g['name'] != 'TV Movie'}
    out = {
        'v': 1,
        'built': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ'),
        'genres': genres,
        'levels': LEVELS,
        # [id, title, year, level index, genre ids, poster, stills, [[clip id, seconds], ...], original language, studio, director]
        'films': [[f['id'], f['t'], f['y'], LEVELS.index(f['lvl']), f['g'], f['p'], f['f'], f['c'], f['l'], f['st'], f['di']] for f in playable],
        'names': names,
    }
    json.dump(out, open(os.path.join(ROOT, 'movies.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    bad_frames.apply(bad)
    print(f'movies.json: {len(playable)} playable films, {len(names)} names')
    build_daily(playable, os.path.join(ROOT, 'daily.json'))


if __name__ == '__main__':
    main()
