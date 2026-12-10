"""Download results, schedules and sportsbook odds.

Every fetcher can read from a folder of saved responses instead of the network
(set SIMLINE_FIXTURES), which is how the tests run offline.
"""
import csv, io, json, time, urllib.parse, urllib.request
from pathlib import Path
import config as C

UA = {"User-Agent": "SimLine/1.0 (+github actions)"}

def _get(url, headers=None, retries=3):
    req = urllib.request.Request(url, headers={**UA, **(headers or {})})
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read(), dict(r.headers)
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < retries - 1:
                time.sleep(15 * (attempt + 1)); continue
            raise
        except urllib.error.URLError:
            if attempt < retries - 1:
                time.sleep(5 * (attempt + 1)); continue
            raise

def _fixture(name):
    p = Path(C.FIXTURES) / name
    return p.read_bytes() if C.FIXTURES and p.exists() else None

# ---------------------------------------------------------------- NFL (nflverse, free and open)
def nfl_games():
    """All games of the season: schedule, finished scores and nflverse's market line."""
    raw = _fixture("nfl_games.csv") or _get(C.NFLVERSE_GAMES_URL)[0]
    rows = csv.DictReader(io.StringIO(raw.decode("utf-8")))
    out = []
    for r in rows:
        if r["season"] != str(C.NFL_SEASON) or r["game_type"] != "REG":
            continue
        done = r["away_score"] != "" and r["home_score"] != ""
        out.append(dict(
            id=r["game_id"], week=int(r["week"]), date=r["gameday"], time=r["gametime"], weekday=r["weekday"],
            away=r["away_team"], home=r["home_team"], neutral=(r["location"] == "Neutral"),
            away_score=int(r["away_score"]) if done else None, home_score=int(r["home_score"]) if done else None,
            # nflverse spread_line is the home team's expected margin, so the home bet line is its negative
            mkt_home=-float(r["spread_line"]) if r.get("spread_line") else None,
            mkt_total=float(r["total_line"]) if r.get("total_line") else None,
            ml_home=int(float(r["home_moneyline"])) if r.get("home_moneyline") else None,
            ml_away=int(float(r["away_moneyline"])) if r.get("away_moneyline") else None,
        ))
    return out

def nfl_player_weeks():
    """This season's regular-season stat line for every player, every week (nflverse stats_player release)."""
    raw = _fixture("nfl_player_weeks.csv") or _get(C.NFLVERSE_PLAYER_WEEKS_URL.format(season=C.NFL_SEASON))[0]
    out = []
    for r in csv.DictReader(io.StringIO(raw.decode("utf-8"))):
        if r.get("season_type", "REG") != "REG" or str(r.get("season", C.NFL_SEASON)) != str(C.NFL_SEASON):
            continue
        n = lambda k: float(r[k]) if r.get(k) not in (None, "", "NA") else 0.0
        out.append(dict(id=r["player_id"], name=r.get("player_display_name") or r["player_name"], pos=r.get("position") or "",
                        team=r["team"], week=int(r["week"]),
                        pass_att=n("attempts"), pass_yds=n("passing_yards"), pass_td=n("passing_tds"),
                        rush_att=n("carries"), rush_yds=n("rushing_yards"), rush_td=n("rushing_tds"),
                        tgt=n("targets"), rec=n("receptions"), rec_yds=n("receiving_yards"), rec_td=n("receiving_tds")))
    return out

# ---------------------------------------------------------------- NBA (balldontlie, free tier: 5 requests/minute)
def nba_games():
    raw = _fixture("nba_games.json")
    if raw:
        data = json.loads(raw)
    else:
        if not C.BALLDONTLIE_API_KEY:
            print("[simline] no BALLDONTLIE_API_KEY: skipping NBA", flush=True)
            return []
        data, cursor = [], None
        try:
          while True:
              q = {"seasons[]": C.NBA_SEASON, "per_page": 100}
              if cursor: q["cursor"] = cursor
              body, _ = _get(C.BALLDONTLIE_URL + "?" + urllib.parse.urlencode(q), {"Authorization": C.BALLDONTLIE_API_KEY})
              page = json.loads(body)
              data += page["data"]
              cursor = page.get("meta", {}).get("next_cursor")
              if not cursor: break
              time.sleep(12.5)          # stay under 5 requests a minute
        except Exception as e:
            print(f"[simline] NBA data unavailable ({e}): skipping NBA", flush=True)
            return []
    out = []
    for g in data:
        if g.get("postseason") or g.get("postponed"):
            continue
        state = g.get("status_state") or ("final" if str(g.get("status", "")).lower().startswith("final") else "scheduled")
        a, h = g["visitor_team"]["abbreviation"], g["home_team"]["abbreviation"]
        if a not in C.NBA_TEAMS or h not in C.NBA_TEAMS:
            continue
        out.append(dict(
            id=f'nba-{g["id"]}', date=g["date"][:10], datetime=g.get("datetime"), away=a, home=h,
            done=(state == "final"), away_score=g.get("visitor_team_score"), home_score=g.get("home_team_score"),
            neutral=False,
        ))
    return out

# ---------------------------------------------------------------- odds (The Odds API)
def odds(sport):
    """Raw events with bookmaker markets, or None if no key is set. Costs 3 credits a call."""
    raw = _fixture(f"odds_{sport}.json")
    if raw:
        return json.loads(raw), {"x-requests-remaining": "fixture"}
    if not C.ODDS_API_KEY:
        return None, {}
    q = urllib.parse.urlencode({"apiKey": C.ODDS_API_KEY, "regions": C.ODDS_REGIONS, "markets": C.ODDS_MARKETS,
                                "oddsFormat": "american", "dateFormat": "iso"})
    body, headers = _get(C.ODDS_API_URL.format(sport=C.ODDS_SPORT[sport]) + "?" + q)
    return json.loads(body), headers
