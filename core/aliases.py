"""Canonical club name aliases shared across dataset building, validation, and UEFA priors."""

from __future__ import annotations

import pandas as pd

# One spelling per club across domestic files, UCL history, UEFA datasets, and uploads.
TEAM_ALIASES: dict[str, str] = {
    "AEK": "AEK Athens",
    "Ath Bilbao": "Athletic Club",
    "Ath Madrid": "Atletico Madrid",
    "Atleti": "Atletico Madrid",
    "Atlético de Madrid": "Atletico Madrid",
    "B. Dortmund": "Borussia Dortmund",
    "Bayern München": "Bayern Munich",
    "Betis": "Real Betis",
    "Bodø / Glimt": "Bodo/Glimt",
    "Bodø/Glimt": "Bodo/Glimt",
    "Copenhagen": "FC Copenhagen",
    "Dortmund": "Borussia Dortmund",
    "Ein Frankfurt": "Eintracht Frankfurt",
    "FC Barcelona": "Barcelona",
    "FC Bayern München": "Bayern Munich",
    "FC Porto": "Porto",
    "Fenerbahçe": "Fenerbahce",
    "Frankfurt": "Eintracht Frankfurt",
    "Inter Milan": "Inter",
    "Internazionale": "Inter",
    "Kairat": "Kairat Almaty",
    "LOSC Lille": "Lille",
    "Leipzig": "RB Leipzig",
    "Leverkusen": "Bayer Leverkusen",
    "Man City": "Manchester City",
    "Man United": "Manchester United",
    "Man Utd": "Manchester United",
    "NEC Nijmegen": "Nijmegen",
    "Newcastle": "Newcastle United",
    "Nott'm Forest": "Nottingham Forest",
    "Olympiacos F.C.": "Olympiacos",
    "Olympiakos": "Olympiacos",
    "Olympique Lyonnais": "Lyon",
    "PSG": "Paris Saint-Germain",
    "PSV Eindhoven": "PSV",
    "Paris": "Paris Saint-Germain",
    "Paris SG": "Paris Saint-Germain",
    "Paris Saint Germain": "Paris Saint-Germain",
    "Qarabağ": "Qarabag",
    "S. Bratislava": "Slovan Bratislava",
    "Shakhtar": "Shakhtar Donetsk",
    "Sp Braga": "Braga",
    "Sp Lisbon": "Sporting CP",
    "Sporting": "Sporting CP",
    "St. Gilloise": "Union Saint-Gilloise",
    "Stuttgart": "VfB Stuttgart",
    "Tottenham": "Tottenham Hotspur",
    "Union SG": "Union Saint-Gilloise",
}


def canonical_team_name(name: str) -> str:
    """Return the canonical club spelling after stripping surrounding whitespace."""
    cleaned = str(name).strip()
    return TEAM_ALIASES.get(cleaned, cleaned)


def canonicalize_series(series: pd.Series) -> pd.Series:
    """Strip whitespace and map known aliases in a pandas Series of club names."""
    return series.astype("string").str.strip().replace(TEAM_ALIASES)
