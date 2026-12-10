"""Build offline sample responses so the whole pipeline can be tested without API keys.

- nfl_games.csv: a real copy of the nflverse file (pass its path as the first argument)
- nba_games.json: SAMPLE balldontlie-shaped season (made-up scores) plus this week's real schedule
- odds_nfl.json / odds_nba.json: SAMPLE The Odds API-shaped responses built from lines posted on Dec 10, 2026
"""
import json, random, shutil, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).parent / "fixtures"; HERE.mkdir(exist_ok=True)
sys.path.insert(0, str(Path(__file__).parent.parent / "pipeline"))
import config as C

ET = ZoneInfo("America/New_York"); rng = random.Random(7)
shutil.copy(sys.argv[1], HERE / "nfl_games.csv")

# ---------- NBA sample season (net ratings roughly like the real 2026-27 standings) ----------
NET = {"SAS": 10.5, "HOU": 9.8, "MIN": 9.3, "BOS": 6.9, "MEM": 5.7, "LAL": 5.1, "POR": 7.0, "DET": 4.2, "NYK": 1.6, "ATL": 1.6,
       "PHI": 1.0, "OKC": 1.4, "TOR": 0.8, "MIA": -0.3, "DEN": -0.1, "CLE": -2.1, "GSW": 0.2, "DAL": 1.0, "IND": -2.3, "ORL": -2.2,
       "PHX": -1.3, "UTA": -2.6, "LAC": -4.1, "BKN": -7.4, "NOP": -6.1, "WAS": -7.2, "CHI": -7.0, "CHA": -9.0, "MIL": -7.9, "SAC": -10.1}
teams = list(NET); games = []; gid = 1000
def team(ab): return {"abbreviation": ab, "full_name": C.NBA_TEAMS[ab][0]}
day = datetime(2026, 10, 21, tzinfo=ET)
while day < datetime(2026, 12, 10, tzinfo=ET):
    pool = teams[:]; rng.shuffle(pool)
    for k in range(0, rng.choice([8, 10, 12]), 2):
        h, a = pool[k], pool[k + 1]
        hs = round(rng.gauss(114 + (NET[h] - NET[a]) / 2 + 1.1, 11)); as_ = round(rng.gauss(114 - (NET[h] - NET[a]) / 2 - 1.1, 11))
        if hs == as_: hs += 3
        dt = day.replace(hour=19, minute=30).astimezone(timezone.utc)
        games.append(dict(id=gid, date=day.strftime("%Y-%m-%d"), datetime=dt.isoformat().replace("+00:00", "Z"), season=2026,
                          status="Final", status_state="final", postseason=False, postponed=False,
                          home_team=team(h), visitor_team=team(a), home_team_score=hs, visitor_team_score=as_)); gid += 1
    day += timedelta(days=1)
# this week's real schedule (away, home, ET start)
WEEK = [("NYK","CHA","2026-12-10 19:00"),("CHI","ORL","2026-12-10 19:00"),("DET","PHI","2026-12-10 19:00"),("IND","WAS","2026-12-10 19:00"),
 ("NOP","BKN","2026-12-10 19:30"),("CLE","MIA","2026-12-10 19:30"),("POR","DAL","2026-12-10 20:00"),("TOR","MIL","2026-12-10 20:00"),
 ("OKC","PHX","2026-12-10 21:00"),("DEN","GSW","2026-12-10 22:00"),("UTA","LAL","2026-12-10 22:00"),("MIN","SAC","2026-12-10 22:00"),
 ("HOU","LAC","2026-12-10 22:30"),("SAS","BOS","2026-12-11 20:00"),("MIL","MEM","2026-12-12 17:00"),("CHA","WAS","2026-12-12 19:00"),
 ("ORL","PHI","2026-12-12 19:30"),("GSW","CLE","2026-12-12 20:00"),("NYK","MIA","2026-12-12 20:30"),("MIN","PHX","2026-12-12 21:00"),
 ("DEN","UTA","2026-12-12 21:30"),("ATL","POR","2026-12-12 22:00"),("BOS","BKN","2026-12-13 15:00"),("TOR","OKC","2026-12-13 15:30"),
 ("DET","IND","2026-12-13 17:00"),("HOU","CHI","2026-12-13 18:00"),("LAC","SAS","2026-12-13 19:00"),("NOP","SAC","2026-12-13 21:00"),
 ("TOR","CHA","2026-12-14 19:00"),("BKN","DET","2026-12-14 19:00"),("PHI","ORL","2026-12-14 19:00"),("WAS","BOS","2026-12-14 19:30"),
 ("MIA","CHI","2026-12-14 20:00"),("MIL","DAL","2026-12-14 20:00"),("GSW","MEM","2026-12-14 20:00"),("NYK","HOU","2026-12-14 20:30"),
 ("ATL","PHX","2026-12-14 21:00"),("MIN","UTA","2026-12-14 21:00"),("NOP","LAL","2026-12-14 22:00"),("SAS","CLE","2026-12-15 20:00"),
 ("DEN","POR","2026-12-15 23:00"),("WAS","BOS","2026-12-16 19:00"),("LAC","CHA","2026-12-16 19:00"),("PHX","DET","2026-12-16 19:00"),
 ("GSW","IND","2026-12-16 19:00"),("CLE","ORL","2026-12-16 19:00"),("DAL","BKN","2026-12-16 19:30"),("SAS","TOR","2026-12-16 19:30"),
 ("UTA","CHI","2026-12-16 20:00"),("MIA","MEM","2026-12-16 20:00"),("NYK","NOP","2026-12-16 20:00"),("SAC","OKC","2026-12-16 20:00"),
 ("MIL","HOU","2026-12-16 20:30"),("LAL","MIN","2026-12-16 21:30")]
