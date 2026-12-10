"""Post SimLine to Discord through channel webhooks (no bot account or Discord login needed).

Secrets (GitHub → Settings → Secrets and variables → Actions):
    DISCORD_WEBHOOK_PAID   webhook link of the paid channel (value plays, line-move alerts, card, results)
    DISCORD_WEBHOOK_FREE   optional: webhook link of the free channel (free pick of the day, results)
Optional:
    SITE_URL               link to the site, added to every post (the workflow fills it in)
    DISCORD_MIN_EDGE       smallest edge, in percentage points, worth posting (default 2.0)
    DISCORD_DRY_RUN        a file path: write the messages there instead of sending them (for testing)

What gets posted:
    every run   new value plays (paid), and an alert when a posted play's edge disappears (paid)
    full run    today's card (paid), free pick of the day (free), graded results + season record (both)
"""
import json, os, time, urllib.request, urllib.error
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import config as C

ET = ZoneInfo(C.TZ)
PAID = os.environ.get("DISCORD_WEBHOOK_PAID", "").strip()
FREE = os.environ.get("DISCORD_WEBHOOK_FREE", "").strip()
SITE = os.environ.get("SITE_URL", "").strip()
MIN_EDGE = float(os.environ.get("DISCORD_MIN_EDGE", "2.0") or 2.0)
DRY = os.environ.get("DISCORD_DRY_RUN", "").strip()
if DRY:
    PAID = PAID or "dry://paid"; FREE = FREE or "dry://free"
STATE = C.DATA / "discord.json"
LIME = 0xD4F25A; CORAL = 0xFF6F59; GREEN = 0x2E7D4F; GREY = 0x5F7D70
FOOT = {"text": "SimLine · 10,000 simulations per game · 21+ · Not betting advice · Help: 1-877-8-HOPENY"}

TEAM_HEX = {
 "nfl": {"ARI":"97233F","ATL":"A71930","BAL":"4B3BA6","BUF":"1A55C2","CAR":"0085CA","CHI":"C83803","CIN":"FB4F14","CLE":"FF3C00","DAL":"1F5FBF","DEN":"FB4F14","DET":"0076B6","GB":"2E7D4F","HOU":"A71930","IND":"1A5BB5","JAX":"006778","KC":"E31837","LA":"1D5BD6","LAC":"0080C6","LV":"A5ACAF","MIA":"008E97","MIN":"6A3DB0","NE":"C60C30","NO":"D3BC8D","NYG":"1E4FB5","NYJ":"1E7A55","PHI":"00707A","PIT":"FFB612","SEA":"69BE28","SF":"AA0000","TB":"D50A0A","TEN":"4B92DB","WAS":"8B1F1F"},
 "nba": {"ATL":"E03A3E","BOS":"0E8A45","BKN":"4A4A4A","CHA":"00788C","CHI":"CE1141","CLE":"9E1B48","DAL":"0064B1","DEN":"FEC524","DET":"C8102E","GSW":"1D5BC8","HOU":"CE1141","IND":"1B4E9B","LAC":"C8102E","LAL":"6B37A8","MEM":"5D76A9","MIA":"B0103A","MIL":"1E7A3C","MIN":"236192","NOP":"85714D","NYK":"F58426","OKC":"007AC1","ORL":"0077C0","PHI":"006BB6","PHX":"E56020","POR":"E03A3E","SAC":"7244A6","SAS":"C4CED4","TOR":"CE1141","UTA":"753BBD","WAS":"E31837"}}

# ------------------------------------------------------------ helpers
def _load():
    try: return json.loads(STATE.read_text())
    except Exception: return {"posted": {}, "card_day": "", "record": {"w": 0, "l": 0, "p": 0, "units": 0.0, "risked": 0.0}}

def _save(st):
    STATE.parent.mkdir(parents=True, exist_ok=True); STATE.write_text(json.dumps(st, indent=1))

def _send(url, payload):
    if DRY:
        with open(DRY, "a") as f: f.write(json.dumps({"to": "paid" if url == PAID else "free", **payload}, ensure_ascii=False) + "\n")
        return
    body = json.dumps({"username": "SimLine", **payload}).encode()
    for attempt in range(4):
        req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json", "User-Agent": "SimLine/1.0"})
        try:
            urllib.request.urlopen(req, timeout=30).read(); return
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 3:                    # Discord rate limit: wait as told
                try: wait = float(json.loads(e.read()).get("retry_after", 2))
                except Exception: wait = 2
                time.sleep(min(wait, 30)); continue
            raise

def _send_embeds(url, content, embeds):
    if not url: return
    if not embeds:
        _send(url, {"content": content}); return
    for k in range(0, len(embeds), 10):                          # Discord allows 10 embeds a message
        _send(url, {"content": content if k == 0 else "", "embeds": embeds[k:k + 10]})

def _num(x):
    s = f"{x:g}"
    return ("+" + s if x > 0 else s).replace("-", "−")

