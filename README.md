# SimLine

Every NFL and NBA game simulated 10,000 times, compared with the sportsbooks, refreshed every hour.

- **Every hour (at :07):** pulls current lines from US sportsbooks, recalculates every edge, drops games that have started, republishes the site.
- **Every morning (5:17 AM Eastern in winter, 6:17 AM in summer):** pulls the latest scores, re-rates every team, and re-runs 10,000 simulations for each upcoming game.
- The site is also an installable phone app (pull down to refresh, works offline with the last lines it saw).

## What you need

| Account | Cost | Used for |
|---|---|---|
| GitHub | Free | Stores the code, runs the hourly updates, hosts the site |
| [The Odds API](https://the-odds-api.com) | $30/month for hourly (20,000 credits) | Sportsbook lines |
| [balldontlie](https://www.balldontlie.io) | Free | NBA scores and schedule (without a key the site shows NFL only) |

NFL scores and schedules come from [nflverse](https://github.com/nflverse/nfldata), which is free and needs no key.

**Odds budget:** each hourly update costs 6 credits (2 sports × 3 bet types × 1 region), about 4,500 credits a month. The free plan's 500 credits lasts about three days, so use the $30 plan for hourly updates. Without an odds key the site still runs: NFL games fall back to the line nflverse posts, and NBA games show model lines only.

## Setup (about 20 minutes)

1. **Create a GitHub repository.** On github.com click **New repository**, name it `simline`, choose **Public**, and create it. Public repositories get unlimited free update runs. A private one also works but has a monthly minutes limit (hourly runs use roughly 750 minutes a month).

2. **Upload the files.** On the new repository's page, click **Add file → Upload files** and drag in everything from this folder.
   - The `.github` folder is hidden on Mac and Windows, and the upload may skip it. Check that `.github/workflows/update.yml` appears in the repository afterwards. If it doesn't, click **Add file → Create new file**, type `.github/workflows/update.yml` as the name, paste in the file's contents and commit.

3. **Add your keys.** Go to **Settings → Secrets and variables → Actions → New repository secret** and add two secrets:
   - `ODDS_API_KEY`: your key from The Odds API dashboard
   - `BALLDONTLIE_API_KEY`: your key from balldontlie

4. **Turn on the website.** Go to **Settings → Pages**, and under **Build and deployment → Source** choose **GitHub Actions**.

5. **Allow the updater to save data.** Go to **Settings → Actions → General → Workflow permissions**, choose **Read and write permissions**, and save.

6. **Run it the first time.** Open the **Actions** tab, click **Update SimLine lines → Run workflow**, keep the mode on **full**, and run it. The first run takes about 3–5 minutes, mostly waiting on the NBA service's free rate limit. When it finishes, the site is live at:
   `https://YOUR-GITHUB-NAME.github.io/simline/`
   From then on it updates itself every hour.

7. **(Optional) Use your own domain.** In **Settings → Pages → Custom domain**, enter your domain, then add the DNS record GitHub shows you at your domain registrar.

8. **Install it on a phone.**
   - iPhone: open the site in Safari → **Share** → **Add to Home Screen**.
   - Android: open it in Chrome → menu → **Install app**.

## Discord (optional)

SimLine can post to your Discord server through **webhooks**: a private posting link per channel. No bot account or Discord login is involved.

1. In Discord, hover over your paid channel → ⚙️ **Edit Channel → Integrations → Webhooks → New Webhook**, name it SimLine, and **Copy Webhook URL**. Do the same for a free channel if you want one.
2. In GitHub: **Settings → Secrets and variables → Actions → New repository secret**:
   - `DISCORD_WEBHOOK_PAID`: the paid channel's link
   - `DISCORD_WEBHOOK_FREE` (optional): the free channel's link
3. Run the workflow once (Actions → Update SimLine lines → Run workflow → full).

What it posts:
- **Every morning:** today's card (every value play in the next 36 hours) to the paid channel, the single biggest edge as a free pick to the free channel, and graded results with the season record, units and ROI to both.
- **Every hour:** any new value play (paid), and an alert when the line moves enough to wipe out a posted play's edge (paid).
- Only plays with at least a 2-point edge and no "check the news" flag are posted (change with the `DISCORD_MIN_EDGE` variable).

Keep webhook links secret: anyone who has one can post in that channel. If one leaks, delete it in Discord and make a new one.

## Player props and parlays

The **Player props & parlays** tab (NFL) lists passing, rushing and receiving yards, receptions, passing TDs and anytime/2+ TD lines for each team's quarterback(s), top two running backs and top four pass catchers, each with an alt-line ladder.

- Stats: nflverse weekly player stats (`stats_player_week_<season>.csv`), downloaded in the daily full run. Free, no key.
- Each player's per-game average is scaled to this game's expected points and game script, then the page plays the game 10,000 times in the browser.
- Players on the same team share a "team game" draw, so a same-game parlay (QB + his receiver) is priced with the correlation instead of just multiplying the legs.
- Only players who appeared in one of their team's last two games are listed; quarterbacks are whoever started one of those games. Shared QB jobs, small samples, mid-season trades and players who sat out the last game get a warning badge.
- The model doesn't know injuries or depth-chart changes: check reports before betting.
- NBA props need a player-stats feed that the free balldontlie tier doesn't include.

## Good to know

- GitHub can start scheduled runs a few minutes late when its servers are busy, so "hourly" means roughly hourly.
- In a new season, add a repository variable or edit `pipeline/config.py`: `NFL_SEASON` and `NBA_SEASON` (NBA seasons are named by their starting year: 2026 = 2026–27).
- Every run saves what it published in `data/history/`. That's the start of a track record: grade those lines against final scores later.
- Limits of the model: it doesn't know about injuries, rest or weather, which is why big model-vs-market gaps are labeled "Check news". The NBA free data has no box scores, so team pace is estimated from points scored and allowed. NBA neutral-site games, like the NBA Cup final, are treated as home games.
- The MLB tab is a layout preview until a baseball simulator is added.

## Running it on your own computer

```bash
pip install -r requirements.txt
export ODDS_API_KEY=...  BALLDONTLIE_API_KEY=...
python pipeline/build.py --mode full      # results, ratings, simulations, lines
python pipeline/build.py --mode hourly    # lines only
cd site && python -m http.server 8000     # then open http://localhost:8000
```

Test without any keys using sample responses. `make_fixtures.py` builds them: made-up NBA scores and odds, plus a real copy of the nflverse file:

```bash
curl -L -o /tmp/games.csv https://github.com/nflverse/nfldata/raw/master/data/games.csv
python tests/make_fixtures.py /tmp/games.csv
SIMLINE_FIXTURES=tests/fixtures python pipeline/build.py --mode full --now 2026-12-10T16:20:00-05:00
```

## Files

```
pipeline/build.py      runs everything (full or hourly)
pipeline/fetch.py      downloads scores, schedules and odds
pipeline/ratings.py    opponent-adjusted offense and defense ratings
pipeline/sims.py       the 10,000-game simulators (NFL drive by drive, NBA possession by possession)
pipeline/markets.py    sportsbook consensus lines and edge on every bet
site/template.html     the website (data is filled in by build.py)
site/sw.js, manifest   make it an installable app (icons are drawn by pipeline/make_icons.py)
data/                  saved ratings, simulations, first-posted lines and history
.github/workflows/     the hourly schedule
```

For information and entertainment only, not betting advice. 21+. Problem gambling help: 1-877-8-HOPENY or 1-800-GAMBLER.
