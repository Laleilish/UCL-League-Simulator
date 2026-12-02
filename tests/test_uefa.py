from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
import pytest

from core.aliases import canonical_team_name
from core.pipeline import validate_matches
from core.ratings import RatingConfig, estimate_ratings
from core.uefa import (
    DEFAULT_ASSOC_PATH,
    DEFAULT_CLUB_PATH,
    load_association_coefficients,
    load_club_coefficients,
)


def test_uefa_club_coefficients_match_36_ucl_teams(matches):
    ucl = matches[matches["competition"] == "UCL"]
    ucl_teams = set(ucl["home"]) | set(ucl["away"])
    assert len(ucl_teams) == 36

    club_coefs, club_assocs = load_club_coefficients(DEFAULT_CLUB_PATH)
    assert set(club_coefs) == ucl_teams
    assert set(club_assocs) == ucl_teams


def test_canonical_aliases_and_validate_matches(matches):
    expected_mappings = {
        "Man City": "Manchester City",
        "Man Utd": "Manchester United",
        "Bayern München": "Bayern Munich",
        "FC Bayern München": "Bayern Munich",
        "FC Barcelona": "Barcelona",
        "LOSC Lille": "Lille",
        "Paris": "Paris Saint-Germain",
        "Paris Saint Germain": "Paris Saint-Germain",
        "Atleti": "Atletico Madrid",
        "B. Dortmund": "Borussia Dortmund",
        "Bodø / Glimt": "Bodo/Glimt",
        "Olympiacos F.C.": "Olympiacos",
        "Olympique Lyonnais": "Lyon",
        "NEC Nijmegen": "Nijmegen",
        "Shakhtar": "Shakhtar Donetsk",
        "S. Bratislava": "Slovan Bratislava",
    }
    for raw, canonical in expected_mappings.items():
        assert canonical_team_name(raw) == canonical

    ucl = matches[matches["competition"] == "UCL"].copy()
    raw_variant = ucl.copy()
    raw_variant["home"] = raw_variant["home"].replace(
        {"Manchester City": "Man City", "Manchester United": "Man Utd", "Barcelona": "FC Barcelona"}
    )
    raw_variant["away"] = raw_variant["away"].replace(
        {
            "Bayern Munich": "FC Bayern München",
            "Paris Saint-Germain": "Paris Saint Germain",
            "Lille": "LOSC Lille",
        }
    )
    cleaned = validate_matches(raw_variant)
    cleaned_teams = set(cleaned["home"]) | set(cleaned["away"])
    assert {
        "Manchester City",
        "Manchester United",
        "Barcelona",
        "Bayern Munich",
        "Paris Saint-Germain",
        "Lille",
    } <= cleaned_teams
    assert not (
        {
            "Man City",
            "Man Utd",
            "FC Barcelona",
            "FC Bayern München",
            "Paris Saint Germain",
            "LOSC Lille",
        }
        & cleaned_teams
    )


def test_ucl_2026_27_fixtures_and_qualifying_structure(matches):
    ucl = matches[matches["competition"] == "UCL"]
    assert len(ucl) == 144
    assert ucl["home_goals"].notna().sum() == 90
    assert ucl["home_goals"].isna().sum() == 54

    ucl_teams = set(ucl["home"]) | set(ucl["away"])
    assert len(ucl_teams) == 36
    assert (ucl["home"].value_counts() == 4).all()
    assert (ucl["away"].value_counts() == 4).all()

    qualifying = matches[matches["competition"] == "UCL 2026/27 Qualifying"]
    assert len(qualifying) == 90
    assert qualifying["home_goals"].notna().all()
    assert qualifying["away_goals"].notna().all()


def test_uefa_priors_have_no_leakage_before_2026_27():
    cutoff = date(2025, 11, 26)
    assoc_pre = load_association_coefficients(DEFAULT_ASSOC_PATH, as_of=cutoff)
    assoc_full = load_association_coefficients(DEFAULT_ASSOC_PATH, as_of=date(2026, 11, 30))

    assert assoc_pre["England"] == pytest.approx(90.839)
    assert assoc_full["England"] == pytest.approx(119.519)

    club_coefs_pre, club_assocs_pre = load_club_coefficients(DEFAULT_CLUB_PATH, as_of=cutoff)
    assert club_coefs_pre == {}
    assert club_assocs_pre["Manchester City"] == "England"
    assert club_assocs_pre["Sporting CP"] == "Portugal"


def test_uefa_priors_calibrate_cross_league_ratings(matches):
    all_teams = tuple(sorted(set(matches["home"]) | set(matches["away"])))
    ratings = estimate_ratings(matches, teams=all_teams)

    def strength(team: str) -> float:
        return ratings.attack_of(team) / ratings.defence_of(team)

    assert strength("Manchester City") > strength("Sporting CP")
    assert strength("Real Madrid") > strength("Porto")
    assert strength("Aston Villa") > strength("AEK Athens")
    assert strength("Manchester United") > strength("Viking")


def test_zero_match_teams_follow_uefa_priors_and_revert_when_disabled(matches):
    zero_match_clubs = ("LASK", "Sabah", "Shakhtar Donetsk", "Slovan Bratislava", "Viking")
    is_played = matches["home_goals"].notna() & matches["away_goals"].notna()
    involves_zero_club = matches["home"].isin(zero_match_clubs) | matches["away"].isin(
        zero_match_clubs
    )
    masked = matches[~(is_played & involves_zero_club)].copy()

    all_teams = tuple(sorted(set(masked["home"]) | set(masked["away"])))
    with_uefa = estimate_ratings(masked, teams=all_teams, config=RatingConfig(use_uefa_priors=True))
    without_uefa = estimate_ratings(masked, teams=all_teams, config=RatingConfig(use_uefa_priors=False))

    assert not np.allclose(with_uefa.attack, without_uefa.attack)

    prior_ordered = [
        with_uefa.attack_of(team) / with_uefa.defence_of(team)
        for team in ("Shakhtar Donetsk", "Slovan Bratislava", "LASK", "Sabah", "Viking")
    ]
    assert prior_ordered == sorted(prior_ordered, reverse=True)

    neutral_strengths = [
        without_uefa.attack_of(team) / without_uefa.defence_of(team)
        for team in zero_match_clubs
    ]
    assert np.allclose(neutral_strengths, neutral_strengths[0])
