"""Build the app dataset from the domestic and UCL source CSVs.

Sources in ``data/`` (subfolders):

- ``Liga Domestik 2026-2027/``: 11 domestic league files from football-data.co.uk
  with 2026/27 results (e.g. ``English Premier League 2026-2027.csv`` ... ``Scottish Premiership 2026-2027.csv``;
  legacy code filenames ``E0.csv`` ... ``SC0.csv`` are also accepted as fallback),
- ``UCL/ucl_2025_26.csv`` with the complete 2025/26 UCL (used as history for the
  rating model),
- ``UCL/ucl_2026_27.csv`` with the 2026/27 UCL qualifying + League Phase results
  and remaining fixtures (falls back to ``UCL/ucl_2026_27_teams.csv`` if absent),
- ``UCL/ucl_2026_27_teams.csv`` with the 36 clubs in the 2026/27 UCL.

The script maps club names to one spelling, attaches the historical UCL and
qualifying results, and uses the 2026/27 UCL league phase fixtures (90 played
MD1-MD5 results + 54 remaining MD6-MD8 fixtures). The combined dataset is
written to ``data/Dataset Gabungan/matches.csv``. ``Liga Domestik 2025-2026/``
feeds the backtest.

Usage:
    python build_dataset.py
    python build_dataset.py --seed 20262027
"""

from __future__ import annotations

import argparse
import shutil
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from core.aliases import TEAM_ALIASES as ALIASES, canonicalize_series
from core.pipeline import dataset_summary, validate_matches
from generate_sample_data import balance_home_games, circle_rounds

LEAGUES: dict[str, str] = {
    "E0": "Premier League",
    "SP1": "La Liga",
    "D1": "Bundesliga",
    "I1": "Serie A",
    "F1": "Ligue 1",
    "N1": "Eredivisie",
    "B1": "Pro League",
    "P1": "Primeira Liga",
    "T1": "Super Lig",
    "G1": "Super League Greece",
    "SC0": "Scottish Premiership",
}

LEAGUE_FILES: dict[str, str] = {
    "E0": "English Premier League 2026-2027.csv",
    "SP1": "Spanish La Liga 2026-2027.csv",
    "D1": "German Bundesliga 2026-2027.csv",
    "I1": "Italian Serie A 2026-2027.csv",
    "F1": "French Ligue 1 2026-2027.csv",
    "N1": "Dutch Eredivisie 2026-2027.csv",
    "B1": "Belgian Pro League 2026-2027.csv",
    "P1": "Portuguese Primeira Liga 2026-2027.csv",
    "T1": "Turkish Super Lig 2026-2027.csv",
    "G1": "Greek Super League 2026-2027.csv",
    "SC0": "Scottish Premiership 2026-2027.csv",
}

UCL_HISTORY = "UCL 2025/26"
UCL_QUALIFYING_HISTORY = "UCL 2026/27 Qualifying"
DOMESTIC_DIR = "Liga Domestik 2026-2027"
UCL_DIR = "UCL"
OUTPUT_DIR = "Dataset Gabungan"
UCL_HISTORY_FILE = "ucl_2025_26.csv"
UCL_CURRENT_FILE = "ucl_2026_27.csv"
UCL_TEAMS_FILE = "ucl_2026_27_teams.csv"
UCL_TEAM_COUNT = 36

UCL_MATCHDAYS = [
    date(2026, 9, 16),
    date(2026, 9, 30),
    date(2026, 10, 21),
    date(2026, 11, 4),
    date(2026, 11, 25),
    date(2026, 12, 9),
    date(2027, 1, 20),
    date(2027, 1, 28),
]

SOURCE_COLUMNS = ("Date", "HomeTeam", "AwayTeam", "FTHG", "FTAG")
OUTPUT_COLUMNS = ["date", "home", "away", "home_goals", "away_goals", "competition"]


def _names(series: pd.Series) -> pd.Series:
    return canonicalize_series(series)