def _ml(o): return ("+" + str(o) if o > 0 else str(o)).replace("-", "−")
def _edge(b): return (b["cover"] - b["be"]) * 100
def _side(b): return b["label"].split(" ")[0]                    # team, "Over" or "Under"
def _fav(g, hs):
    if hs is None: return "—"
    if hs == 0: return "PK"
    return f'{g["home"]} {_num(hs)}' if hs < 0 else f'{g["away"]} {_num(-hs)}'
def _link(sport, g):
    if not SITE: return None
    gid = f'{sport}-{g["away"]}-{g["home"]}-{"".join(ch for ch in g["when"][4:10] if ch.isdigit())}'.lower()
    return SITE.rstrip("/") + "/#" + gid

def _pick_embed(sport, g, b, teams, title_prefix=""):
    side = _side(b)
    color = int(TEAM_HEX[sport].get(side, ""), 16) if side in TEAM_HEX[sport] else GREEN
    A, H = teams[g["away"]], teams[g["home"]]
    m = g.get("mkt") or {}
    model_line = _fav(g, g["spread_home"]) if b["kind"] == "spread" else (f'{g["total"]:g}' if b["kind"] == "total" else f'{_ml(g["ml_away"])} / {_ml(g["ml_home"])}')
    mkt_line = _fav(g, m.get("home")) if b["kind"] == "spread" else (f'{m.get("total"):g}' if b["kind"] == "total" else f'{_ml(m["ml_away"])} / {_ml(m["ml_home"])}')
    fields = [
        {"name": "Model wins", "value": f'{b["cover"]*100:.1f}%', "inline": True},
        {"name": "Break-even", "value": f'{b["be"]*100:.1f}%', "inline": True},
        {"name": "Edge", "value": f'+{_edge(b):.1f} pts', "inline": True},
        {"name": "Model line", "value": model_line, "inline": True},
        {"name": "Market line", "value": mkt_line, "inline": True},
    ]
    if b.get("best"):
        fields.append({"name": "Best price", "value": f'{_ml(b["best"][0])} at {b["best"][1]}', "inline": True})
    e = {"title": f'{title_prefix}{b["label"].replace("-", "−")}  ({_ml(b["odds"])})'[:256],
         "description": f'**{A["name"]}** ({A["rec"]}) at **{H["name"]}** ({H["rec"]})\n{g["when"]} ET · {sport.upper()}',
         "color": color, "fields": fields, "footer": FOOT}
    if _link(sport, g): e["url"] = _link(sport, g)
    return e

def _clean_picks(data, now, within_hours=None):
    out = []
    for p in data.get("picks", []):
        if p["news"] or _edge(p) < MIN_EDGE: continue
        g = data[p["sport"]]["games"][p["i"]]
        start = datetime.fromisoformat(g["start"])
        if start <= now: continue
        if within_hours and start > now + timedelta(hours=within_hours): continue
        out.append((p["sport"], g, p))
    out.sort(key=lambda t: -_edge(t[2]))
    return out

def _key(sport, g, b): return f'{g.get("id", g["away"] + g["home"])}|{b["kind"]}|{_side(b)}'

# ------------------------------------------------------------ grading
def _units(odds, res):
    if res == "W": return odds / 100 if odds > 0 else 100 / -odds
    return -1.0 if res == "L" else 0.0

def _grade_one(rec, a_sc, h_sc):
    k, side, line = rec["kind"], rec["side"], rec["line"]
    if k == "spread":
        margin = (h_sc - a_sc) if side == rec["home"] else (a_sc - h_sc)
        v = margin + line
    elif k == "total":
        v = (a_sc + h_sc - line) * (1 if side == "Over" else -1)
    else:
        v = (h_sc - a_sc) if side == rec["home"] else (a_sc - h_sc)
    return "W" if v > 0 else "L" if v < 0 else "P"

def grade(st, raw, now):
    finals = {}
    for g in raw.get("nfl", []):
        if g.get("away_score") is not None: finals[g["id"]] = (g["away_score"], g["home_score"])
    for g in raw.get("nba", []):
        if g.get("done"): finals[g["id"]] = (g["away_score"], g["home_score"])
    done = []
    for k, rec in st["posted"].items():
        if rec.get("result") or rec["gid"] not in finals: continue
        a_sc, h_sc = finals[rec["gid"]]
        res = _grade_one(rec, a_sc, h_sc)
        rec.update(result=res, final=f'{rec["away"]} {a_sc} – {rec["home"]} {h_sc}', units=round(_units(rec["odds"], res), 2))
        r = st["record"]; r[{"W": "w", "L": "l", "P": "p"}[res]] += 1; r["units"] = round(r["units"] + rec["units"], 2)
        r["risked"] = round(r["risked"] + (0 if res == "P" else 1), 2)
        done.append(rec)
    return done

