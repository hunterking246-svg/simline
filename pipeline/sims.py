"""10,000 full-game Monte Carlo simulations.

NFL: drive by drive (touchdown / field goal / safety / return touchdown / no score), shared game pace,
     small per-game form noise, regular-season overtime (both teams possess, then sudden death, ties allowed).
NBA: possession by possession (0-4 points a trip) in eight 6-minute segments, shooting-night noise for each
     team and the game, a pull back toward the expected margin when a game drifts far from it,
     5-minute overtimes until someone wins.
Both were calibrated so simulated margins spread about as widely as real results do around the closing spread.
"""
import math
import numpy as np
from config import N_SIMS

# ------------------------------------------------------------ helpers
def american(p):
    if p <= 0 or p >= 1: return None
    return round(-100 * p / (1 - p)) if p >= 0.5 else round(100 * (1 - p) / p)

def best_half_line(values, lo, hi):
    best = None
    for L2 in range(int(lo * 2), int(hi * 2) + 1):
        L = L2 / 2
        over = np.mean(values > L); under = np.mean(values < L)
        d = abs(over - under)
        if best is None or d < best[0] - 1e-12:
            best = (d, L, over, under)
    return best[1], best[2], best[3]

def hist(values, lo, hi):
    v = np.clip(values, lo, hi).astype(int) - lo
    return np.bincount(v, minlength=hi - lo + 1).tolist()

