"""Turn sportsbook odds into one consensus line per game, then price every bet against the simulations."""
from datetime import datetime, timezone
from statistics import median
import config as C

def _iso(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))

def _book_lines(ev, home_name, away_name):
    """One row per bookmaker: spread, total and moneyline with prices."""
    rows = []
    for b in ev.get("bookmakers", []):
        r = {"book": b.get("title") or b.get("key")}
        for m in b.get("markets", []):
            oc = m.get("outcomes", [])
            if m["key"] == "spreads":
                for o in oc:
                    if o["name"] == home_name: r["home"], r["home_px"] = float(o["point"]), int(o["price"])
                    elif o["name"] == away_name: r["away_px"] = int(o["price"])
            elif m["key"] == "totals":
                for o in oc:
                    if o["name"] == "Over": r["total"], r["over_px"] = float(o["point"]), int(o["price"])
                    elif o["name"] == "Under": r["under_px"] = int(o["price"])
            elif m["key"] == "h2h":
                for o in oc:
                    if o["name"] == home_name: r["ml_home"] = int(o["price"])
                    elif o["name"] == away_name: r["ml_away"] = int(o["price"])
        rows.append(r)
    return rows

def _better(a, b):       # is price a better for the bettor than price b?
    pa = a if a > 0 else 10000 / -a; pb = b if b > 0 else 10000 / -b
    return pa > pb

def _consensus(rows, line_key, px_keys):
    have = [r for r in rows if line_key in r]
    if not have: return None
    line = round(median(r[line_key] for r in have) * 2) / 2
    at = [r for r in have if r[line_key] == line] or have
    out = {"line": line, "books": len(have)}
    for k in px_keys:
        px = [r[k] for r in at if k in r]
        if not px: continue
        out[k] = int(round(median(px)))
        best = max(at, key=lambda r: (r[k] if r[k] > 0 else 10000 / -r[k]) if k in r else -1e9)
        out[k + "_best"] = [best[k], best["book"]]
    return out

def consensus(sport, events, games):
    """Attach a market dict to each game we simulated. Matching is by teams and start time."""
    if not events: return 0
    found = 0
    for g in games:
        for ev in events:
            a = C.team_from_name(sport, ev["away_team"]); h = C.team_from_name(sport, ev["home_team"])
            if (a, h) != (g["away"], g["home"]): continue
            if abs((_iso(ev["commence_time"]) - _iso(g["start"])).total_seconds()) > 36 * 3600: continue
            rows = _book_lines(ev, ev["home_team"], ev["away_team"])
            sp = _consensus(rows, "home", ["home_px", "away_px"])
            tt = _consensus(rows, "total", ["over_px", "under_px"])
            mlh = [r["ml_home"] for r in rows if "ml_home" in r]; mla = [r["ml_away"] for r in rows if "ml_away" in r]
            if not (sp or tt or mlh): continue
            stamp = max((m.get("last_update", "") for b in ev.get("bookmakers", []) for m in b.get("markets", [])), default="")
            g["mkt"] = dict(
                home=sp["line"] if sp else None, home_px=sp.get("home_px", -110) if sp else None, away_px=sp.get("away_px", -110) if sp else None,
                home_best=sp.get("home_px_best") if sp else None, away_best=sp.get("away_px_best") if sp else None,
                total=tt["line"] if tt else None, over_px=tt.get("over_px", -110) if tt else None, under_px=tt.get("under_px", -110) if tt else None,
                over_best=tt.get("over_px_best") if tt else None, under_best=tt.get("under_px_best") if tt else None,
                ml_home=int(round(median(mlh))) if mlh else None, ml_away=int(round(median(mla))) if mla else None,
                ml_home_best=None, ml_away_best=None,
                books=max(sp["books"] if sp else 0, tt["books"] if tt else 0, len(mlh)),
                src=f"Consensus of {max(sp['books'] if sp else 0, len(mlh))} US sportsbooks", last_update=stamp)
            for side, key in (("ml_home_best", "ml_home"), ("ml_away_best", "ml_away")):
                px = [(r[key], r["book"]) for r in rows if key in r]
                if px:
                    b = px[0]
                    for p in px[1:]:
                        if _better(p[0], b[0]): b = p
                    g["mkt"][side] = [b[0], b[1]]
            found += 1
            break
    return found

# ------------------------------------------------------------ pricing
def _pay(odds): return odds if odds > 0 else 10000 / -odds
def _be(odds): return 100 / (odds + 100) if odds > 0 else -odds / (-odds + 100)

def _from_hist(hist, lo, test):
    w = p = l = 0
    for i, c in enumerate(hist):
        r = test(lo + i)
        if r > 0: w += c
        elif r < 0: l += c
        else: p += c
    t = w + p + l
    return w / t, p / t, l / t

def _bet(label, kind, line, odds, best, w, p, l):
    return dict(label=label, kind=kind, line=line, odds=odds, best=best, win=round(w, 4), push=round(p, 4), loss=round(l, 4),
                ev=round(w * _pay(odds) - l * 100, 2), be=round(_be(odds), 4),
                cover=round(w / (w + l), 4) if w + l else 0)

def _fmt(x):
    if not x: return "PK"
    s = f"{x:g}"
    return ("+" + s) if x > 0 else s

def price(sport, g):
    """Every bet the market offers on this game, with the model's chance and edge."""
    m = g.get("mkt")
    g["edges"] = []; g["gap_spread"] = g["gap_total"] = 0.0; g["news_flag"] = False; g["best"] = None
    if not m: return
    E = []
    hs = m.get("home")
    if hs is not None:
        sgn = lambda x: (x > 0) - (x < 0)
        E.append(_bet(f'{g["home"]} {_fmt(hs)}', "spread", hs, m.get("home_px") or -110, m.get("home_best"),
                      *_from_hist(g["margin_hist"], g["margin_lo"], lambda d: sgn(d + hs))))
        E.append(_bet(f'{g["away"]} {_fmt(-hs)}', "spread", -hs, m.get("away_px") or -110, m.get("away_best"),
                      *_from_hist(g["margin_hist"], g["margin_lo"], lambda d: sgn(-d - hs))))
        g["gap_spread"] = round(abs(g["spread_home"] - hs), 1)
    tot = m.get("total")
    if tot is not None:
        w, p, l = _from_hist(g["total_hist"], g["total_lo"], lambda t: (t > tot) - (t < tot))
        E.append(_bet(f"Over {tot:g}", "total", tot, m.get("over_px") or -110, m.get("over_best"), w, p, l))
        E.append(_bet(f"Under {tot:g}", "total", tot, m.get("under_px") or -110, m.get("under_best"), l, p, w))
        g["gap_total"] = round(abs(g["total"] - tot), 1)
    if m.get("ml_home") and m.get("ml_away"):
        E.append(_bet(f'{g["home"]} ML', "ml", None, m["ml_home"], m.get("ml_home_best"), g["win_home"], g["tie"], g["win_away"]))
        E.append(_bet(f'{g["away"]} ML', "ml", None, m["ml_away"], m.get("ml_away_best"), g["win_away"], g["tie"], g["win_home"]))
    g["edges"] = E
    th = C.NEWS_GAP[sport]
    g["news_flag"] = g["gap_spread"] >= th["spread"] or g["gap_total"] >= th["total"]
    best = max(E, key=lambda e: e["ev"]) if E else None
    g["best"] = best if best and best["ev"] > 0 else None
