"""UEFA association and club coefficient priors for Bayesian rating shrinkage."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from core.aliases import canonical_team_name

UEFA_DIR = Path(__file__).resolve().parents[1] / "data" / "UEFA"
DEFAULT_ASSOC_PATH = UEFA_DIR / "uefa_association_coefficients_2025_26.csv"
DEFAULT_CLUB_PATH = UEFA_DIR / "uefa_club_coefficients_2026_27.csv"

SEASON_2026_27_START = date(2026, 7, 1)

COMPETITION_TO_ASSOCIATION: dict[str, str] = {
    "Premier League": "England",
    "Serie A": "Italy",
    "La Liga": "Spain",
    "Bundesliga": "Germany",
    "Ligue 1": "France",
    "Primeira Liga": "Portugal",
    "Eredivisie": "Netherlands",
    "Pro League": "Belgium",
    "Super Lig": "Türkiye",
    "Super League Greece": "Greece",
    "Scottish Premiership": "Scotland",
}

COUNTRY_CODE_TO_ASSOCIATION: dict[str, str] = {
    "ENG": "England",
    "ITA": "Italy",
    "ESP": "Spain",
    "GER": "Germany",
    "FRA": "France",
    "POR": "Portugal",
    "NED": "Netherlands",
    "BEL": "Belgium",
    "TUR": "Türkiye",
    "CZE": "Czechia",
    "GRE": "Greece",
    "NOR": "Norway",
    "UKR": "Ukraine",
    "SVK": "Slovakia",
    "AUT": "Austria",
    "AZE": "Azerbaijan",
    "SCO": "Scotland",
    "DEN": "Denmark",
    "CYP": "Cyprus",
    "KAZ": "Kazakhstan",
}

# Static geography hints for 2025/26 UCL clubs that lack domestic league rows.
STATIC_CLUB_ASSOCIATIONS: dict[str, str] = {
    "Slavia Praha": "Czechia",
    "Bodo/Glimt": "Norway",
    "FC Copenhagen": "Denmark",
    "Qarabag": "Azerbaijan",
    "Pafos": "Cyprus",
    "Kairat Almaty": "Kazakhstan",
}


def load_association_coefficients(
    path: Path = DEFAULT_ASSOC_PATH,
    *,
    as_of: date | None = None,
) -> dict[str, float]:
    """Load UEFA association coefficients, excluding future seasons before 2026/27."""
    csv_path = Path(path)
    if not csv_path.is_file():
        return {}

    frame = pd.read_csv(csv_path, encoding="utf-8-sig")
    if frame.empty or "association" not in frame.columns:
        return {}

    if as_of is not None and as_of < SEASON_2026_27_START:
        pre_cols = [
            "season_2021_22",
            "season_2022_23",
            "season_2023_24",
            "season_2024_25",
        ]
        if all(col in frame.columns for col in pre_cols):
            values = sum(pd.to_numeric(frame[col], errors="coerce").fillna(0.0) for col in pre_cols)
        else:
            return {}
    elif "five_season_coefficient_2025_26" in frame.columns:
        values = pd.to_numeric(frame["five_season_coefficient_2025_26"], errors="coerce")
    else:
        return {}

    associations = frame["association"].astype(str).str.strip()
    return {
        assoc: float(val)
        for assoc, val in zip(associations, values)
        if assoc and pd.notna(val) and float(val) > 0
    }


def load_club_coefficients(
    path: Path = DEFAULT_CLUB_PATH,
    *,
    as_of: date | None = None,
) -> tuple[dict[str, float], dict[str, str]]:
    """Load UEFA club coefficients and static club->association mapping."""
    csv_path = Path(path)
    if not csv_path.is_file():
        return {}, {}

    frame = pd.read_csv(csv_path, encoding="utf-8-sig")
    if frame.empty:
        return {}, {}

    name_col = "team_name" if "team_name" in frame.columns else "club_name_uefa"
    if name_col not in frame.columns:
        return {}, {}

    club_associations: dict[str, str] = {}
    if "country_code" in frame.columns:
        for raw_name, raw_code in zip(frame[name_col], frame["country_code"]):
            if pd.isna(raw_name) or pd.isna(raw_code):
                continue
            team = canonical_team_name(str(raw_name))
            assoc = COUNTRY_CODE_TO_ASSOCIATION.get(str(raw_code).strip().upper())
            if team and assoc:
                club_associations[team] = assoc

    if as_of is not None and as_of < SEASON_2026_27_START:
        return {}, club_associations

    if "five_season_coefficient" not in frame.columns:
        return {}, club_associations

    coefs = pd.to_numeric(frame["five_season_coefficient"], errors="coerce")
    club_coefs = {
        canonical_team_name(str(raw_name)): float(val)
        for raw_name, val in zip(frame[name_col], coefs)
        if pd.notna(raw_name) and str(raw_name).strip() and pd.notna(val) and float(val) > 0
    }
    return club_coefs, club_associations


def _infer_team_associations(
    matches: pd.DataFrame,
    club_associations: dict[str, str],
) -> dict[str, str]:
    """Infer each club's domestic association from domestic rows plus static hints."""
    team_assoc: dict[str, str] = {}
    if not matches.empty and {"competition", "home", "away"}.issubset(matches.columns):
        is_domestic = ~matches["competition"].astype(str).str.strip().str.upper().str.startswith("UCL")
        domestic = matches.loc[is_domestic, ["home", "away", "competition"]]
        for home, away, comp in domestic.itertuples(index=False):
            assoc = COMPETITION_TO_ASSOCIATION.get(str(comp).strip())
            if assoc:
                team_assoc[canonical_team_name(str(home))] = assoc
                team_assoc[canonical_team_name(str(away))] = assoc

    for team, assoc in club_associations.items():
        team_assoc.setdefault(team, assoc)
    for team, assoc in STATIC_CLUB_ASSOCIATIONS.items():
        team_assoc.setdefault(team, assoc)
    return team_assoc