def top_scores(a, h, k=5):
    keys = a.astype(np.int64) * 1000 + h.astype(np.int64)
    u, c = np.unique(keys, return_counts=True)
    idx = np.argsort(-c)[:k]
    return [[int(u[i] // 1000), int(u[i] % 1000), int(c[i])] for i in idx]

def summarize(a, h, margin_rng, total_rng, spread_rng, total_search):
    margin = h - a; total = a + h
    pw_h = float(np.mean(margin > 0)); pw_a = float(np.mean(margin < 0)); pt = float(np.mean(margin == 0))
    L, p_hc, p_ac = best_half_line(margin, *spread_rng)
    T, p_o, p_u = best_half_line(total, *total_search)
    fair_h = pw_h / (pw_h + pw_a)
    return dict(
        avg_away=round(float(a.mean()), 1), avg_home=round(float(h.mean()), 1),
        win_home=round(pw_h, 4), win_away=round(pw_a, 4), tie=round(pt, 4),
        ml_home=american(fair_h), ml_away=american(1 - fair_h),
        spread_home=-L, cover_home=round(float(p_hc), 4), cover_away=round(float(p_ac), 4),
        total=T, p_over=round(float(p_o), 4), p_under=round(float(p_u), 4),
        avg_margin=round(float(margin.mean()), 2), sd_margin=round(float(margin.std()), 2),
        avg_total=round(float(total.mean()), 1), sd_total=round(float(total.std()), 2),
        margin_lo=margin_rng[0], margin_hist=hist(margin, *margin_rng),
        total_lo=total_rng[0], total_hist=hist(total, *total_rng),
        top_scores=top_scores(a, h))

# ------------------------------------------------------------ NFL
NFL_HFA, NFL_DRIVES, NFL_FORM_SD = 1.5, 11.0, 0.05
BASE_TD, BASE_FG, P_SAFETY, P_RET_TD, P_XP = 0.215, 0.155, 0.004, 0.012, 0.955

def _scale(target_ep):
    lo, hi = 0.05, 4.0
    for _ in range(60):
        s = (lo + hi) / 2
        ep = min(BASE_TD * s, 0.6) * (6 + P_XP) + min(BASE_FG * math.sqrt(s), 0.35) * 3
        lo, hi = (s, hi) if ep < target_ep else (lo, s)
    return s

def _probs(scale):
    return np.minimum(BASE_TD * scale, 0.6), np.minimum(BASE_FG * np.sqrt(scale), 0.35)

def _drives(rng, n_drives, scale, max_d=16):
    td, fg = _probs(scale)
    u = rng.random((len(scale), max_d))
    mask = np.arange(max_d)[None, :] < n_drives[:, None]
    c1 = td[:, None]; c2 = c1 + fg[:, None]; c3 = c2 + P_SAFETY; c4 = c3 + P_RET_TD
    xp = (rng.random((len(scale), max_d)) < P_XP).astype(int)
    pf = np.where(u < c1, 6 + xp, np.where(u < c2, 3, 0)) * mask
    pa = np.where((u >= c2) & (u < c3), 2, np.where((u >= c3) & (u < c4), 7, 0)) * mask
    return pf.sum(1), pa.sum(1)

def _one_drive(rng, scale):
    td, fg = _probs(np.array([scale])); u = rng.random()
    if u < td[0]: return 7 if rng.random() < P_XP else 6
    if u < td[0] + fg[0]: return 3
    return 0

def nfl_game(exp_away, exp_home, seed):
    rng = np.random.default_rng(seed); n = N_SIMS
    nonoff = P_SAFETY * 2 + P_RET_TD * 7
    s_h = _scale(exp_home / NFL_DRIVES - nonoff); s_a = _scale(exp_away / NFL_DRIVES - nonoff)
    fh = np.exp(rng.normal(0, NFL_FORM_SD, n) - NFL_FORM_SD**2 / 2)
    fa = np.exp(rng.normal(0, NFL_FORM_SD, n) - NFL_FORM_SD**2 / 2)
    base = np.clip(np.rint(rng.normal(NFL_DRIVES - 0.25, 0.9, n)), 8, 15).astype(int)
    first = rng.random(n) < 0.5; extra = rng.random(n) < 0.5
    hf, ha = _drives(rng, base + (extra & first), s_h * fh)
    af, aa = _drives(rng, base + (extra & ~first), s_a * fa)
    h = hf + aa; a = af + ha
    ot = np.zeros(n, bool)
    for i in np.where(h == a)[0]:
        ot[i] = True
        order = [("h", s_h * fh[i]), ("a", s_a * fa[i])]
        if rng.random() < 0.5: order.reverse()
        sc = {"h": 0, "a": 0}
        for side, s in order: sc[side] += _one_drive(rng, s)
        k = 0
        while sc["h"] == sc["a"] and k < 2:
            side, s = order[k % 2]; sc[side] += _one_drive(rng, s); k += 1
        h[i] += sc["h"]; a[i] += sc["a"]
    out = summarize(a, h, (-50, 50), (0, 100), (-30, 30), (20, 70))
    out.update(ot_rate=round(float(ot.mean()), 4),
               key3=[round(float(np.mean((h - a) == s)), 4) for s in (-7, -3, 3, 7)])
    return out

# ------------------------------------------------------------ NBA
NBA_HCA, NBA_FORM_SD, NBA_SHARED_SD, NBA_PACE_SD = 2.2, 0.025, 0.025, 2.5
NBA_SEGMENTS, NBA_FLOW = 8, 0.0035
NBA_BASE = np.array([0.47, 0.045, 0.36, 0.12, 0.005]); PTS = np.arange(5)
_tilt_cache = {}

def _tilt(target):
    key = round(float(target), 3)
    if key in _tilt_cache: return _tilt_cache[key]
    lo, hi = -3.0, 3.0
    for _ in range(60):
        lam = (lo + hi) / 2
        p = NBA_BASE * np.exp(lam * PTS); p /= p.sum()
        lo, hi = (lam, hi) if (p * PTS).sum() < key else (lo, lam)
    _tilt_cache[key] = p
    return p

def _points(rng, poss, ppp):
    out = np.zeros(len(ppp), int); keys = np.round(ppp, 3)
    for kv in np.unique(keys):
        idx = np.where(keys == kv)[0]
        out[idx] = rng.multinomial(poss[idx], _tilt(kv)) @ PTS
    return out

def nba_game(exp_away, exp_home, pace, seed):
    rng = np.random.default_rng(seed); n = N_SIMS
    ppp_h, ppp_a = exp_home / pace, exp_away / pace
    poss = np.clip(np.rint(rng.normal(pace, NBA_PACE_SD, n)), 80, 120).astype(int)
    shared = rng.normal(0, NBA_SHARED_SD, n)
    fh = ppp_h + shared + rng.normal(0, NBA_FORM_SD, n)
    fa = ppp_a + shared + rng.normal(0, NBA_FORM_SD, n)
    h = np.zeros(n, int); a = np.zeros(n, int); cum = np.zeros(n)
    seg = np.diff(np.rint(np.linspace(0, 1, NBA_SEGMENTS + 1)[None, :] * poss[:, None]).astype(int), axis=1)
    for s in range(NBA_SEGMENTS):
        drift = (h - a) - (ppp_h - ppp_a) * cum
        h += _points(rng, seg[:, s], fh - NBA_FLOW * drift)
        a += _points(rng, seg[:, s], fa + NBA_FLOW * drift)
        cum += seg[:, s]
    ot = np.zeros(n, int); tied = np.where(h == a)[0]
    while len(tied):
        ot[tied] += 1
        op = np.maximum(1, np.rint(poss[tied] * 5 / 48)).astype(int)
        h[tied] += _points(rng, op, fh[tied]); a[tied] += _points(rng, op, fa[tied])
        tied = tied[h[tied] == a[tied]]
    out = summarize(a, h, (-50, 50), (150, 320), (-30, 30), (180, 290))
    out.update(ot_rate=round(float((ot > 0).mean()), 4), pace=round(pace, 1))
    return out