starts = {}
for a, h, t in WEEK:
    dt = datetime.strptime(t, "%Y-%m-%d %H:%M").replace(tzinfo=ET).astimezone(timezone.utc)
    starts[(a, h)] = starts.get((a, h)) or dt
    games.append(dict(id=gid, date=t[:10], datetime=dt.isoformat().replace("+00:00", "Z"), season=2026, status=dt.isoformat(),
                      status_state="scheduled", postseason=False, postponed=False, home_team=team(h), visitor_team=team(a),
                      home_team_score=0, visitor_team_score=0)); gid += 1
(HERE / "nba_games.json").write_text(json.dumps(games))

# ---------- sample odds in The Odds API format ----------
BOOKS = ["DraftKings", "FanDuel", "BetMGM", "Caesars", "BetRivers"]
def event(sport, a, h, start, home_line, total, ml_a, ml_h):
    names = C.NFL_TEAMS if sport == "nfl" else C.NBA_TEAMS
    an, hn = names[a][0], names[h][0]
    bms = []
    for b in BOOKS:
        mk = []
        if home_line is not None:
            hl = home_line + rng.choice([0, 0, 0, 0.5, -0.5])
            mk.append({"key": "spreads", "last_update": "2026-12-10T21:05:00Z", "outcomes": [
                {"name": hn, "price": rng.choice([-105, -108, -110, -110, -112, -115]), "point": hl},
                {"name": an, "price": rng.choice([-105, -108, -110, -110, -112, -115]), "point": -hl}]})
        if total is not None:
            t = total + rng.choice([0, 0, 0, 0.5, -0.5])
            mk.append({"key": "totals", "last_update": "2026-12-10T21:05:00Z", "outcomes": [
                {"name": "Over", "price": rng.choice([-105, -110, -110, -112]), "point": t},
                {"name": "Under", "price": rng.choice([-105, -110, -110, -112]), "point": t}]})
        if ml_a and ml_h:
            j = rng.choice([-6, -3, 0, 0, 3, 6])
            mk.append({"key": "h2h", "last_update": "2026-12-10T21:05:00Z", "outcomes": [
                {"name": hn, "price": ml_h + (j if ml_h > 0 else -j)}, {"name": an, "price": ml_a + (j if ml_a > 0 else -j)}]})
        bms.append({"key": b.lower(), "title": b, "markets": mk})
    return {"id": f"{a}{h}", "sport_key": C.ODDS_SPORT[sport], "commence_time": start.isoformat().replace("+00:00", "Z"),
            "home_team": hn, "away_team": an, "bookmakers": bms}

import csv
NFL_MKT = {("MIN","NE"):(4.5,40.0,-238,196),("TB","BAL"):(-2.5,43.5,115,-136),("KC","CIN"):(2.5,47.0,-146,123),
 ("HOU","WAS"):(3.0,45.0,-162,136),("ATL","CLE"):(-3.0,35.5,154,-182),("DEN","NYJ"):(2.5,42.5,-154,130),
 ("CHI","MIA"):(15.5,40.5,-1639,948),("IND","PHI"):(-2.5,41.5,118,-140),("NO","CAR"):(-5.5,45.5,203,-247),
 ("TEN","DET"):(-9.5,54.5,403,-524),("LAC","LV"):(-2.5,43.5,131,-155),("NYG","SEA"):(-7.5,40.5,285,-358),
 ("LA","SF"):(-5.5,46.5,216,-264),("BUF","GB"):(2.5,49.5,-143,121),("PIT","JAX"):(-6.5,38.5,243,-305)}
nfl_events = []
for r in csv.DictReader(open(HERE / "nfl_games.csv")):
    k = (r["away_team"], r["home_team"])
    if r["season"] == "2026" and r["week"] == "14" and k in NFL_MKT:
        st = datetime.fromisoformat(f'{r["gameday"]}T{r["gametime"]}').replace(tzinfo=ET).astimezone(timezone.utc)
        nfl_events.append(event("nfl", *k, st, *NFL_MKT[k]))
(HERE / "odds_nfl.json").write_text(json.dumps(nfl_events))
NBA_MKT = {("DET","PHI"):(None,214.5),("OKC","PHX"):(3.5,220.5),("POR","DAL"):(-1.5,None),("DEN","GSW"):(1.5,231.5),
 ("CLE","MIA"):(-1.5,235.5),("IND","WAS"):(None,233.5),("NYK","CHA"):(None,208.5),("UTA","LAL"):(-6.5,None),
 ("HOU","LAC"):(9.5,None),("CHI","ORL"):(-8.5,220.5),("TOR","MIL"):(6.5,226.5),("NOP","BKN"):(-1.5,231.5),("MIN","SAC"):(9.5,215.5)}
nba_events = [event("nba", a, h, starts[(a, h)], hl, tt, None, None) for (a, h), (hl, tt) in NBA_MKT.items()]
(HERE / "odds_nba.json").write_text(json.dumps(nba_events))
print(f"fixtures: {len(nfl_events)} NFL odds events, {len(nba_events)} NBA odds events, {len(games)} NBA games")
