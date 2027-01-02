"""football-data.org v4 client (free tier).

Replaces FotMob, whose unofficial endpoints now return HTTP 403.
Free tier: 12 competitions, 10 calls/minute, delayed scores.
Key from FOOTBALL_DATA_API_KEY env (GitHub Actions secret), never in repo.
"""
from __future__ import annotations
import gzip, json, os, random, re, time
import urllib.error, urllib.parse, urllib.request
from typing import Any, Iterable

BASE = "https://api.football-data.org/v4"
ENV_KEY = "FOOTBALL_DATA_API_KEY"

# Free-tier competitions: code, name, region, country
LEAGUES: list[dict[str, Any]] = [
    {"id": "PL", "code": "PL", "name": "Premier League", "region": "Europe", "country": "England"},
    {"id": "ELC", "code": "ELC", "name": "Championship", "region": "Europe", "country": "England"},
    {"id": "PD", "code": "PD", "name": "LaLiga", "region": "Europe", "country": "Spain"},
    {"id": "SA", "code": "SA", "name": "Serie A", "region": "Europe", "country": "Italy"},
    {"id": "BL1", "code": "BL1", "name": "Bundesliga", "region": "Europe", "country": "Germany"},
    {"id": "FL1", "code": "FL1", "name": "Ligue 1", "region": "Europe", "country": "France"},
    {"id": "DED", "code": "DED", "name": "Eredivisie", "region": "Europe", "country": "Netherlands"},
    {"id": "PPL", "code": "PPL", "name": "Primeira Liga", "region": "Europe", "country": "Portugal"},
    {"id": "BSA", "code": "BSA", "name": "Brazil Série A", "region": "International", "country": "Brazil"},
    {"id": "CL", "code": "CL", "name": "UEFA Champions League", "region": "International", "country": "Europe"},
    {"id": "EC", "code": "EC", "name": "European Championship", "region": "International", "country": "Europe"},
    {"id": "WC", "code": "WC", "name": "World Cup", "region": "International", "country": "World"},
]
LEAGUE_BY_CODE = {lg["code"]: lg for lg in LEAGUES}
LEAGUE_BY_ID = LEAGUE_BY_CODE

class FetchError(RuntimeError): pass
class MissingApiKey(FetchError): pass

def country_name(ccode=None): return ""
def infer_region(league_id=None, league_name=""):
    lg = LEAGUE_BY_CODE.get(str(league_id or ""))
    return lg["region"] if lg else "International"

class Client:
    def __init__(self, api_key=None, timeout=25, retries=3, pause=6.5,
                 sleep=time.sleep, opener=None):
        self.api_key = (api_key if api_key is not None
                        else os.environ.get(ENV_KEY, "")).strip()
        self.timeout, self.retries, self.pause = timeout, retries, pause
        self._sleep, self._open = sleep, opener or urllib.request.urlopen
        self.calls = 0
        self.cache: dict[str, Any] = {}

    def _get(self, path, params=None):
        if not self.api_key:
            raise MissingApiKey(
                f"{ENV_KEY} is not set — register a free key at "
                "football-data.org and add it as a GitHub Actions secret "
                f"named {ENV_KEY}. Skipping generation.")
        url = f"{BASE}/{path}"
        if params: url += "?" + urllib.parse.urlencode(params)
        if url in self.cache: return self.cache[url]
        last = None
        for attempt in range(self.retries):
            try:
                req = urllib.request.Request(url, headers={
                    "X-Auth-Token": self.api_key,
                    "Accept": "application/json",
                    "User-Agent": "football-summary-daily/2.0"})
                with self._open(req, timeout=self.timeout) as resp:
                    raw = resp.read()
                    enc = resp.headers.get("Content-Encoding") if hasattr(resp, "headers") else None
                if enc == "gzip": raw = gzip.decompress(raw)
                data = json.loads(raw.decode("utf-8", "replace"))
                self.calls += 1
                self.cache[url] = data
                self._sleep(self.pause)  # free tier: 10 calls/minute
                return data
            except urllib.error.HTTPError as exc:
                last = exc
                if exc.code in (401, 403):
                    raise FetchError(f"{url}: HTTP {exc.code} — check {ENV_KEY} "
                                     "is valid and the competition is on the free tier") from exc
                if attempt < self.retries - 1:
                    self._sleep(65 if exc.code == 429 else (1.0 + attempt) * (0.7 + random.random() * 0.6))
            except Exception as exc:
                last = exc
                if attempt < self.retries - 1:
                    self._sleep((1.0 + attempt) * (0.7 + random.random() * 0.6))
        raise FetchError(f"{url}: {last}")

    def day(self, yyyymmdd: str) -> dict:
        d = f"{yyyymmdd[:4]}-{yyyymmdd[4:6]}-{yyyymmdd[6:]}"
        return self.matches_range(d, d)

    def matches_range(self, date_from: str, date_to: str) -> dict:
        return self._get("matches", {
            "dateFrom": date_from, "dateTo": date_to,
            "competitions": ",".join(lg["code"] for lg in LEAGUES)}) or {}

    def match_details(self, match_id) -> dict:
        return self._get(f"matches/{match_id}") or {}

    def league(self, code) -> dict:
        return self._get(f"competitions/{code}/standings") or {}