def load_league(path: Path, competition: str) -> pd.DataFrame:
    frame = pd.read_csv(path, encoding="utf-8-sig", usecols=list(SOURCE_COLUMNS))
    frame = frame.rename(
        columns={
            "Date": "date",
            "HomeTeam": "home",
            "AwayTeam": "away",
            "FTHG": "home_goals",
            "FTAG": "away_goals",
        }
    )
    frame["date"] = pd.to_datetime(frame["date"], format="%d/%m/%Y")
    frame["home"] = _names(frame["home"])
    frame["away"] = _names(frame["away"])
    frame["home_goals"] = frame["home_goals"].astype("Int64")
    frame["away_goals"] = frame["away_goals"].astype("Int64")
    frame["competition"] = competition
    return frame[OUTPUT_COLUMNS]


def load_ucl_history(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path, encoding="utf-8-sig")
    frame.columns = [str(column).strip() for column in frame.columns]
    frame = frame.rename(
        columns={
            "Date": "date",
            "Home Team": "home",
            "Away Team": "away",
            "Result": "result",
        }
    )
    frame["date"] = pd.to_datetime(frame["date"], format="%d/%m/%Y %H:%M")
    score = frame["result"].astype(str).str.extract(r"^\s*(\d+)\s*-\s*(\d+)\s*$")
    frame["home_goals"] = pd.to_numeric(score[0], errors="coerce").astype("Int64")
    frame["away_goals"] = pd.to_numeric(score[1], errors="coerce").astype("Int64")
    bad = frame[["home_goals", "away_goals"]].isna().any(axis=1)
    if bad.any():
        raise SystemExit(f"{int(bad.sum())} hasil UCL tidak bisa dibaca di {path}")
    frame["home"] = _names(frame["home"])
    frame["away"] = _names(frame["away"])
    frame["competition"] = UCL_HISTORY
    return frame[OUTPUT_COLUMNS]


def load_ucl_teams(path: Path) -> list[str]:
    frame = pd.read_csv(path, encoding="utf-8-sig")
    teams = sorted(set(_names(frame["team_name"])))
    if len(teams) != UCL_TEAM_COUNT:
        raise SystemExit(
            f"Daftar tim UCL berisi {len(teams)} klub, seharusnya {UCL_TEAM_COUNT}"
        )
    return teams


