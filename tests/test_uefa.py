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
        "Paris": "Paris Saint-Germain",
        "Atleti": "Atletico Madrid",
        "B. Dortmund": "Borussia Dortmund",
        "Shakhtar": "Shakhtar Donetsk",
        "S. Bratislava": "Slovan Bratislava",
    }
    for raw, canonical in expected_mappings.items():
        assert canonical_team_name(raw) == canonical

    ucl = matches[matches["competition"] == "UCL"].copy()
    raw_variant = ucl.copy()
    raw_variant["home"] = raw_variant["home"].replace(
        {"Manchester City": "Man City", "Manchester United": "Man Utd"}
    )
    raw_variant["away"] = raw_variant["away"].replace(
        {"Bayern Munich": "Bayern München", "Paris Saint-Germain": "Paris"}
    )
    cleaned = validate_matches(raw_variant)
    cleaned_teams = set(cleaned["home"]) | set(cleaned["away"])
    assert {"Manchester City", "Manchester United", "Bayern Munich", "Paris Saint-Germain"} <= cleaned_teams
    assert not ({"Man City", "Man Utd", "Bayern München", "Paris"} & cleaned_teams)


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


def test_uefa_priors_calibrate_cross_league_and_zero_match_teams(matches):
    all_teams = tuple(sorted(set(matches["home"]) | set(matches["away"])))
    ratings = estimate_ratings(matches, teams=all_teams)

    def strength(team: str) -> float:
        return ratings.attack_of(team) / ratings.defence_of(team)

    assert strength("Manchester City") > strength("Sporting CP")
    assert strength("Real Madrid") > strength("Porto")
    assert strength("Aston Villa") > strength("AEK Athens")
    assert strength("Manchester United") > strength("Viking")

    assert (
        strength("Shakhtar Donetsk")
        > strength("Slovan Bratislava")
        > strength("LASK")
        > strength("Sabah")
        > strength("Viking")
    )


def test_disabling_uefa_priors_restores_uniform_zero_match_ratings(matches):
    all_teams = tuple(sorted(set(matches["home"]) | set(matches["away"])))
    with_uefa = estimate_ratings(matches, teams=all_teams, config=RatingConfig(use_uefa_priors=True))
    without_uefa = estimate_ratings(matches, teams=all_teams, config=RatingConfig(use_uefa_priors=False))

    assert not np.allclose(with_uefa.attack, without_uefa.attack)

    zero_match_clubs = ("LASK", "Sabah", "Shakhtar Donetsk", "Slovan Bratislava", "Viking")
    neutral_strengths = [
        without_uefa.attack_of(team) / without_uefa.defence_of(team)
        for team in zero_match_clubs
    ]
    assert np.allclose(neutral_strengths, neutral_strengths[0])
