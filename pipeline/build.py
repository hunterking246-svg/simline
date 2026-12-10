"""SimLine pipeline.

    python pipeline/build.py --mode full     # results -> ratings -> 10,000 sims per game -> odds -> site
    python pipeline/build.py --mode hourly   # odds -> edges -> site, reusing today's simulations

Writes data/model.json (ratings + simulations), data/seen.json (first line we saw for each game),
data/history/<date>.json (what was published), site/data.json and site/index.html.
"""
import argparse, hashlib, json, sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import numpy as np
import config as C, fetch, ratings, sims, markets

ET = ZoneInfo(C.TZ)
NBA_LG_PACE = 98.0
NFL_RIDGE, NBA_RIDGE = 6.0, 10.0

def seed(gid): return int(hashlib.md5(gid.encode()).hexdigest()[:8], 16)
def now_utc(): return datetime.now(timezone.utc)
def label(dt): return dt.astimezone(ET).strftime("%a %b %-d · %-I:%M %p")
def load(p, default):
    try: return json.loads(p.read_text())
    except Exception: return default
def save(p, obj):
    p.parent.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(obj, separators=(",", ":")))

def ranks(d, key, reverse=True):
    order = sorted(d, key=lambda t: d[t][key], reverse=reverse)
    return {t: i + 1 for i, t in enumerate(order)}

# ------------------------------------------------------------ full rebuild
def build_nfl(now):
    games = fetch.nfl_games()
    RAW["nfl"] = games
    mu, R = ratings.solve(games, C.NFL_TEAMS.keys(), sims.NFL_HFA, NFL_RIDGE)
    upcoming = []
    for g in games:
        if g["away_score"] is not None: continue
        start = datetime.fromisoformat(f'{g["date"]}T{g["time"] or "13:00"}').replace(tzinfo=ET)
        if start <= now or start > now + timedelta(days=C.NFL_DAYS_AHEAD): continue
        g["start"] = start.astimezone(timezone.utc).isoformat()
        upcoming.append(g)
    if upcoming:
        wk = min(g["week"] for g in upcoming)
        upcoming = [g for g in upcoming if g["week"] == wk]
    teams = {}
    for t, r in R.items():
        teams[t] = dict(name=C.NFL_TEAMS[t][0], rec=f'{r["w"]}-{r["l"]}' + (f'-{r["t"]}' if r["t"] else ""), g=r["g"],
                        ppg=round(r["pf"] / max(r["g"], 1), 1), papg=round(r["pa"] / max(r["g"], 1), 1),
                        sos=round(r["sos"], 2), off_adj=round(r["off"], 2), def_adj=round(r["dfn"], 2),
                        srs=round(r["net"], 2), k=round(r["k"], 3))
    for key, rk, rev in (("off_adj", "rk_off", True), ("def_adj", "rk_def", False), ("srs", "rk_srs", True)):
        for t, v in ranks(teams, key, rev).items(): teams[t][rk] = v
    out = []
    for g in sorted(upcoming, key=lambda g: g["start"]):
        A, H = R[g["away"]], R[g["home"]]
        e = 0 if g["neutral"] else sims.NFL_HFA / 2
        exp_h = mu + H["off"] + A["dfn"] + e; exp_a = mu + A["off"] + H["dfn"] - e
        s = sims.nfl_game(exp_a, exp_h, seed(g["id"]))
        start = datetime.fromisoformat(g["start"])
        tv = {"Thursday": "TNF", "Monday": "MNF"}.get(g["weekday"], "")
        if g["weekday"] == "Sunday" and (g["time"] or "") >= "20:00": tv = "SNF"
        rec = dict(id=g["id"], away=g["away"], home=g["home"], start=g["start"], when=label(start), tv=tv, note="",
                   neutral=g["neutral"], exp_home=round(exp_h, 2), exp_away=round(exp_a, 2),
                   fallback_mkt=dict(home=g["mkt_home"], total=g["mkt_total"], ml_home=g["ml_home"], ml_away=g["ml_away"]))
        rec.update(s); out.append(rec)
    wk = f'Week {upcoming[0]["week"]}' if upcoming else "Off week"
    L = dict(week=wk, lg_ppg=round(mu, 2), hfa=sims.NFL_HFA, drives=sims.NFL_DRIVES, teams=teams, games=out)
    if out:
        try:                                   # player props must never stop the game lines from updating
            import props
            n = props.attach(L, props.from_weeks(fetch.nfl_player_weeks(), games))
            print(f"[simline] nfl props: {n} players", flush=True)
        except Exception as e:
            print(f"[simline] nfl props skipped ({e})", flush=True)
    return L

