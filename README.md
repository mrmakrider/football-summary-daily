# Football Daily Summary

Generates a responsive HTML digest of football results, insights, upcoming
fixtures and league standings, published daily by GitHub Actions.

Data: [football-data.org](https://www.football-data.org) API v4 **free tier**
(12 competitions: Premier League, Championship, LaLiga, Serie A, Bundesliga,
Ligue 1, Eredivisie, Primeira Liga, Brazil Série A, Champions League,
European Championship, World Cup; 10 calls/minute; scores delayed).
FotMob was dropped Jan 2027 — its unofficial endpoints return HTTP 403.
Trade-off: no MENA/wide coverage, no team stats/highlights on free tier.

## Setup (owner, one time)

1. Register a free key at https://www.football-data.org/client/register
2. Repo → Settings → Secrets and variables → Actions → New repository secret
   - Name: `FOOTBALL_DATA_API_KEY`
   - Value: your key (never commit it, never paste it in chat/issues)
3. Merge the PR, then Actions → Daily Football Summary → Run workflow.

Without the secret the generator logs a clear warning and exits 0 —
no failure-email spam, but also no new summary.

## Quick start (local)

```bash
export FOOTBALL_DATA_API_KEY=your-key
python3 football/generate_summary.py --out summaries
python3 -m unittest football.tests
```

Output: `summaries/football_summary_<YYYYMMDD>.html` — results, insights,
next-24h fixtures, standings. See `football/README.md` for the run book.
