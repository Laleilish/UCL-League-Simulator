from __future__ import annotations

import base64
import csv
import os
from datetime import date
from pathlib import Path

import ui.logos as logos

from ui.components import (
    favorite_card,
    footer_html,
    format_date_id,
    hero_html,
    initials,
    pct,
    season_id,
)
from ui.logos import logo_data_uri, logo_path, team_badge_html
from ui.tables import (
    probability_table_html,
    ratings_table_html,
    standings_table_html,
)
from ui.theme import FONT_PATH, inter_font_face_css
from views.about import about_cards_html
from views.tabel import _display_frame


def test_hero_is_offline_self_contained_and_escapes_input():
    html = hero_html(
        eyebrow="<b>musim</b>",
        title="<script>alert(1)</script>",
        description="Aman & rapi",
        chips=["36 tim", "<img src=x onerror=alert(1)>"],
    )
    assert "cdn.tailwindcss.com" not in html
    assert "<style>" in html
    assert "@font-face" in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "<script>alert(1)</script>" not in html
    assert "&lt;img src=x onerror=alert(1)&gt;" in html
    assert "{{TITLE}}" not in html
    assert "&amp;" in html


def test_theme_and_hero_have_no_external_cdn_links():
    theme_src = (Path(__file__).resolve().parent.parent / "ui" / "theme.py").read_text(
        encoding="utf-8"
    )
    assert "fonts.googleapis.com" not in theme_src
    assert "cdn.tailwindcss.com" not in theme_src
    assert FONT_PATH.is_file()
    assert FONT_PATH.read_bytes()[:4] == b"wOF2"
    font_css = inter_font_face_css()
    assert "data:font/woff2;base64," in font_css


def test_initials():
    assert initials("Paris Saint-Germain") == "PSG"
    assert initials("Ajax") == "AJA"
    assert initials("Bodo/Glimt") == "BG"
    assert initials("FC Copenhagen") == "FC"


def test_percentage_formatting_uses_comma():
    assert pct(12.34) == "12,3%"
    assert pct(0.5, 2) == "0,50%"


def test_indonesian_date():
    assert format_date_id(date(2025, 11, 25)) == "25 Nov 2025"
    assert format_date_id(None) == "—"


def test_season_label():
    assert season_id(date(2026, 11, 8)) == "2026/27"
    assert season_id(date(2027, 1, 28)) == "2026/27"
    assert season_id(date(2026, 5, 30)) == "2025/26"
    assert season_id(None) == "—"


def test_all_ucl_teams_have_local_png_logos():
    teams_csv = Path(__file__).resolve().parent.parent / "data" / "UCL" / "ucl_2026_27_teams.csv"
    with teams_csv.open(encoding="utf-8") as handle:
        teams = [row["team_name"] for row in csv.DictReader(handle)]

    assert len(teams) == 36
    for team in teams:
        path = logo_path(team)
        assert path is not None and path.is_file(), f"Missing logo for {team}"
        uri = logo_data_uri(team)
        assert uri is not None and uri.startswith("data:image/png;base64,")


def test_favorite_card_renders_logo_and_escapes_fallback():
    known_html = favorite_card(1, "Arsenal", 18.5, 17.0, 20.0, 31.0, 48.0)
    assert 'class="ucl-badge has-logo"' in known_html
    assert 'src="data:image/png;base64,' in known_html

    unknown_html = team_badge_html("<Unknown FC>", initials("<Unknown FC>"))
    assert "has-logo" not in unknown_html
    assert "&lt;F" in unknown_html
    assert "<Unknown" not in unknown_html


def test_custom_tables_render_all_teams_and_escape_html(model):
    standings_html = standings_table_html(model.table)
    assert standings_html.count("<tr class=") == 36
    assert "Lolos langsung 16 Besar" in standings_html
    assert "Playoff knockout" in standings_html
    assert "Tersingkir" in standings_html
    assert "\n    " not in standings_html

    view = _display_frame(model, query="", sort_key="Poin")
    prob_html = probability_table_html(view, active_sort="Poin")
    assert prob_html.count("<tr>") - 1 == 36  # minus header row
    assert 'is-sorted">Poin</th>' in prob_html

    empty_html = probability_table_html(view.iloc[0:0], active_sort="Juara")
    assert "Tidak ada tim yang cocok" in empty_html

    ratings_html = ratings_table_html(model.ratings.to_frame())
    assert ratings_html.count("<tr>") - 1 == 36
    assert "Rasio a/d" in ratings_html


