"""Print a DATA.playoffs.live block for a week in progress, from data/espn.

Usage: python3 scripts/playoff_live.py 13 "Sunday 11:40 PM CT, after Sunday night"

pts  = starters' points so far (checked against ESPN's live total)
left = starters whose NFL game hasn't kicked off yet [name, NFL, pos, ESPN proj]
Run it only between games (never while a game is in progress: a player mid-game
would be counted as finished). Paste the output over DATA.playoffs.live, then
rewrite DATA.playoffs.copy from scripts/playoff_report.mjs.
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

root = Path(__file__).resolve().parent.parent / "data" / "espn"
week, as_of = int(sys.argv[1]), sys.argv[2]
tmap = json.loads((root / "team-map.json").read_text())
box = json.loads((root / f"week-{week:02d}.json").read_text())
nfl = json.loads((root / "nfl-schedule.json").read_text())
now = datetime.now(timezone.utc).isoformat()
kick = {t["abbr"]: g["kickoff"] for t in nfl["teams"] for g in t["games"] if g["week"] == week}

rows = []
for g in box["games"]:
    row = {"g": [tmap[str(g["away"]["teamId"])], tmap[str(g["home"]["teamId"])]], "pts": [], "left": []}
    for side in ("away", "home"):
        s = g[side]
        starters = [p for p in s["players"] if p["slot"] not in ("BE", "IR")]
        pts = round(sum(p["points"] for p in starters), 2)
        live = s.get("pointsLive")
        if live is not None and abs(pts - live) > 0.011:
            sys.exit(f"{row['g']}: starters add to {pts}, ESPN live total {live}")
        row["pts"].append(pts)
        row["left"].append([[p["name"], p["nfl"], p["pos"], round(p["proj"], 2)]
                            for p in starters if kick.get(p["nfl"], "") > now])
    rows.append(row)

print(f'live: {{ week: {week}, asOf: {json.dumps(as_of)}, games: [')
print(",\n".join(json.dumps(r) for r in rows))
print("] },")