def minute_sort_key(value):
    m = re.match(r"^\s*(\d+)(?:\s*\+\s*(\d+))?", str(value or ""))
    return (int(m.group(1)), int(m.group(2) or 0)) if m else (999, 999)

def format_minute(value):
    m = re.match(r"^\s*(\d+)\s*(?:\+\s*(\d+))?", str(value or ""))
    if not m: return str(value or "")
    return f"{m.group(1)}+{m.group(2)}'" if m.group(2) else f"{m.group(1)}'"

def _status(ev: dict) -> str:
    s = (ev.get("status") or "").upper()
    dur = ((ev.get("score") or {}).get("duration") or "").upper()
    if s in ("CANCELLED", "POSTPONED", "SUSPENDED"): return "Cancelled"
    if s in ("FINISHED", "AWARDED"):
        if dur == "PENALTY_SHOOTOUT": return "PEN"
        if dur == "EXTRA_TIME": return "AET"
        return "FT"
    if s in ("IN_PLAY", "PAUSED"): return "LIVE"
    return "SCHEDULED"

def normalise_match(ev: dict, league_id=None, league_name=None,
                    league_region=None, ccode=None) -> dict:
    comp = ev.get("competition") or {}
    code = comp.get("code") or league_id
    meta = LEAGUE_BY_CODE.get(str(code or ""), {})
    score = ev.get("score") or {}
    ft = score.get("fullTime") or {}
    pens = score.get("penalties") or {}
    home, away = ev.get("homeTeam") or {}, ev.get("awayTeam") or {}
    area = ev.get("area") or {}
    m = {
        "id": ev.get("id"), "leagueId": code,
        "league": league_name or meta.get("name") or comp.get("name") or "Football",
        "region": league_region or meta.get("region") or "International",
        "ccode": "", "country": meta.get("country") or area.get("name") or "",
        "utc": ev.get("utcDate"),
        "home": home.get("name") or home.get("shortName") or "Home",
        "away": away.get("name") or away.get("shortName") or "Away",
        "homeId": home.get("id"), "awayId": away.get("id"),
        "homeScore": ft.get("home"), "awayScore": ft.get("away"),
        "status": _status(ev), "scoreStr": "",
        "venue": ev.get("venue"),
    }
    if pens.get("home") is not None and pens.get("away") is not None:
        m["penalties"] = [pens["home"], pens["away"]]
        # winner-first wording in report uses lostOnPenalties
        if score.get("winner") == "HOME_TEAM": m["lostOnPenalties"] = m["away"]
        elif score.get("winner") == "AWAY_TEAM": m["lostOnPenalties"] = m["home"]
    if ev.get("goals"):
        m["goals"] = extract_scorers(ev)
    return m

def collect_day(client: Client, yyyymmdd: str) -> list[dict]:
    return collect_range(client, yyyymmdd, yyyymmdd)

def collect_range(client: Client, start_yyyymmdd: str, end_yyyymmdd: str) -> list[dict]:
    def iso(d): return f"{d[:4]}-{d[4:6]}-{d[6:]}"
    data = client.matches_range(iso(start_yyyymmdd), iso(end_yyyymmdd))
    out = [normalise_match(ev) for ev in data.get("matches") or []]
    out.sort(key=lambda m: (m["utc"] or "", m["league"], m["home"]))
    return out

def extract_scorers(details: dict) -> list[dict]:
    goals = []
    home_id = ((details.get("homeTeam") or {}).get("id"))
    for g in details.get("goals") or []:
        scorer = g.get("scorer") or {}
        name = scorer.get("name") or "Unknown"
        if (g.get("type") or "").upper() == "OWN": name = f"{name} (OG)"
        assist = (g.get("assist") or {}).get("name")
        team_id = (g.get("team") or {}).get("id")
        goals.append({
            "minute": g.get("minute"), "team": "home" if team_id == home_id else "away",
            "player": name, "assist": assist,
            "penalty": (g.get("type") or "").upper() == "PENALTY" or None})
    goals.sort(key=lambda g: (minute_sort_key(g["minute"]), g["team"]))
    return goals

def extract_stats(details: dict):
    return []  # football-data.org free tier has no team match stats

def extract_standings(league_data: dict) -> dict:
    comp = league_data.get("competition") or {}
    return {"league": comp.get("name"), "ccode": None, "pageUrl": None,
            "legend": [], "groups": []}

def standings_rows(league_data: dict, group="all", limit=10) -> list[dict]:
    for block in league_data.get("standings") or []:
        if (block.get("type") or "TOTAL").upper() != "TOTAL": continue
        out = []
        for r in (block.get("table") or [])[:limit]:
            team = r.get("team") or {}
            out.append({
                "pos": r.get("position"), "team": team.get("name"),
                "short": team.get("shortName") or team.get("tla"),
                "played": r.get("playedGames"), "wins": r.get("won"),
                "draws": r.get("draw"), "losses": r.get("lost"),
                "gf": f"{r.get('goalsFor')}-{r.get('goalsAgainst')}",
                "gd": r.get("goalDifference"), "pts": r.get("points"),
                "qualColor": None})
        return out
    return []

def group_by_region(matches: Iterable[dict]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {"Europe": [], "MENA": [], "International": []}
    for m in matches: out.setdefault(m["region"], []).append(m)
    return out