def compute_uefa_priors(
    matches: pd.DataFrame,
    teams: tuple[str, ...] | list[str],
    *,
    reference_date: date | None = None,
    assoc_strength: float = 0.60,
    club_strength: float = 0.45,
    assoc_path: Path = DEFAULT_ASSOC_PATH,
    club_path: Path = DEFAULT_CLUB_PATH,
) -> dict[str, float]:
    """Compute multiplicative strength priors per team from UEFA coefficients."""
    assoc_coefs = load_association_coefficients(assoc_path, as_of=reference_date)
    club_coefs, club_associations = load_club_coefficients(club_path, as_of=reference_date)
    team_assoc = _infer_team_associations(matches, club_associations)

    if assoc_coefs and assoc_strength > 0:
        assoc_vals = np.array(list(assoc_coefs.values()), dtype=float)
        ref_assoc = float(np.exp(np.mean(np.log(assoc_vals))))
        fallback_assoc = 0.75 * float(np.min(assoc_vals))
    else:
        ref_assoc = 1.0
        fallback_assoc = 1.0

    if club_coefs and club_strength > 0:
        club_vals = np.array(list(club_coefs.values()), dtype=float)
        ref_club = float(np.exp(np.mean(np.log(club_vals))))
    else:
        ref_club = 1.0

    priors: dict[str, float] = {}
    for team in teams:
        canonical = canonical_team_name(team)
        if assoc_coefs and assoc_strength > 0:
            assoc = team_assoc.get(canonical, "")
            assoc_val = assoc_coefs.get(assoc, fallback_assoc)
            s_assoc = (assoc_val / ref_assoc) ** float(assoc_strength)
        else:
            s_assoc = 1.0

        if club_coefs and club_strength > 0 and canonical in club_coefs:
            s_club = (club_coefs[canonical] / ref_club) ** float(club_strength)
        else:
            s_club = 1.0

        priors[team] = float(s_assoc * s_club)

    return priors