RAW = {}          # this run's full schedules with final scores, used to grade posted picks

def build_nba(now):
    games = fetch.nba_games()
    RAW["nba"] = games
    if not any(g["done"] for g in games):
        return dict(week="Add NBA key", lg_ortg=114.0, lg_pace=NBA_LG_PACE, hca=sims.NBA_HCA, teams={}, games=[])
    mu, R = ratings.solve(games, C.NBA_TEAMS.keys(), sims.NBA_HCA, NBA_RIDGE)
    done = [g for g in games if g["done"]]
    lg_tot = np.mean([g["home_score"] + g["away_score"] for g in done])
    lg_ortg = mu * 100 / NBA_LG_PACE
    teams = {}
    for t, r in R.items():
        gp = max(r["g"], 1)
        pace = NBA_LG_PACE * ((r["pf"] + r["pa"]) / gp) / lg_tot if r["g"] else NBA_LG_PACE
        teams[t] = dict(name=C.NBA_TEAMS[t][0], rec=f'{r["w"]}-{r["l"]}', g=r["g"],
                        ortg=round(r["pf"] / gp * 100 / pace, 1), drtg=round(r["pa"] / gp * 100 / pace, 1), pace=round(pace, 1),
                        sos=round(r["sos"], 2), srs=round(r["net"], 2), k=round(r["k"], 3),
                        o_adj=round(lg_ortg + r["off"] * 100 / NBA_LG_PACE, 1), d_adj=round(lg_ortg + r["dfn"] * 100 / NBA_LG_PACE, 1))
    for key, rk, rev in (("o_adj", "rk_o", True), ("d_adj", "rk_d", False), ("srs", "rk_srs", True)):
        for t, v in ranks(teams, key, rev).items(): teams[t][rk] = v
    out = []
    for g in games:
        if g["done"] or not g.get("datetime"): continue
        start = datetime.fromisoformat(g["datetime"].replace("Z", "+00:00"))
        if start <= now or start > now + timedelta(days=C.NBA_DAYS_AHEAD): continue
        A, H = R[g["away"]], R[g["home"]]
        e = 0 if g["neutral"] else sims.NBA_HCA / 2
        exp_h = mu + H["off"] + A["dfn"] + e; exp_a = mu + A["off"] + H["dfn"] - e
        pace = teams[g["away"]]["pace"] * teams[g["home"]]["pace"] / NBA_LG_PACE
        s = sims.nba_game(exp_a, exp_h, pace, seed(g["id"]))
        rec = dict(id=g["id"], away=g["away"], home=g["home"], start=start.isoformat(), when=label(start), tv="", note="",
                   neutral=g["neutral"], exp_home=round(exp_h, 1), exp_away=round(exp_a, 1))
        rec.update(s); out.append(rec)
    out.sort(key=lambda r: r["start"])
    if out:
        d0 = datetime.fromisoformat(out[0]["start"]).astimezone(ET); d1 = datetime.fromisoformat(out[-1]["start"]).astimezone(ET)
        wk = d0.strftime("%b %-d") + ("–" + (d1.strftime("%-d") if d1.month == d0.month else d1.strftime("%b %-d")) if d1.date() != d0.date() else "")
    else:
        wk = "No games"
    return dict(week=wk, lg_ortg=round(lg_ortg, 1), lg_pace=NBA_LG_PACE, hca=sims.NBA_HCA, teams=teams, games=out)

