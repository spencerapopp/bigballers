# Big Ballers dashboard runbook

Instructions for the scheduled Claude runs that keep https://spencerapopp.github.io/bigballers/ current. The site is one file, `index.html`, served by GitHub Pages from `main`. Spencer Popp (team "Saquon my Dak", ESPN teamId 1) is the league manager and owner of this repo.

## Where things live

| What | Where |
|---|---|
| League | ESPN "BIG BALLERS 2026-2027", leagueId 432801, season 2026. Half-PPR, H2H points, 12 teams, 14-week regular season, 6 playoff teams, tiebreaker total points for. |
| League data (source of truth for numbers) | `data/espn/*.json`, written by the **ESPN data refresh** GitHub Action (`.github/workflows/espn-data.yml`, `scripts/fetch_espn.py`) at 11:15 and 22:15 UTC daily. |
| Site data | The `const DATA = {...}` script block in `index.html`, plus `DATA.copy = {...}` (headline, storylines, grades, power blurbs, preview copy), `DATA.news = {...}` (injuries, sources, experts), `DATA.daily = {...}` (the Daily Note card at the top of the overview) and `DATA.playoffs = {...}` (remaining schedule, in-progress week, playoff copy; see "Playoff race"). Every section on the page renders from these. |
| Rendering code | The last `<script>` block. Don't touch it unless a section is visibly broken. |
| Audit | `node scripts/check_site.mjs` must pass before any commit. |
| Archive | Google Drive: `Big Ballers League / 2026 Dashboard / Week N / index.html` (2026 Dashboard folder id `1OX2K5GVAhdqjknCWx0XGK_mWEaHeM3uZ`). |

### data/espn files

- `league.json`: teams (records, PF/PA, streak, waiver rank, move counts, current rosters with injury status and lineup slot), full schedule with scores, current scoring/matchup period.
- `week-NN.json`: box score per matchup for week NN. Every rostered player with lineup slot, actual points, ESPN projection, injury status.
- `transactions-NN.json`: executed adds, drops, waiver claims and trades in week NN (lineup shuffles excluded).
- `free-agents.json`: top 60 available players by ownership, with injury tags.
- `nfl-schedule.json`: every NFL team's bye and kickoff times.
- `draft.json`: every draft pick plus per-week points (league scoring) for each drafted player and the top 500 scorers. Feeds the Draft tab.
- `team-map.json`: ESPN teamId → dashboard key (`SAP`, `LHC`, ...). If a team renames, update `DATA.teams` but never re-key.

Player rows in `DATA.weeks[w].teams[key].starters/bench` are `[slot, name, NFL team, pos, ESPN projection, actual points]`. Build them from `week-NN.json` with a script, never by hand-copying numbers.

## Before every run

1. Clone `spencerapopp/bigballers` and `git pull`.
2. Check data freshness: `gh api repos/spencerapopp/bigballers/actions/workflows/espn-data.yml/runs?per_page=1`. If the latest run is older than 3 hours or failed, dispatch it (`gh api -X POST repos/spencerapopp/bigballers/actions/workflows/espn-data.yml/dispatches -f ref=main -f 'inputs[weeks]=recent'`), poll every 30s for up to 6 minutes, then `git pull`.
3. If the latest run **failed** at the "Fetch league data" step (check `gh api repos/spencerapopp/bigballers/actions/runs/<id>/jobs`), read the reason from the job's annotations: `gh api repos/spencerapopp/bigballers/check-runs/<job id>/annotations` (title "ESPN fetch failed"). Run logs aren't readable from Claude sessions. "Secrets are missing" or "HTTP 401/403" means the ESPN cookies need adding or refreshing. Dispatch once more; if it fails again, stop. Don't edit the site. Tell Spencer: "ESPN data pull is failing, most likely the login expired. On fantasy.espn.com in Chrome, copy the espn_s2 and SWID cookies into the repo's Actions secrets ESPN_S2 and ESPN_SWID."
4. Compare what's on the site with the ESPN files to decide what changed.

## Weekly full update (Tuesday morning, after Monday Night Football)

The week just finished is W = `league.json` → the last matchup period whose games all have final scores. Next week is W+1.

1. Add `DATA.weeks[W]` from `week-W.json`: games (same away/home order ESPN uses), each team's score, projection, starters and bench, `full: true`. Add the kickoff `windows` block like prior weeks, using `nfl-schedule.json`.
2. Re-pull weeks W-1 and W-2 and apply any ESPN stat corrections to scores and player rows.
3. Update `league.currentWeek = W` and `league.updated` (e.g. "Tuesday, Oct 20, 2026").
4. Rewrite `DATA.copy` for the week: kicker/headline/deck, storylines, recaps[W], team grades and report titles for all 12 teams, power blurbs, loss/game of the week, needs, receipts, Thursday-night note, preview copy for W+1.
5. Rebuild `DATA.preview` for W+1: matchups with ESPN projections and win odds, waiver order, best available (`free-agents.json`), upcoming byes, bench notes, `asOf`.
6. Refresh `DATA.news`: current injury tags for every rostered player who matters (starter or flex-worthy), with a source URL per player (ESPN player pages, team reports) and current expert links (ESPN rankings, waiver pickups, winners/losers). Use web search for this. Paraphrase; no quotes over a dozen words.
7. History/record book: update any season or all-time records broken this week.
8. Rewrite `DATA.daily` for Tuesday: open lineup holes for W+1, waiver order highlights, anything critical before Wednesday's waiver run.
9. Playoff race (Weeks 12-14 and the final standings): follow "Playoff race" below.
10. Draft tab: follow "Draft tab" below.
11. Audit (below), commit `Week W full update`, push, archive to Drive as `2026 Dashboard/Week W/index.html` (create the folder).

