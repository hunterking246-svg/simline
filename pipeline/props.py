"""NFL player props: parameters for the site's 10,000-game player simulations.

Each player's season per-game averages are scaled to this game: by how many points his team is expected to
score here compared with its season average (from the game simulation), and by game script (favorites run
more, underdogs throw more). Touchdown rates are pulled toward a position average because they are noisy.

The site plays each game 10,000 times in the browser with these parameters. Every player on a team shares
that team's "game" draw, so a big day for the offense lifts the quarterback and his receivers together.
That is why a same-game parlay's chance comes out higher than multiplying the legs would suggest.

Market loadings: (team scoring, passing game). Spread of outcomes: lognormal sigma for yards, extra
variation for counts (receptions, touchdowns), which are drawn from a Poisson.
"""
import math

LOAD = {  # (team scoring, passing game)
    "pass_yds": (0.45, 0.65), "pass_td": (0.55, 0.35), "rush_yds": (0.35, -0.15),
    "rec_yds": (0.25, 0.45), "receptions": (0.15, 0.35), "td": (0.55, 0.0)}
SPREAD = {"pass_yds": 0.30, "rush_yds": 0.50, "rec_yds": 0.62, "rec_yds_rb": 0.75,
          "receptions": 0.25, "pass_td": 0.30, "td": 0.35}
TD_PRIOR = {"QB": 0.15, "RB": 0.42, "WR": 0.33, "TE": 0.28}       # touchdowns a game, by position
LABEL = {"pass_yds": "Passing yards", "pass_td": "Passing TDs", "rush_yds": "Rushing yards",
         "rec_yds": "Receiving yards", "receptions": "Receptions", "td": "Anytime TD"}

def _ladder(kind, mean):
    if kind == "pass_yds":
        base = [150, 175, 200, 225, 250, 275, 300, 325, 350]
        return [t for t in base if mean - 60 <= t <= mean + 80][:6]
    if kind == "rush_yds":
        base = [10, 20, 30, 40, 50, 60, 70, 80, 100, 125, 150]
        return [t for t in base if mean * 0.35 <= t <= mean * 2.0][:6] or [max(10, round(mean / 10) * 10)]
    if kind == "rec_yds":
        base = [20, 30, 40, 50, 60, 70, 80, 100, 125, 150]
        return [t for t in base if mean * 0.4 <= t <= mean * 2.0][:6] or [max(20, round(mean / 10) * 10)]
    if kind == "receptions":
        return [t for t in range(1, 13) if mean - 2.5 <= t <= mean + 3][:6]
    if kind == "pass_td":
        return [1, 2, 3]
    return [1, 2]                                                   # anytime TD, 2+ TDs

def _market(kind, mean, pos):
    sd = SPREAD["rec_yds_rb" if kind == "rec_yds" and pos == "RB" else kind]
    aT, aP = LOAD[kind]
    return dict(k=kind, label=LABEL[kind], dist="ln" if kind.endswith("_yds") else "pois",
                mean=round(mean, 2), sd=sd, aT=aT, aP=aP, ladder=_ladder(kind, mean))