# ------------------------------------------------------------ hourly: markets + site
def publish(model, now, log):
    seen = load(C.DATA / "seen.json", {})
    data = {"generated": now.isoformat(), "sims": C.N_SIMS, "picks": []}
    notes = []
    for sport in ("nfl", "nba"):
        L = json.loads(json.dumps(model[sport]))           # copy
        L["games"] = [g for g in L["games"] if datetime.fromisoformat(g["start"]) > now]   # drop started games
        try:
            events, hdr = fetch.odds(sport) if L["games"] else (None, {})
        except Exception as e:                         # bad key or used-up credits: keep the site updating
            log(f"{sport}: odds unavailable ({e}); using fallback lines"); events, hdr = None, {}
        n = markets.consensus(sport, events, L["games"]) if events else 0
        if events is not None:
            log(f"{sport}: odds for {n}/{len(L['games'])} games, credits left {hdr.get('x-requests-remaining', hdr.get('X-Requests-Remaining', '?'))}")
        if sport == "nfl":                                # free fallback: nflverse's posted line
            for g in L["games"]:
                fb = g.pop("fallback_mkt", None)
                if not g.get("mkt") and fb and fb.get("home") is not None:
                    g["mkt"] = dict(home=fb["home"], total=fb["total"], ml_home=fb["ml_home"], ml_away=fb["ml_away"],
                                    home_px=-110, away_px=-110, over_px=-110, under_px=-110, books=None,
                                    src="nflverse posted line")
        for i, g in enumerate(L["games"]):
            m = g.get("mkt")
            if m:
                s = seen.setdefault(g["id"], {"home": m.get("home"), "total": m.get("total"), "at": now.isoformat()})
                m["open_home"], m["open_total"] = s.get("home"), s.get("total")
                m["src"] = m.get("src", "") + f' · {label(now)} ET'
            markets.price(sport, g)
            if g["best"]:
                data["picks"].append(dict(sport=sport, i=i, away=g["away"], home=g["home"], when=g["when"], news=g["news_flag"], **g["best"]))
        data[sport] = L
        priced = sum(1 for g in L["games"] if g.get("mkt"))
        notes.append(f"{sport.upper()}: {priced} of {len(L['games'])} games have market lines")
    data["picks"].sort(key=lambda p: -p["ev"])
    data["updated"] = now.isoformat(); data["updated_label"] = label(now) + " ET"
    data["market_note"] = ("Market lines are the median of US sportsbooks via The Odds API, refreshed hourly; "
                           "edges use the median price, and the best available price is listed beside it. " + "; ".join(notes) + ".")
    if any(g.get("props") for g in data["nfl"]["games"]):
        data["props_note"] = ("Player stats: nflverse weekly stats through the last completed week. Projections assume each player "
                              "plays his usual role; check injury reports and starting lineups before betting.")
    data["sources"] = ("Results and schedules: nflverse (NFL) and balldontlie (NBA). Sportsbook lines: The Odds API. "
                       f"Ratings and simulations rebuilt {model.get('built_label', '')}; lines refreshed {data['updated_label']}.")
    save(C.DATA / "seen.json", {k: v for k, v in seen.items() if v.get("at", "") > (now - timedelta(days=21)).isoformat()})
    save(C.SITE / "data.json", data)
    tpl = (C.SITE / "template.html").read_text()
    (C.SITE / "index.html").write_text(tpl.replace("__DATA__", json.dumps(data, separators=(",", ":"))))
    return data

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--mode", choices=["full", "hourly"], default="hourly")
    ap.add_argument("--now", help="pretend it is this time (ISO), for testing")
    a = ap.parse_args()
    now = datetime.fromisoformat(a.now) if a.now else now_utc()
    log = lambda m: print(f"[simline] {m}", flush=True)
    model = load(C.DATA / "model.json", None)
    if a.mode == "full" or model is None:
        log("full rebuild: results, ratings, simulations")
        model = {"built": now.isoformat(), "built_label": label(now) + " ET", "nfl": build_nfl(now), "nba": build_nba(now)}
        save(C.DATA / "model.json", model)
        log(f"nfl {model['nfl']['week']}: {len(model['nfl']['games'])} games · nba {model['nba']['week']}: {len(model['nba']['games'])} games")
    data = publish(model, now, log)
    day = now.astimezone(ET).strftime("%Y-%m-%d")
    hist = load(C.DATA / "history" / f"{day}.json", {})
    for sport in ("nfl", "nba"):
        for g in data[sport]["games"]:
            hist.setdefault(g["id"], dict(sport=sport, away=g["away"], home=g["home"], start=g["start"],
                                          model_spread=g["spread_home"], model_total=g["total"], win_home=g["win_home"]))
            if g.get("mkt"):
                hist[g["id"]]["last_market"] = dict(home=g["mkt"].get("home"), total=g["mkt"].get("total"), at=now.isoformat(),
                                                    best=g["best"]["label"] if g.get("best") else None)
    save(C.DATA / "history" / f"{day}.json", hist)
    log(f"published: {len(data['picks'])} positive-edge bets, {sum(1 for p in data['picks'] if not p['news'])} without news flags")
    try:
        import discord_post
        discord_post.run(a.mode if model.get("built") != now.isoformat() else "full", data, now, RAW, log)
    except Exception as e:                      # Discord trouble must never stop the site update
        log(f"discord: skipped ({e})")

if __name__ == "__main__":
    sys.path.insert(0, str(C.ROOT / "pipeline"))
    main()
