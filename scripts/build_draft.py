#!/usr/bin/env python3
"""Build DATA.draft (Draft tab: steals, busts, draft board) from data/espn.

Reads data/espn/draft.json (written by fetch_espn.py), the week-NN.json box
scores, league.json rosters and team-map.json. Season totals run through
DATA.league.currentWeek in index.html (capped at regularSeasonWeeks), so the tab
never counts a live week or a playoff week.

Writes the generated block between the DRAFT-DATA markers in index.html and
prints a report to write DATA.draftCopy from. Never hand-edit DATA.draft.

Value = what the pick returned minus what the slot should have returned, in
half-PPR points through the current week. The slot's expectation is what the
Nth-best finisher at the position scored, where N is the pick's order among
players drafted at that position (the 3rd RB taken is measured against the RB3
finisher). Both sides are floored at replacement level, the best player a team
could have picked up: the 13th-best QB/TE/K/D/ST and the 31st-best RB/WR
(12 teams x 2 RB/WR + 6 of the 12 flex spots). So a bust is charged only for
the gap down to a waiver-level player, and a late-round flop costs nothing.

Usage: python3 scripts/build_draft.py [--report-only]
"""
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
ESPN = ROOT / "data" / "espn"
HTML = ROOT / "index.html"
START, END = "/* DRAFT-DATA:START", "/* DRAFT-DATA:END */"


def main():
    html = HTML.read_text()
    m = re.search(r"currentWeek:\s*(\d+)", html)
    reg = re.search(r"regularSeasonWeeks:\s*(\d+)", html)
    # The Draft tab grades the regular season; playoff weeks never count.
    thru = min(int(m.group(1)), int(reg.group(1)) if reg else 99)
    draft = json.loads((ESPN / "draft.json").read_text())
    tmap = {int(k): v for k, v in json.loads((ESPN / "team-map.json").read_text()).items()}
    league = json.loads((ESPN / "league.json").read_text())
    players = draft["players"]

    def total(pid):
        p = players.get(str(pid))
        if not p:
            return None
        return round(sum(v for k, v in p["weeks"].items() if int(k) <= thru), 2)

    # Current owner of every rostered player.
    now = {r["playerId"]: tmap[t["teamId"]] for t in league["teams"] for r in t["roster"]}

    # Per-week roster/lineup history from the box scores.
    hist = {}  # playerId -> list of (week, teamKey, started, pts)
    for wk in range(1, thru + 1):
        f = ESPN / f"week-{wk:02d}.json"
        if not f.exists():
            sys.exit(f"missing {f.name}")
        for g in json.loads(f.read_text())["games"]:
            for side in ("home", "away"):
                key = tmap[g[side]["teamId"]]
                for r in g[side]["players"]:
                    hist.setdefault(r["playerId"], []).append(
                        (wk, key, r["slot"] if r["slot"] in ("BE", "IR") else "start", r["points"] or 0))

    # Positional finish: every player in the pool, by points through `thru`.
    by_pos = {}
    for pid, p in players.items():
        t = total(pid)
        by_pos.setdefault(p["pos"], []).append(t)
    for v in by_pos.values():
        v.sort(reverse=True)

    repl = {pos: v[(30 if pos in ("RB", "WR") else 12)] for pos, v in by_pos.items()}

    def finish_rank(pos, pts):
        return 1 + sum(1 for x in by_pos[pos] if x > pts)

    picks, pos_seen = [], {}
    missing = [p for p in draft["picks"] if str(p["playerId"]) not in players]
    if missing:
        sys.exit(f"{len(missing)} drafted players have no stats in draft.json; re-run the ESPN fetch")
    for pk in draft["picks"]:
        pid, key = pk["playerId"], tmap[pk["teamId"]]
        p = players[str(pid)]
        pos = p["pos"]
        pos_seen[pos] = pos_seen.get(pos, 0) + 1
        slot = pos_seen[pos]
        pts = total(pid)
        exp = by_pos[pos][slot - 1]
        val = round(max(pts, repl[pos]) - max(exp, repl[pos]), 2) + 0.0
        h = [x for x in hist.get(pid, []) if x[1] == key]
        started = round(sum(x[3] for x in h if x[2] == "start"), 2)
        benched = round(sum(x[3] for x in h if x[2] == "BE"), 2)  # IR-slot points count as neither
        picks.append({
            "ov": pk["overall"], "rd": pk["round"], "pk": pk["pick"], "team": key,
            "name": p["name"], "pos": pos, "nfl": p["nfl"], "pts": pts,
            "slot": slot, "fin": finish_rank(pos, pts), "exp": exp, "val": val,
            "started": started, "benched": benched, "elsewhere": round(pts - started - benched, 2) + 0.0,
            "wks": len(h), "last": max((x[0] for x in h), default=0), "now": now.get(pid, ""),
        })

    drafted = {p["playerId"] for p in draft["picks"]}
    und = []
    for pid, p in players.items():
        if int(pid) in drafted:
            continue
        pts = total(pid)
        by_team = {}
        for wk, key, st, x in hist.get(int(pid), []):
            if st == "start":
                by_team[key] = round(by_team.get(key, 0) + x, 2)
        top = max(by_team.items(), key=lambda kv: kv[1]) if by_team else ("", 0)
        und.append({"name": p["name"], "pos": p["pos"], "nfl": p["nfl"], "pts": pts,
                    "vor": round(pts - repl[p["pos"]], 2),
                    "fin": finish_rank(p["pos"], pts), "now": now.get(int(pid), ""),
                    "topTeam": top[0], "topStarted": top[1]})
    und.sort(key=lambda u: -u["vor"])
    und = und[:12]

    # Team totals.
    pf = {}
    for wk in range(1, thru + 1):
        for g in json.loads((ESPN / f"week-{wk:02d}.json").read_text())["games"]:
            for side in ("home", "away"):
                key = tmap[g[side]["teamId"]]
                pf[key] = round(pf.get(key, 0) + (g[side]["points"] or 0), 2)
    teams = {}
    for key in sorted(set(tmap.values())):
        mine = [p for p in picks if p["team"] == key]
        teams[key] = {
            "val": round(sum(p["val"] for p in mine), 2),
            "started": round(sum(p["started"] for p in mine), 2),
            "pf": pf[key], "kept": sum(1 for p in mine if p["now"] == key),
        }

    d_ms = draft.get("date")
    when = datetime.fromtimestamp(d_ms / 1000, ZoneInfo("America/Chicago")) if d_ms else None
    order = [p["team"] for p in sorted(picks, key=lambda p: p["ov"]) if p["rd"] == 1]
    block = {
        "thru": thru, "type": (draft.get("type") or "").title(),
        "date": f"{when:%A, %b} {when.day}, {when.year}" if when else "",
        "rounds": max(p["rd"] for p in picks), "order": order,
        "finish": {pos: by_pos[pos][:pos_seen[pos]] for pos in pos_seen}, "repl": repl,
        "picks": picks, "undrafted": und, "teams": teams,
    }
    report(block)
    if "--report-only" in sys.argv:
        return

    body = ("/* DRAFT-DATA:START generated by scripts/build_draft.py from data/espn — don't hand-edit */\n"
            "DATA.draft = " + json.dumps(block, ensure_ascii=False, separators=(",", ":"))
            .replace('{"ov"', '\n{"ov"').replace('{"name"', '\n{"name"') + ";\n" + END)
    if START in html:
        a = html.index(START)
        b = html.index(END) + len(END)
        html = html[:a] + body + html[b:]
    else:
        sys.exit("DRAFT-DATA markers not found in index.html")
    HTML.write_text(html)
    print(f"\nwrote DATA.draft through Week {thru}")


