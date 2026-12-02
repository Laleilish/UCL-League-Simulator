from pathlib import Path

import pandas as pd
import pytest

from core.backtest import actual_table, load_backtest_frame, run_backtest, split_backtest
from core.pipeline import Settings

BACKTEST_PATH = Path(__file__).resolve().parents[1] / "data" / "Dataset Gabungan" / "backtest_2025_26.csv"

pytestmark = pytest.mark.skipif(
    not BACKTEST_PATH.exists(), reason="backtest_2025_26.csv belum dibangun"
)


@pytest.fixture(scope="module")
def frame() -> pd.DataFrame:
    return load_backtest_frame(BACKTEST_PATH)


def test_model_input_has_no_future_information(frame):
    model_input, actual = split_backtest(frame)
    assert not {"actual_home_goals", "actual_away_goals"} & set(model_input.columns)

    model_input = model_input.assign(date=pd.to_datetime(model_input["date"]))
    ucl = model_input[model_input["competition"] == "UCL"]
    known = ucl.dropna(subset=["home_goals", "away_goals"])
    hidden = ucl[ucl["home_goals"].isna()]
    assert len(known) == 90
    assert len(hidden) == 54

    cutoff = known["date"].max()
    scored = model_input.dropna(subset=["home_goals", "away_goals"])
    assert scored["date"].max() <= cutoff
    assert hidden["date"].min() > cutoff
    assert len(actual) == 144


def test_actual_table_covers_36_teams(frame):
    _, actual = split_backtest(frame)
    table = actual_table(actual)
    assert len(table) == 36
    assert table["actual_points"].iloc[0] == 24
    assert table["actual_position"].tolist() == list(range(1, 37))


def test_backtest_runs_and_reports_metrics(frame):
    result = run_backtest(frame, Settings(n_sims=2_000, seed=7))
    assert result.hidden_matches == 54
    assert 0 <= result.top8_hits <= 8
    assert 0 <= result.top24_hits <= 24
    assert result.spearman > 0.5
    assert result.brier_top24 < result.baseline_top24
    assert result.match_brier is not None
    assert result.match_brier.n_matches == 54
