"""Settings, team names and data-source details for the SimLine pipeline."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SITE = ROOT / "site"

N_SIMS = 10_000
TZ = "America/New_York"

# Seasons (NBA seasons are named by their starting year: 2026 = 2026-27)
NFL_SEASON = int(os.environ.get("NFL_SEASON", 2026))
NBA_SEASON = int(os.environ.get("NBA_SEASON", 2026))

# How far ahead to post lines
NFL_DAYS_AHEAD = 8
NBA_DAYS_AHEAD = 7

# Sources
NFLVERSE_GAMES_URL = "https://github.com/nflverse/nfldata/raw/master/data/games.csv"
NFLVERSE_PLAYER_WEEKS_URL = "https://github.com/nflverse/nflverse-data/releases/download/stats_player/stats_player_week_{season}.csv"
BALLDONTLIE_URL = "https://api.balldontlie.io/v1/games"
ODDS_API_URL = "https://api.the-odds-api.com/v4/sports/{sport}/odds/"
ODDS_SPORT = {"nfl": "americanfootball_nfl", "nba": "basketball_nba"}
ODDS_MARKETS = "h2h,spreads,totals"   # cost per call = markets x regions = 3
ODDS_REGIONS = "us"

ODDS_API_KEY = os.environ.get("ODDS_API_KEY", "").strip()
BALLDONTLIE_API_KEY = os.environ.get("BALLDONTLIE_API_KEY", "").strip()
FIXTURES = os.environ.get("SIMLINE_FIXTURES", "").strip()   # folder of saved responses, for offline tests

# "Check the news" thresholds: gaps this large usually mean injuries, rest or weather
NEWS_GAP = {"nfl": {"spread": 3.0, "total": 4.0}, "nba": {"spread": 4.0, "total": 6.0}}

NFL_TEAMS = {  # abbreviation (nflverse) -> (full name, nickname used to match sportsbook names)
 "ARI": ("Arizona Cardinals", "Cardinals"), "ATL": ("Atlanta Falcons", "Falcons"), "BAL": ("Baltimore Ravens", "Ravens"),
 "BUF": ("Buffalo Bills", "Bills"), "CAR": ("Carolina Panthers", "Panthers"), "CHI": ("Chicago Bears", "Bears"),
 "CIN": ("Cincinnati Bengals", "Bengals"), "CLE": ("Cleveland Browns", "Browns"), "DAL": ("Dallas Cowboys", "Cowboys"),
 "DEN": ("Denver Broncos", "Broncos"), "DET": ("Detroit Lions", "Lions"), "GB": ("Green Bay Packers", "Packers"),
 "HOU": ("Houston Texans", "Texans"), "IND": ("Indianapolis Colts", "Colts"), "JAX": ("Jacksonville Jaguars", "Jaguars"),
 "KC": ("Kansas City Chiefs", "Chiefs"), "LA": ("Los Angeles Rams", "Rams"), "LAC": ("Los Angeles Chargers", "Chargers"),
 "LV": ("Las Vegas Raiders", "Raiders"), "MIA": ("Miami Dolphins", "Dolphins"), "MIN": ("Minnesota Vikings", "Vikings"),
 "NE": ("New England Patriots", "Patriots"), "NO": ("New Orleans Saints", "Saints"), "NYG": ("New York Giants", "Giants"),
 "NYJ": ("New York Jets", "Jets"), "PHI": ("Philadelphia Eagles", "Eagles"), "PIT": ("Pittsburgh Steelers", "Steelers"),
 "SEA": ("Seattle Seahawks", "Seahawks"), "SF": ("San Francisco 49ers", "49ers"), "TB": ("Tampa Bay Buccaneers", "Buccaneers"),
 "TEN": ("Tennessee Titans", "Titans"), "WAS": ("Washington Commanders", "Commanders"),
}

NBA_TEAMS = {  # abbreviation (balldontlie) -> (full name, nickname)
 "ATL": ("Atlanta Hawks", "Hawks"), "BOS": ("Boston Celtics", "Celtics"), "BKN": ("Brooklyn Nets", "Nets"),
 "CHA": ("Charlotte Hornets", "Hornets"), "CHI": ("Chicago Bulls", "Bulls"), "CLE": ("Cleveland Cavaliers", "Cavaliers"),
 "DAL": ("Dallas Mavericks", "Mavericks"), "DEN": ("Denver Nuggets", "Nuggets"), "DET": ("Detroit Pistons", "Pistons"),
 "GSW": ("Golden State Warriors", "Warriors"), "HOU": ("Houston Rockets", "Rockets"), "IND": ("Indiana Pacers", "Pacers"),
 "LAC": ("LA Clippers", "Clippers"), "LAL": ("Los Angeles Lakers", "Lakers"), "MEM": ("Memphis Grizzlies", "Grizzlies"),
 "MIA": ("Miami Heat", "Heat"), "MIL": ("Milwaukee Bucks", "Bucks"), "MIN": ("Minnesota Timberwolves", "Timberwolves"),
 "NOP": ("New Orleans Pelicans", "Pelicans"), "NYK": ("New York Knicks", "Knicks"), "OKC": ("Oklahoma City Thunder", "Thunder"),
 "ORL": ("Orlando Magic", "Magic"), "PHI": ("Philadelphia 76ers", "76ers"), "PHX": ("Phoenix Suns", "Suns"),
 "POR": ("Portland Trail Blazers", "Trail Blazers"), "SAC": ("Sacramento Kings", "Kings"), "SAS": ("San Antonio Spurs", "Spurs"),
 "TOR": ("Toronto Raptors", "Raptors"), "UTA": ("Utah Jazz", "Jazz"), "WAS": ("Washington Wizards", "Wizards"),
}

def team_from_name(sport, name):
    """Match a sportsbook team name like 'Los Angeles Rams' to our abbreviation."""
    teams = NFL_TEAMS if sport == "nfl" else NBA_TEAMS
    n = (name or "").lower().strip()
    for ab, (full, nick) in teams.items():
        nk = nick.lower()
        if n == full.lower() or n == nk or n.endswith(" " + nk):   # whole words: "Hornets" must not match "Nets"
            return ab
    return None