def report(D):
    picks = D["picks"]
    f = lambda p: (f"#{p['ov']:>3} R{p['rd']:<2} {p['team']:<5} {p['name']:<24} {p['pos']}{p['slot']:<3} "
                   f"fin {p['pos']}{p['fin']:<3} pts {p['pts']:>6.2f} exp {p['exp']:>6.2f} val {p['val']:>+7.2f} "
                   f"started {p['started']:>6.2f} bench {p['benched']:>6.2f} else {p['elsewhere']:>6.2f} now {p['now'] or 'FA'}")
    print(f"DRAFT REPORT through Week {D['thru']} — copy.for must be {D['thru']}")
    print("replacement level: " + ", ".join(f"{k} {v:.2f}" for k, v in D["repl"].items()) + "\n\nTOP STEALS")
    for p in sorted(picks, key=lambda p: -p["val"])[:12]:
        print(f(p))
    print("\nTOP BUSTS")
    for p in sorted(picks, key=lambda p: p["val"])[:12]:
        print(f(p))
    print("\nTEAMS (draft value, starting pts from draftees / PF, draftees still rostered)")
    for k, t in sorted(D["teams"].items(), key=lambda kv: -kv[1]["val"]):
        print(f"{k:<5} {t['val']:>+8.2f}  {t['started']:>7.2f}/{t['pf']:<7.2f} {100 * t['started'] / t['pf']:5.1f}%  kept {t['kept']}")
    print("\nBEST / WORST BY ROUND")
    for r in range(1, D["rounds"] + 1):
        rp = sorted([p for p in picks if p["rd"] == r], key=lambda p: -p["val"])
        print(f"R{r:<2} best {rp[0]['name']} ({rp[0]['team']}, {rp[0]['val']:+.2f})  worst {rp[-1]['name']} ({rp[-1]['team']}, {rp[-1]['val']:+.2f})")
    print("\nUNDRAFTED")
    for u in D["undrafted"]:
        print(f"{u['name']:<24} {u['pos']}{u['fin']:<3} {u['pts']:>6.2f} vor {u['vor']:>+7.2f} now {u['now'] or 'FA':<5} most started by {u['topTeam'] or '-'} ({u['topStarted']})")


if __name__ == "__main__":
    main()