def load_ucl_current(path: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load 2026/27 UCL League Phase fixtures/results and played qualifying matches."""
    frame = pd.read_csv(path, encoding="utf-8-sig")
    frame.columns = [str(column).strip() for column in frame.columns]
    frame["date"] = pd.to_datetime(frame["date"])
    frame["home"] = _names(frame["home"])
    frame["away"] = _names(frame["away"])
    frame["home_goals"] = pd.to_numeric(frame["home_goals"], errors="coerce").astype("Int64")
    frame["away_goals"] = pd.to_numeric(frame["away_goals"], errors="coerce").astype("Int64")

    phase = frame["phase"].astype(str).str.strip().str.lower()
    league_df = frame[phase.eq("league")].copy()
    league_df["competition"] = "UCL"
    league_teams = set(league_df["home"]) | set(league_df["away"])
    if len(league_df) != 144 or len(league_teams) != UCL_TEAM_COUNT:
        raise SystemExit(
            f"Data League Phase di {path} harus memuat 144 laga dan {UCL_TEAM_COUNT} tim "
            f"(ditemukan {len(league_df)} laga, {len(league_teams)} tim)"
        )

    qualifying_df = frame[phase.eq("qualifying")].dropna(
        subset=["home_goals", "away_goals"]
    ).copy()
    qualifying_df["competition"] = UCL_QUALIFYING_HISTORY
    return league_df[OUTPUT_COLUMNS], qualifying_df[OUTPUT_COLUMNS]


def build_ucl_schedule(teams: list[str], seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rounds = balance_home_games(circle_rounds(teams, len(UCL_MATCHDAYS)), rng)

    rows: list[dict[str, object]] = []
    for matchday, pairs in zip(UCL_MATCHDAYS, rounds):
        for home, away in pairs:
            rows.append(
                {
                    "date": pd.Timestamp(matchday),
                    "home": home,
                    "away": away,
                    "home_goals": pd.NA,
                    "away_goals": pd.NA,
                    "competition": "UCL",
                }
            )

    frame = pd.DataFrame(rows)
    frame["home_goals"] = frame["home_goals"].astype("Int64")
    frame["away_goals"] = frame["away_goals"].astype("Int64")
    return frame[OUTPUT_COLUMNS]


def build(data_dir: Path, seed: int) -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    for code, competition in LEAGUES.items():
        path = data_dir / DOMESTIC_DIR / LEAGUE_FILES[code]
        if not path.exists():
            legacy_path = data_dir / DOMESTIC_DIR / f"{code}.csv"
            if legacy_path.exists():
                path = legacy_path
            else:
                raise SystemExit(
                    f"File liga tidak ditemukan: {path} (atau {legacy_path})"
                )
        frames.append(load_league(path, competition))

    history_path = data_dir / UCL_DIR / UCL_HISTORY_FILE
    current_path = data_dir / UCL_DIR / UCL_CURRENT_FILE
    teams_path = data_dir / UCL_DIR / UCL_TEAMS_FILE
    if not history_path.exists():
        raise SystemExit(f"File histori UCL tidak ditemukan: {history_path}")

    frames.append(load_ucl_history(history_path))
    if current_path.exists():
        league_df, qualifying_df = load_ucl_current(current_path)
        if not qualifying_df.empty:
            frames.append(qualifying_df)
        frames.append(league_df)
    else:
        if not teams_path.exists():
            raise SystemExit(f"Daftar tim UCL tidak ditemukan: {teams_path}")
        frames.append(build_ucl_schedule(load_ucl_teams(teams_path), seed))

    matches = pd.concat(frames, ignore_index=True)
    return matches.sort_values(
        ["date", "competition", "home"], ignore_index=True
    )


BACKTEST_DIR = "Liga Domestik 2025-2026"
BACKTEST_OUT = "backtest_2025_26.csv"
BACKTEST_KNOWN_MATCHDAYS = 5
BACKTEST_COLUMNS = OUTPUT_COLUMNS + ["actual_home_goals", "actual_away_goals"]


def build_backtest(data_dir: Path) -> tuple[pd.DataFrame, pd.Timestamp]:
    """Dataset 'pura-pura berada setelah MD5' untuk UCL 2025/26.

    - Laga domestik 2025/26 dipotong pada tanggal terakhir MD5 (tanpa kebocoran).
    - Laga UCL league phase MD1-MD5 memuat skor; MD6-MD8 dikosongkan agar
      disimulasikan. Skor aktualnya disimpan terpisah di kolom ``actual_*``
      hanya untuk pembanding setelah prediksi selesai.
    """
    history = pd.read_csv(data_dir / UCL_DIR / UCL_HISTORY_FILE, encoding="utf-8-sig")
    history.columns = [str(column).strip() for column in history.columns]
    history["round"] = pd.to_numeric(history["Round Number"], errors="coerce")
    history = history[history["round"].between(1, 8)].copy()
    history["date"] = pd.to_datetime(history["Date"], format="%d/%m/%Y %H:%M")
    score = history["Result"].astype(str).str.extract(r"^\s*(\d+)\s*-\s*(\d+)\s*$")
    history["actual_home_goals"] = pd.to_numeric(score[0]).astype("Int64")
    history["actual_away_goals"] = pd.to_numeric(score[1]).astype("Int64")
    history["home"] = _names(history["Home Team"])
    history["away"] = _names(history["Away Team"])
    history["competition"] = "UCL"

    known = history["round"] <= BACKTEST_KNOWN_MATCHDAYS
    cutoff = history.loc[known, "date"].max().normalize()
    history["home_goals"] = history["actual_home_goals"].where(known, pd.NA)
    history["away_goals"] = history["actual_away_goals"].where(known, pd.NA)

    frames: list[pd.DataFrame] = [history[BACKTEST_COLUMNS]]
    for code, competition in LEAGUES.items():
        name = LEAGUE_FILES[code].replace("2026-2027", "2025-2026")
        path = data_dir / BACKTEST_DIR / name
        if not path.exists():
            raise SystemExit(f"File backtest tidak ditemukan: {path}")
        league = load_league(path, competition)
        league = league[league["date"] <= cutoff].copy()
        league["actual_home_goals"] = league["home_goals"]
        league["actual_away_goals"] = league["away_goals"]
        frames.append(league[BACKTEST_COLUMNS])

    matches = pd.concat(frames, ignore_index=True)
    matches = matches.sort_values(["date", "competition", "home"], ignore_index=True)
    return matches, cutoff


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", default="data", help="Folder dataset")
    parser.add_argument("--out", default="data/Dataset Gabungan/matches.csv", help="Output CSV")
    parser.add_argument("--seed", type=int, default=20262027, help="Seed jadwal UCL")
    args = parser.parse_args()

    data_dir = Path(args.data_dir)
    out = Path(args.out)
    backup = out.parent / "matches_sample.csv"

    if out.exists() and not backup.exists():
        shutil.copy2(out, backup)
        print(f"Menyimpan dataset contoh ke {backup}")

    matches = validate_matches(build(data_dir, args.seed))

    out.parent.mkdir(parents=True, exist_ok=True)
    matches.to_csv(out, index=False, na_rep="")

    summary = dataset_summary(matches)
    print(f"Wrote {len(matches)} matches to {out}")
    print(
        f"  domestik: {summary['domestic']} | UCL 2026/27: {summary['ucl']} "
        f"({summary['ucl_played']} dimainkan, {summary['ucl_remaining']} sisa) "
        f"| histori UCL: {summary['ucl_history']}"
    )
    print(
        f"  tim UCL: {summary['teams']} | liga domestik: {summary['competitions']} "
        f"| laga dimainkan: {summary['played']}"
    )
    print(f"  data terakhir: {summary['last_played']}")

    domestic = matches[matches["competition"].isin(LEAGUES.values())]
    appearances = pd.concat([domestic["home"], domestic["away"]]).value_counts()
    ucl = matches[matches["competition"].eq("UCL")]
    ucl_teams = sorted(set(ucl["home"]) | set(ucl["away"]))
    without_domestic = [team for team in ucl_teams if appearances.get(team, 0) == 0]
    if without_domestic:
        print(f"  tanpa data domestik ({len(without_domestic)}): "
              + ", ".join(without_domestic))

    played_teams = set(
        matches.dropna(subset=["home_goals", "away_goals"])["home"]
    ) | set(matches.dropna(subset=["home_goals", "away_goals"])["away"])
    without_any = [team for team in ucl_teams if team not in played_teams]
    if without_any:
        print(
            f"  tanpa satu pun laga ({len(without_any)}): "
            + ", ".join(without_any)
            + " - rating memakai shrinkage"
        )

    backtest, cutoff = build_backtest(data_dir)
    backtest_out = out.parent / BACKTEST_OUT
    backtest.to_csv(backtest_out, index=False, na_rep="")
    bt_ucl = backtest[backtest["competition"].eq("UCL")]
    bt_known = bt_ucl.dropna(subset=["home_goals", "away_goals"])
    bt_domestic = backtest[backtest["competition"].isin(LEAGUES.values())]
    bt_appear = pd.concat([bt_domestic["home"], bt_domestic["away"]]).value_counts()
    bt_teams = sorted(set(bt_ucl["home"]) | set(bt_ucl["away"]))
    print(f"Wrote {len(backtest)} backtest matches to {backtest_out}")
    print(
        f"  cut-off: {cutoff.date()} | UCL diketahui: {len(bt_known)} "
        f"| UCL disembunyikan: {len(bt_ucl) - len(bt_known)} | domestik: {len(bt_domestic)} "
        f"| tim UCL: {len(bt_teams)}"
    )
    bt_no_dom = [team for team in bt_teams if bt_appear.get(team, 0) == 0]
    if bt_no_dom:
        print(f"  backtest tanpa data domestik ({len(bt_no_dom)}): " + ", ".join(bt_no_dom))


if __name__ == "__main__":
    main()