# ------------------------------------------------------------ main entry
def run(mode, data, now, raw, log):
    if not (PAID or FREE):
        log("discord: no webhook set, nothing posted"); return
    st = _load(); posted = st["posted"]
    teams = {sp: data[sp]["teams"] for sp in ("nfl", "nba")}
    today = now.astimezone(ET).strftime("%Y-%m-%d")

    # 1. results (daily run): grade finished picks, post the recap
    if mode == "full":
        done = grade(st, raw, now)
        if done:
            w = sum(r["result"] == "W" for r in done); l = sum(r["result"] == "L" for r in done); p = sum(r["result"] == "P" for r in done)
            u = round(sum(r["units"] for r in done), 2); R = st["record"]
            roi = (R["units"] / R["risked"] * 100) if R["risked"] else 0
            lines = "\n".join(f'{"✅" if r["result"] == "W" else "❌" if r["result"] == "L" else "➖"} **{r["label"]}** ({_ml(r["odds"])}) · {r["final"]} · {_num(r["units"])}u' for r in done)[:3900]
            emb = {"title": f"Results: {w}-{l}" + (f"-{p}" if p else "") + f"  ({_num(u)} units)", "description": lines,
                   "color": LIME if u >= 0 else CORAL, "footer": FOOT,
                   "fields": [{"name": "Season record", "value": f'{R["w"]}-{R["l"]}' + (f'-{R["p"]}' if R["p"] else ""), "inline": True},
                              {"name": "Units", "value": _num(R["units"]), "inline": True},
                              {"name": "ROI", "value": f"{roi:+.1f}%".replace("-", "−"), "inline": True}]}
            for url in (PAID, FREE):
                _send_embeds(url, "", [emb])
            log(f"discord: graded {len(done)} picks")

    # 2. today's card (once a day) + free pick
    new_keys = set()
    if mode == "full" and st.get("card_day") != today:
        card = _clean_picks(data, now, within_hours=36)
        news = sum(1 for sp in ("nfl", "nba") for g in data[sp]["games"] if g.get("news_flag"))
        head = (("**Today's SimLine card**: no value plays yet. New plays post here as sportsbooks put up lines" if not card else
                 f"**Today's SimLine card**: {len(card)} value play{'s' if len(card) != 1 else ''} for the next 36 hours")
                + (f", plus {news} big model-vs-market gaps to check against the news" if news and card else "") + "."
                + (f"\nFull board: {SITE}" if SITE else ""))
        _send_embeds(PAID, head, [_pick_embed(sp, g, b, teams[sp]) for sp, g, b in card[:20]])
        for sp, g, b in card:
            new_keys.add(_key(sp, g, b))
        if card and FREE:
            sp, g, b = card[0]
            _send_embeds(FREE, "**Free pick of the day** (the model's biggest edge right now). Every play, line-move alerts and results are in the paid channel."
                         + (f"\nFull board: {SITE}" if SITE else ""), [_pick_embed(sp, g, b, teams[sp])])
        st["card_day"] = today
        log(f"discord: posted today's card ({len(card)} plays)")

    # 3. new value plays since the last run
    fresh = []
    for sp, g, b in _clean_picks(data, now, within_hours=36):   # plays further out post when their game gets close
        k = _key(sp, g, b)
        if k in posted: continue
        if k not in new_keys:
            fresh.append(_pick_embed(sp, g, b, teams[sp], "New value play: "))
        posted[k] = dict(gid=g.get("id", ""), sport=sp, away=g["away"], home=g["home"], start=g["start"], when=g["when"],
                         kind=b["kind"], side=_side(b), line=b["line"] if b["line"] is not None else 0, odds=b["odds"],
                         label=b["label"].replace("-", "−"), edge=round(_edge(b), 1), at=now.isoformat())
    if fresh:
        _send_embeds(PAID, "", fresh); log(f"discord: {len(fresh)} new value plays")

    # 4. line moves that wiped out a posted edge
    alerts = []
    for k, rec in posted.items():
        if rec.get("result") or rec.get("alerted") or datetime.fromisoformat(rec["start"]) <= now: continue
        g = next((x for x in data[rec["sport"]]["games"] if x.get("id") == rec["gid"]), None)
        if not g: continue
        cur = next((b for b in g.get("edges", []) if b["kind"] == rec["kind"] and _side(b) == rec["side"]), None)
        if cur and _edge(cur) < 0:
            alerts.append({"title": f'Line moved: {rec["label"]} edge is gone'[:256], "color": CORAL, "footer": FOOT,
                           "description": f'Posted at {_ml(rec["odds"])} with a +{rec["edge"]} pt edge. Now **{cur["label"].replace("-", "−")} ({_ml(cur["odds"])})**: '
                                          f'the model wins {cur["cover"]*100:.1f}% against {cur["be"]*100:.1f}% needed. If you haven\'t bet it, pass at this price.'})
            rec["alerted"] = now.isoformat()
    if alerts:
        _send_embeds(PAID, "", alerts); log(f"discord: {len(alerts)} line-move alerts")

    # forget picks graded more than 60 days ago
    cutoff = (now - timedelta(days=60)).isoformat()
    st["posted"] = {k: v for k, v in posted.items() if not (v.get("result") and v["start"] < cutoff)}
    _save(st)
