"""Opponent-adjusted offense and defense ratings from game scores.

Each finished game gives two equations:
    home points = league average + home offense + away defense + half the home edge
    away points = league average + away offense + home defense - half the home edge
Solved by ridge regression. The ridge penalty pulls every rating toward league average
by about G / (G + penalty) for a team with G games, which keeps early-season numbers honest.
"""
import numpy as np

def solve(games, teams, hfa, ridge):
    teams = sorted(teams)
    ix = {t: i for i, t in enumerate(teams)}
    n = len(teams)
    done = [g for g in games if g.get("home_score") is not None and g.get("away_score") is not None]
    if not done:
        raise SystemExit("no finished games to rate")
    mu = sum(g["home_score"] + g["away_score"] for g in done) / (2 * len(done))
    X = np.zeros((2 * len(done), 2 * n)); y = np.zeros(2 * len(done))
    for k, g in enumerate(done):
        h, a = ix[g["home"]], ix[g["away"]]
        e = 0 if g.get("neutral") else hfa / 2
        X[2*k, h] = 1; X[2*k, n + a] = 1; y[2*k] = g["home_score"] - mu - e
        X[2*k+1, a] = 1; X[2*k+1, n + h] = 1; y[2*k+1] = g["away_score"] - mu + e
    beta = np.linalg.solve(X.T @ X + ridge * np.eye(2 * n), X.T @ y)
    off, dfn = beta[:n], beta[n:]

    rec = {t: dict(w=0, l=0, t=0, g=0, pf=0, pa=0, opps=[]) for t in teams}
    for g in done:
        for me, op, pf, pa in ((g["home"], g["away"], g["home_score"], g["away_score"]),
                               (g["away"], g["home"], g["away_score"], g["home_score"])):
            r = rec[me]; r["g"] += 1; r["pf"] += pf; r["pa"] += pa; r["opps"].append(op)
            r["w" if pf > pa else "l" if pf < pa else "t"] += 1
    net = {t: off[ix[t]] - dfn[ix[t]] for t in teams}
    out = {}
    for t in teams:
        r = rec[t]; g = max(r["g"], 1)
        out[t] = dict(off=float(off[ix[t]]), dfn=float(dfn[ix[t]]), net=float(net[t]),
                      g=r["g"], w=r["w"], l=r["l"], t=r["t"], pf=r["pf"], pa=r["pa"],
                      sos=float(np.mean([net[o] for o in r["opps"]])) if r["opps"] else 0.0,
                      k=r["g"] / (r["g"] + ridge))
    return mu, out