def test_about_page_contains_developers_and_lecturer():
    html = about_cards_html()
    assert "Febriansyah Nugraha" in html
    assert "Ilyassa Putra" in html
    assert "Raden Hamizan Rizky Kusuma" in html
    assert "Dosen Pengampu" in html
    assert html.index("Mahasiswa Pengembang") < html.index("Dosen Pengampu")
    assert "\n    " not in html
    assert html.count('<div class="ucl-ab-dev-photo"><img') == 3
    assert html.count('src="data:image/png;base64,') == 4
    assert '<div class="ucl-ab-lec-photo"><img' in html
    assert (
        '<a class="ucl-ab-btn-dark" '
        'href="https://drive.google.com/file/d/1pne4oTw19BYi-hSLuQ2BJvjFb5aWcUnL/view?usp=drive_link"'
        in html
    )
    assert "<span>Dokumentasi Teknis</span>" in html


def test_about_page_falls_back_to_svg_when_photo_missing():
    html = about_cards_html(
        developers=(
            {
                "name": "Tester Tanpa Foto",
                "id_label": "TIM INTI · 99",
                "role": "Penguji",
                "description": "Deskripsi uji.",
                "cohort": "Probabilitas & Statistika",
                "modules": "tests/",
                "photo": "missing.png",
            },
        )
    )
    assert '<div class="ucl-ab-dev-photo" aria-hidden="true"><svg' in html
    assert 'src="data:image/png;base64,' not in html


def test_app_mark_data_uri_reloads_when_file_changes(tmp_path, monkeypatch):
    mark = tmp_path / "logo-app-mark.png"
    monkeypatch.setattr(logos, "APP_MARK_PATH", mark)

    assert logos.app_mark_data_uri() is None

    mark.write_bytes(b"v1-bytes")
    expected_v1 = "data:image/png;base64," + base64.b64encode(b"v1-bytes").decode("ascii")
    assert logos.app_mark_data_uri() == expected_v1

    st = mark.stat()
    mark.write_bytes(b"v2-bytes")
    os.utime(mark, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000))
    expected_v2 = "data:image/png;base64," + base64.b64encode(b"v2-bytes").decode("ascii")
    assert logos.app_mark_data_uri() == expected_v2

    mark.write_bytes(b"v3-longer-bytes")
    expected_v3 = "data:image/png;base64," + base64.b64encode(b"v3-longer-bytes").decode("ascii")
    assert logos.app_mark_data_uri() == expected_v3

    mark.unlink()
    assert logos.app_mark_data_uri() is None


def test_logo_data_uri_reloads_when_file_changes(tmp_path, monkeypatch):
    monkeypatch.setattr(logos, "LOGO_DIR", tmp_path)
    badge = tmp_path / "arsenal.png"

    badge.write_bytes(b"badge-v1")
    expected_v1 = "data:image/png;base64," + base64.b64encode(b"badge-v1").decode("ascii")
    assert logos.logo_data_uri("Arsenal") == expected_v1

    st = badge.stat()
    badge.write_bytes(b"badge-v2")
    os.utime(badge, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000))
    expected_v2 = "data:image/png;base64," + base64.b64encode(b"badge-v2").decode("ascii")
    assert logos.logo_data_uri("Arsenal") == expected_v2


def test_footer_renders_data_and_formula_credits():
    html_with_date = footer_html(latest_played=date(2026, 11, 25))
    assert html_with_date.startswith('<footer class="ucl-footer"')
    assert "\n    " not in html_with_date
    assert "—" not in html_with_date

    # Sumber data
    assert "Football-Data.co.uk" in html_with_date
    assert "https://www.football-data.co.uk/" in html_with_date
    assert "Histori UCL 2025/26" in html_with_date
    assert "Peserta &amp; Jadwal UCL 2026/27" in html_with_date

    # Sumber rumus & referensi
    assert "Maher (1982)" in html_with_date
    assert "Dixon &amp; Coles (1997)" in html_with_date
    assert "Wilson (1927)" in html_with_date
    assert "Pearson (1900)" in html_with_date
    assert "Brier (1950)" in html_with_date

    assert "Data terakhir: 25 Nov 2026" in html_with_date

    html_without_date = footer_html(latest_played=None)
    assert "Data terakhir:" not in html_without_date
    assert "—" not in html_without_date