The overview is a league-wide week in review. Matchups, comebacks and storylines get their own sections. Every team gets a real paragraph of analysis. Include the true win/loss matrix (each team vs. every other team's score each week) and keep it consistent with the scores.

## Playoff weeks (15–17)

Playoff weeks go in `DATA.weeks` like any other week (`full: true`, windows, starters/bench), with these differences:

- Byes are one-team entries at the end of `games`, e.g. `["DB"]`, so the indexes of the real games (recaps, `stage`, `feature.game.index`) line up. The bye team still gets a `teams` entry with its ESPN score.
- Optional `stage: ["Quarterfinal", ...]` labels each real game on the Scores tab, in `games` order.
- The engine's `weekNums()` returns regular-season weeks only, so standings, all-play, power rankings, the true-record matrix, season insights and the Playoff Race tab stay frozen at Week 14 (records must still match `league.json`). `allWeekNums()` drives the week switchers and top performances.
- The Draft tab stays at the regular season: `build_draft.py` and the checker cap `thru` at `regularSeasonWeeks`, so `draftCopy` doesn't need a rewrite.
- `DATA.playoffs.copy.for` stays `"W14"`; update its `teaser`, `deck` and team notes with bracket results in plain text.
- The preview covers every Week W+1 game (semifinals, fifth place, consolation ladder) from `week-(W+1).json`.

## Quick update (Wednesday–Monday, about 7:45 AM and 5:45 PM Central)

Goal: keep the page true between weekly updates. Small and factual.

Make an update **only** if at least one of these happened since the last commit to `index.html`:

- An executed add, drop, waiver claim or trade (`transactions-*.json`).
- An injury designation changed for a player in a lineup or on the bench (Q/D/O/IR/active), or credible news that changes whether a starter plays (ruled out, placed on IR, activated, suspension).
- A stat correction changed a final score or result.
- Kickoff-window news for this week's matchups that changes what the preview says (e.g. a projected starter now on bye or out with no backup).

If none happened: don't edit, don't commit. End the run with a one-line note. A quick update with nothing to report is a success.

When there is something:

- Rewrite `DATA.daily` (the Daily Note at the top of the overview): `date` (e.g. "Saturday, Oct 17"), `asOf` ("ESPN 11:15 AM CT"), and 2 to 6 `items` of `[level, teamKey or null, text]`, most urgent first. `out` = a starter who won't play or a lineup hole with no fix on the roster; `watch` = a questionable starter or a decision that matters before the next kickoff; `info` = league-wide moves, kickoff locks. One or two sentences each, facts first, same voice. Replace the whole list each time; it's today's note, not a log. If nothing material happened, leave it alone.
- Otherwise edit only `DATA.news` (injuries, alsoTagged, sources, asOf), `DATA.preview` (lineup notes, needs, bench notes, asOf), the Thursday note, a team's `needs` line, and `league.updated`. Add a dated line to the relevant team's preview note if it matters for the matchup.
- `DATA.news.sources` entries are `[player name, url]`, and the page matches each injury to its source by **player name**, so the name must be spelled exactly as in the injury row. When you remove a source, keep the injury rows' last field (the index) pointing at the right entry or the checker will warn; never leave an injury row without a same-named source (the checker fails it).
- During live games the Daily Note can flag inactives and late scratches, never scores.
- Don't rewrite the headline, grades, recaps or power rankings. Those belong to Tuesday.
- Leave `DATA.playoffs` alone, except the Monday-morning live refresh described under "Playoff race".
- Commit message names the facts: `Quick update: Darren claims Matt Gay, drops Mevis; Lamb out (quad)`.
- During live games (Thu night, Sun, Mon night) don't publish live scores; final results wait for Tuesday.

## Playoff race

The Playoff Race tab (plus the odds strip at the top of the overview, the Playoff Odds column in Standings and the stakes line on each preview card) is computed in the browser from `DATA.weeks`, `DATA.playoffs.schedule`, `DATA.playoffs.live` and `DATA.playoffs.proj`. Simulation is seeded, so the same DATA always produces the same numbers. Only `DATA.playoffs.copy` is hand-written.

`node scripts/playoff_report.mjs` prints every number the tab shows (odds, bye odds, What You Need grid, each game's win/loss odds and ripple effects) and the value `copy.for` must have. Write copy from that output only.

Tuesday weekly update:

1. Delete `DATA.playoffs.live` once its week is in `DATA.weeks` (the checker fails otherwise).
2. `DATA.playoffs.schedule` keeps every remaining regular-season week; leave played weeks in place (the engine skips them and the checker compares them to `DATA.weeks`).
3. Freeze next week's ESPN projections: `DATA.playoffs.proj = { week: W+1, teams: { KEY: projected total, ... } }` from `DATA.preview.games[].proj`. After Week 14 is final, delete `proj`.
4. Rewrite all of `DATA.playoffs.copy`: `for` (exact value from the report), `kicker`, `headline`, `deck`, `teaser` (one or two sentences for the overview strip) and a note for every team in `teams`. Same voice as the rest of the page. Every percentage must match the report as printed (it uses the page's rounding). Don't compare points-for across teams when some teams' totals include a live week and others don't.

Monday quick update (morning run, before Monday Night Football, only if Monday has games that matter):

- Optionally refresh the live block: `python3 scripts/playoff_live.py W "Monday 7:45 AM CT, before <MNF game>"` and paste it over `DATA.playoffs.live`, then rewrite `DATA.playoffs.copy` from the report. Never run it while games are in progress. A game whose trailing side needs more than 3x its remaining projection + 15 is shown as out of reach and counted as decided.

The copy is tied to its inputs: if `copy.for` doesn't match the current inputs, the page hides the hand-written copy and the checker fails. If you can't rewrite it in a run, don't touch `DATA.playoffs` at all.

## Draft tab

Steals, busts, team draft grades, the draft board and the best undrafted players. All numbers are generated; only `DATA.draftCopy` is hand-written.

Tuesday weekly update, after `league.currentWeek` is bumped:

1. `python3 scripts/build_draft.py` rewrites the `DATA.draft` block between the `DRAFT-DATA` markers (season totals through `currentWeek`, so a live week never counts) and prints the report. Never hand-edit that block.
2. Rewrite `DATA.draftCopy` from the report only: `for` = the new week, `headline`, `deck`, a line for each player in the top-10 steals and busts (`picks`, keyed by exact player name) and a line for every team (`teams`). Same voice. Injury reasons need a source in the line, like the rest of the page.
3. The checker fails if `DATA.draft.thru` or `draftCopy.for` doesn't match `currentWeek`, and recomputes every pick's value and started/benched points from `DATA.weeks`.

Value = points minus what the Nth-best finisher at the position scored (N = the pick's order among players drafted at that position), both sides floored at replacement level (13th-best QB/TE/K/D/ST, 31st-best RB/WR). Quick updates leave the Draft tab alone. If `draft.json` is missing or stale, dispatch the ESPN data workflow; the draft pull is fail-soft and shows up as a "Draft fetch" warning annotation on the run.

## Voice

- Edgy, rude, borderline offensive. It's a fun league among friends. Roast decisions with numbers: a manager benching 30 points, starting a player on bye, chasing last week's waiver hero.
- Real stats only. Every number must come from `data/espn` or a cited source. No invented quotes, no made-up projections, no fake trends.
- No filler. Ban: "in a stunning turn of events", "it's worth noting", "let's dive in", "only time will tell", "a testament to", "at the end of the day", "buckle up", exclamation-mark hype, emoji, and paragraphs that restate the table above them. Lead with the fact, then the joke.
- Name managers by first name or last name the way the current copy does (Spencer, Kyle, Bagwell, Kramer, Verber, Rohan...).
- Keep the design: blue scheme built on `#5F93DB`. No green or yellow accents.

## Audit (every run that edits)

1. `node scripts/check_site.mjs` passes: scripts compile, each team's starters sum to its score, every week covers all 12 teams once, scores match ESPN, every injury/needs/daily/preview reference resolves, the playoff schedule/live block is consistent, playoff odds add up to 6 spots and 2 byes, the IN/OUT math agrees with the simulation, `DATA.playoffs.copy.for` matches the inputs, and the page renders in headless Chromium with every tab opened and no "couldn't be drawn" section. If the output says the render test was skipped (Playwright missing), install it (`npm i -g playwright && npx playwright install chromium`) and rerun; don't push on a skipped render test.
2. Records, PF/PA and standings on the page match `league.json` exactly.
3. Every injury line has a current tag from `league.json`/`week` rosters and a source.
4. Read the diff (`git diff --stat`, then skim). If a quick update touched anything outside the allowed sections, revert that part.

## Commit and push

```
git add index.html data/espn/team-map.json
git commit -m "<message>"
git pull --rebase origin main
git push origin HEAD:main
```

End commit messages with the attribution trailer your session instructions specify. GitHub Pages deploys within a couple of minutes.

## When something fails

- ESPN cookies expired → see step 3 of "Before every run".
- Action can't be dispatched or polled → use the existing `data/espn` files if they're under 12 hours old; otherwise skip the run and say why.
- Audit fails and you can't fix it in the run → don't push. Report the failure lines.
- Drive archive fails → the push still stands; mention it in the run summary.
