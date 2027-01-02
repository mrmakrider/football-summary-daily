"""Deprecated shim: FotMob endpoints return 403; provider is football_data."""
from football_data import *  # noqa: F401,F403
from football_data import (  # noqa: F401
    Client, FetchError, LEAGUES, collect_day, extract_scorers,
    extract_standings, extract_stats, format_minute, group_by_region,
    minute_sort_key, normalise_match, standings_rows, country_name,
    infer_region, _status,
)