def game_props(g, teams, players, team_games):
    """g: a simulated game (away, home, exp_away, exp_home). players: list of dicts for both teams with
    name, team, pos, g (games), gs (starts), and season totals pass_att/pass_yds/pass_td, rush_att/rush_yds/
    rush_td, tgt/rec/rec_yds/rec_td, optional active (played the team's last game), flag."""
    out = []
    for side in ("away", "home"):
        tm = g[side]; opp = g["home" if side == "away" else "away"]
        exp_pts = g["exp_" + side]; ppg = teams[tm]["ppg"] or 21.0
        f = min(1.35, max(0.7, (exp_pts / ppg) ** 0.7))           # scoring environment vs season
        margin = exp_pts - g["exp_" + ("home" if side == "away" else "away")]
        pass_f = min(1.15, max(0.85, 1 - 0.008 * margin))          # trailing teams throw more
        rush_f = min(1.2, max(0.8, 1 + 0.012 * margin))
        td_f = min(1.5, max(0.6, exp_pts / ppg))
        tg = team_games.get(tm, 0)
        roster = [p for p in players if p["team"] == tm and p.get("active", True)]

        # quarterbacks: whoever started one of the team's last two games, flagged when the job has been shared
        qbs = sorted([p for p in roster if p["pos"] == "QB" and p.get("gs", 0) >= 1 and p.get("qb_recent", p.get("gs", 0) >= 3)],
                     key=lambda p: -p.get("gs", 0))
        shared = len(qbs) > 1
        rbs = sorted([p for p in roster if p["pos"] == "RB" and p["g"] >= 3], key=lambda p: -p.get("rush_att", 0) / p["g"])[:2]
        rcv = sorted([p for p in roster if p["pos"] in ("WR", "TE", "RB") and p["g"] >= 3 and p.get("rec", 0) > 0],
                     key=lambda p: -p.get("tgt", 0) / p["g"])[:4]
        chosen, seen = [], set()
        for p in qbs + rbs + rcv:
            if p["name"] in seen: continue
            seen.add(p["name"]); chosen.append(p)

        for p in chosen:
            gp = p["g"]; gs = p.get("gs") or gp
            per_qb = gs if p["pos"] == "QB" else gp
            mk = []
            if p["pos"] == "QB":
                mk.append(_market("pass_yds", p["pass_yds"] / per_qb * f * pass_f, "QB"))
                mk.append(_market("pass_td", p["pass_td"] / per_qb * td_f, "QB"))
                if p.get("rush_att", 0) / per_qb >= 3:
                    mk.append(_market("rush_yds", p["rush_yds"] / per_qb * f * rush_f, "QB"))
            else:
                if p.get("rush_att", 0) / gp >= 4:
                    mk.append(_market("rush_yds", p["rush_yds"] / gp * f * rush_f, p["pos"]))
                if p.get("rec", 0) / gp >= 1.5:
                    mk.append(_market("receptions", p["rec"] / gp * (f ** 0.5) * pass_f, p["pos"]))
                if p.get("rec_yds", 0) / gp >= 12:
                    mk.append(_market("rec_yds", p["rec_yds"] / gp * f * pass_f, p["pos"]))
            tds = p.get("rush_td", 0) + (p.get("rec_td", 0) if p["pos"] != "QB" else 0)
            k = gp / (gp + 4)
            lam = (k * tds / per_qb + (1 - k) * TD_PRIOR.get(p["pos"], 0.3)) * td_f
            if lam >= 0.08:
                mk.append(_market("td", lam, p["pos"]))
            if not mk: continue
            flags = []
            if p["pos"] == "QB" and shared:
                flags.append("Starts shared this season: confirm the starter")
            if p.get("flag"): flags.append(p["flag"])
            if p["pos"] == "QB" and gs < 4:
                flags.append(f"Only {gs} start{'s' if gs > 1 else ''} this season: small sample")
            if p.get("traded"):
                flags.append("Joined the team mid-season")
            elif tg - gp >= 2:
                flags.append(f"Missed {tg - gp} games this season")
            out.append(dict(name=p["name"], team=tm, opp=opp, pos=p["pos"], side=side, g=gp, flags=flags, mk=mk))
    return out

def from_weeks(rows, schedule):
    """Season lines for each player with his current team, from nflverse weekly rows.
    schedule: this season's games with final scores, to know each team's last two games."""
    played = {}
    for g in schedule:
        if g["away_score"] is None: continue
        for t in (g["away"], g["home"]): played.setdefault(t, []).append(g["week"])
    recent = {t: sorted(w)[-2:] for t, w in played.items()}
    last_team = {}
    for r in sorted(rows, key=lambda r: r["week"]): last_team[r["id"]] = r["team"]
    agg = {}
    for r in rows:
        if r["team"] != last_team[r["id"]]: continue
        pos = {"FB": "RB", "HB": "RB"}.get(r["pos"], r["pos"])
        if pos not in ("QB", "RB", "WR", "TE"): continue
        p = agg.setdefault(r["id"], dict(name=r["name"], team=r["team"], pos=pos, g=0, gs=0, weeks=set(),
                                         **{k: 0.0 for k in ("pass_att", "pass_yds", "pass_td", "rush_att", "rush_yds",
                                                            "rush_td", "tgt", "rec", "rec_yds", "rec_td")}))
        p["g"] += 1; p["weeks"].add(r["week"])
        if r["pass_att"] >= 10: p["gs"] += 1
        for k in ("pass_att", "pass_yds", "pass_td", "rush_att", "rush_yds", "rush_td", "tgt", "rec", "rec_yds", "rec_td"):
            p[k] += r[k]
    teams_of = {}
    for r in rows: teams_of.setdefault(r["id"], set()).add(r["team"])
    out = []
    for pid, p in agg.items():
        rw = recent.get(p["team"], [])
        if not rw or not (p["weeks"] & set(rw)):
            continue                                   # hasn't played in either of the team's last two games
        if rw[-1] not in p["weeks"]:
            p["flag"] = "Sat out the last game: check status"
        if p["pos"] == "QB":
            p["qb_recent"] = any(r["week"] in rw and r["pass_att"] >= 10 for r in rows if r["id"] == pid and r["team"] == p["team"])
        if len(teams_of[pid]) > 1:
            p["traded"] = True
        del p["weeks"]; out.append(p)
    return out

def attach(model_nfl, players):
    """Add props to every game of the week. team games come from the ratings table."""
    team_games = {t: v["g"] for t, v in model_nfl["teams"].items()}
    for g in model_nfl["games"]:
        g["props"] = game_props(g, model_nfl["teams"], players, team_games)
    return sum(len(g["props"]) for g in model_nfl["games"])
