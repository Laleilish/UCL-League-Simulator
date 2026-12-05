"""Backtest out-of-sample: prediksi UCL 2025/26 dari kondisi setelah MD5.

Model hanya melihat data hingga cut-off (laga domestik dan UCL MD1-MD5). Skor
MD6-MD8 dikosongkan pada input dan hanya dipakai sebagai pembanding setelah
prediksi selesai, sehingga tidak ada kebocoran data (data leakage).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as scipy_stats

from core.pipeline import ModelRun, Settings, run_pipeline, validate_matches
from core.stats import BrierResult, brier_score

ACTUAL_COLUMNS = ("actual_home_goals", "actual_away_goals")
DEFAULT_BACKTEST_PATH = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "Dataset Gabungan"
    / "backtest_2025_26.csv"
)


@dataclass
class BacktestResult:
    cutoff: date
    run: ModelRun
    table: pd.DataFrame
    hidden_matches: int
    known_matches: int
    top8_hits: int
    top24_hits: int
    brier_top8: float
    brier_top24: float
    baseline_top8: float
    baseline_top24: float
    spearman: float
    points_mae: float
    match_brier: BrierResult | None

    @property
    def top8_accuracy(self) -> float:
        return self.top8_hits / 8.0

    @property
    def top24_accuracy(self) -> float:
        return self.top24_hits / 24.0


def load_backtest_frame(path: str | Path = DEFAULT_BACKTEST_PATH) -> pd.DataFrame:
    frame = pd.read_csv(path)
    missing = [column for column in ACTUAL_COLUMNS if column not in frame.columns]
    if missing:
        raise ValueError(f"Kolom backtest tidak ditemukan: {', '.join(missing)}")
    return frame


def split_backtest(frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Pisahkan input model (tanpa skor masa depan) dan skor aktual UCL."""
    actual = frame[frame["competition"].astype(str).str.upper().eq("UCL")][
        ["date", "home", "away", *ACTUAL_COLUMNS]
    ].copy()
    actual["date"] = pd.to_datetime(actual["date"])
    model_input = frame.drop(columns=list(ACTUAL_COLUMNS))
    return model_input, actual


def actual_table(actual: pd.DataFrame) -> pd.DataFrame:
    """Klasemen league phase aktual (poin, selisih gol, gol)."""
    stats: dict[str, dict[str, float]] = {}
    for row in actual.itertuples(index=False):
        hg = int(row.actual_home_goals)
        ag = int(row.actual_away_goals)
        for team, gf, ga in ((row.home, hg, ag), (row.away, ag, hg)):
            entry = stats.setdefault(team, {"points": 0, "gf": 0, "ga": 0})
            entry["gf"] += gf
            entry["ga"] += ga
            entry["points"] += 3 if gf > ga else (1 if gf == ga else 0)
    table = pd.DataFrame(
        [
            {
                "team": team,
                "actual_points": int(v["points"]),
                "actual_gd": int(v["gf"] - v["ga"]),
                "actual_gf": int(v["gf"]),
            }
            for team, v in stats.items()
        ]
    )
    table = table.sort_values(
        ["actual_points", "actual_gd", "actual_gf", "team"],
        ascending=[False, False, False, True],
        ignore_index=True,
    )
    table["actual_position"] = np.arange(1, len(table) + 1)
    return table


def run_backtest(
    frame: pd.DataFrame, settings: Settings | None = None
) -> BacktestResult:
    settings = settings or Settings()
    model_input, actual = split_backtest(frame)
    clean = validate_matches(model_input)

    ucl = clean[clean["competition"].eq("UCL")]
    hidden_mask = ucl["home_goals"].isna() & ucl["away_goals"].isna()
    if not hidden_mask.any():
        raise ValueError("Backtest tidak memiliki laga UCL yang disembunyikan")
    cutoff = ucl.loc[~hidden_mask, "date"].max().date()

    leaked = clean[
        clean["home_goals"].notna() & (clean["date"].dt.date > cutoff)
    ]
    if not leaked.empty:
        raise ValueError(
            f"{len(leaked)} laga setelah cut-off {cutoff} memuat skor (kebocoran data)"
        )

    run = run_pipeline(clean, settings)
    truth = actual_table(actual)
    table = run.table[["team", "top8", "top24", "avg_points", "avg_position"]].merge(
        truth, on="team", how="left"
    )
    table["actual_top8"] = (table["actual_position"] <= 8).astype(float)
    table["actual_top24"] = (table["actual_position"] <= 24).astype(float)
    table["pred_top8"] = table["top8"] / 100.0
    table["pred_top24"] = table["top24"] / 100.0
    table = table.sort_values("avg_position", ignore_index=True)

    predicted_top8 = set(table.nlargest(8, "pred_top8")["team"])
    predicted_top24 = set(table.nlargest(24, "pred_top24")["team"])
    actual_top8 = set(table.loc[table["actual_top8"] == 1.0, "team"])
    actual_top24 = set(table.loc[table["actual_top24"] == 1.0, "team"])

    rate8 = float(table["actual_top8"].mean())
    rate24 = float(table["actual_top24"].mean())
    spearman = float(
        scipy_stats.spearmanr(table["avg_points"], table["actual_points"]).statistic
    )

    hidden_actual = actual.merge(
        ucl.loc[hidden_mask, ["date", "home", "away"]], on=["date", "home", "away"]
    )
    hidden_for_brier = hidden_actual.rename(
        columns={"actual_home_goals": "home_goals", "actual_away_goals": "away_goals"}
    )[["home", "away", "home_goals", "away_goals"]]
    match_brier = (
        brier_score(hidden_for_brier, run.ratings) if not hidden_for_brier.empty else None
    )

    return BacktestResult(
        cutoff=cutoff,
        run=run,
        table=table,
        hidden_matches=int(hidden_mask.sum()),
        known_matches=int((~hidden_mask).sum()),
        top8_hits=len(predicted_top8 & actual_top8),
        top24_hits=len(predicted_top24 & actual_top24),
        brier_top8=float(((table["pred_top8"] - table["actual_top8"]) ** 2).mean()),
        brier_top24=float(((table["pred_top24"] - table["actual_top24"]) ** 2).mean()),
        baseline_top8=rate8 * (1.0 - rate8),
        baseline_top24=rate24 * (1.0 - rate24),
        spearman=spearman,
        points_mae=float((table["avg_points"] - table["actual_points"]).abs().mean()),
        match_brier=match_brier,
    )

