# Frame: film guessing game

Name the film from a single frame. Miss or skip and the next clue opens: the studio, four more frames, a 10-second clip, the director. Same family as [Tenth](https://vkrtti.github.io/tenth/).

- Play: https://vkrtti.github.io/frame/
- Modes: Daily 5 (the same five films for everyone each day, Helsinki time, Easy → Impossible), a 5-film run, endless Unlimited, and 5-round games from genre and decade categories.
- Points: 100 from one frame, 80 with the studio, 60 from four frames, 40 from the clip, 20 with the director.
- Films: English-language films from TMDB with at least 300 votes that have a working Movieclips scene, plus anime films (Japanese animation) with clips from Movieclips, GKIDS or Crunchyroll (GKIDS's vertical shorts fill in for films without other clips; all anime films take their frames from TMDB). Difficulty is fame: the film's place by TMDB vote count (Easy = top 12 %, then 18 %, 25 %, 25 %, 20 %). In categories, difficulty is the place among that category's films.
- Stills: textless TMDB backdrops (at least 5 per film). Clips: Movieclips scenes checked to be public, embeddable, not age-restricted and not blocked in Finland. The player is scaled so YouTube's title bar falls outside the screen, and a cover takes all clicks.
- The guess list holds every English film with 80+ votes, so the list itself gives nothing away.
- No repeats: the last 600 films seen in this browser are skipped where possible.

## Data build

`tools/build.py` writes `movies.json` and `daily.json`. It runs in GitHub Actions every Monday night and on demand (Actions → Build film list → Run workflow). It needs two repository secrets (Settings → Secrets and variables → Actions):

- `TMDB_KEY`: TMDB API key (themoviedb.org → Settings → API)
- `YT_KEY`: YouTube Data API v3 key (Google Cloud Console → enable YouTube Data API v3 → Credentials → API key)

The keys are only used by the build and the clue check; the site itself has no keys. Daily days already played (and the next 14) never change on a rebuild.

## Clue check

`tools/clue_check.py` looks at the frames and clips players see. It runs in GitHub Actions every Monday after the film list build (Actions > Clue check > Run workflow for an extra run): the films of the next 14 Daily 5 days, plus a fifth of all films, so every film is seen in 5 weeks. All clips are checked every time.

- Taken out at once: frames that are too dark, blank, missing, the same picture twice, that show the film's title or the Movieclips end card (often with the poster); clips that are gone or blocked in Finland.
- Not checked by itself: what happens inside a clip, and frames that give the film away without its title. Picture sheets for a look by eye are on the branch `clue-check` (`report.json`, `daily-*.jpg`, `review-*.jpg`).
- The list is `tools/bad-frames.json`. By hand: `python3 tools/bad_frames.py add "y:VIDEO:2" "reason"` (or `remove`), then commit it with `movies.json`.

## Editing the page

Edit `index.src.html`, then run `python3 tools/assemble.py` to write `index.html` (fills in the logo path and the build stamp that makes browsers reload a new version).

## Privacy

No cookies, analytics or ads. Stats and progress stay in the visitor's browser. Fonts are self-hosted (Poppins, SIL OFL). Stills come from TMDB's image server; clips play in YouTube's privacy-enhanced (youtube-nocookie.com) player only when you reach the clip. Full notice: `privacy.html`.

This product uses the TMDB API but is not endorsed or certified by TMDB.
