"""Reusable HTML cards and formatting helpers (all text is escaped)."""

from __future__ import annotations

from datetime import date, datetime
from html import escape
from pathlib import Path

import streamlit as st

from ui.logos import app_mark_data_uri, team_badge_html
from ui.theme import inter_font_face_css

TEMPLATE_DIR = Path(__file__).parent / "templates"

MONTHS_ID = {
    1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr", 5: "Mei", 6: "Jun",
    7: "Jul", 8: "Agu", 9: "Sep", 10: "Okt", 11: "Nov", 12: "Des",
}


def pct(value: float, digits: int = 1) -> str:
    """Format a percentage with Indonesian decimal comma."""
    return f"{value:.{digits}f}%".replace(".", ",")


def number(value: float, digits: int = 1) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


def int_id(value: int | float) -> str:
    return f"{int(value):,}".replace(",", ".")


def format_date_id(value: date | datetime | None) -> str:
    if value is None:
        return "—"
    if isinstance(value, datetime):
        value = value.date()
    return f"{value.day:02d} {MONTHS_ID[value.month]} {value.year}"


def season_id(value: date | datetime | None) -> str:
    """Return the season label for a date, e.g. 2026/27."""
    if value is None:
        return "—"
    if isinstance(value, datetime):
        value = value.date()
    start = value.year if value.month >= 7 else value.year - 1
    return f"{start}/{(start + 1) % 100:02d}"


def initials(team: str) -> str:
    parts = [part for part in team.replace("-", " ").replace("/", " ").split() if part]
    if not parts:
        return "?"
    letters = "".join(part[0] for part in parts)
    if len(letters) < 2:
        return team[:3].upper()
    return letters[:3].upper()


def hero_html(
    eyebrow: str,
    title: str,
    description: str,
    chips: list[str],
) -> str:
    template = (TEMPLATE_DIR / "hero.html").read_text(encoding="utf-8")
    chip_html = "".join(
        f'<span class="chip">{escape(chip)}</span>' for chip in chips
    )
    return (
        template.replace("/* {{FONT_FACE}} */", inter_font_face_css(), 1)
        .replace("{{EYEBROW}}", escape(eyebrow))
        .replace("{{TITLE}}", escape(title))
        .replace("{{DESCRIPTION}}", escape(description))
        .replace("{{CHIPS}}", chip_html)
    )


def hero(
    eyebrow: str,
    title: str,
    description: str,
    chips: list[str],
) -> None:
    st.iframe(
        hero_html(eyebrow, title, description, chips),
        height=260,
    )


def section_header(
    title: str,
    eyebrow: str = "",
    description: str = "",
    anchor_id: str = "",
) -> None:
    anchor_html = (
        f'<div id="{escape(anchor_id)}" class="ucl-scroll-anchor"></div>'
        if anchor_id
        else ""
    )
    eyebrow_html = (
        f'<span class="ucl-eyebrow">{escape(eyebrow)}</span>' if eyebrow else ""
    )
    description_html = f"<p>{escape(description)}</p>" if description else ""
    st.markdown(
        f'<div class="ucl-section">{anchor_html}{eyebrow_html}<h2>{escape(title)}</h2>'
        f"{description_html}</div>",
        unsafe_allow_html=True,
    )


def metric_card(label: str, value: str, sub: str = "") -> str:
    sub_html = f'<span class="sub">{escape(sub)}</span>' if sub else ""
    return (
        '<div class="ucl-card ucl-kpi">'
        f'<span class="label">{escape(label)}</span>'
        f'<span class="value">{escape(value)}</span>'
        f"{sub_html}</div>"
    )


def metric_grid(cards: list[str]) -> None:
    st.markdown(
        f'<div class="ucl-kpi-grid">{"".join(cards)}</div>',
        unsafe_allow_html=True,
    )


def favorite_card(
    rank: int,
    team: str,
    champion: float,
    ci_low: float,
    ci_high: float,
    final_probability: float,
    semi_probability: float,
) -> str:
    leader = " is-leader" if rank == 1 else ""
    tag = "Favorit juara" if rank == 1 else "Pesaing"
    return (
        f'<div class="ucl-fav{leader}">'
        '<div class="ucl-fav-top">'
        f'<span class="ucl-rank">Peringkat {rank}</span>'
        f'<span class="ucl-fav-tag">{tag}</span>'
        "</div>"
        '<div class="ucl-team">'
        f"{team_badge_html(team, initials(team))}"
        '<div><div class="ucl-team-name">'
        f"{escape(team)}"
        '</div><div class="ucl-team-sub">Peluang juara</div></div>'
        "</div>"
        f'<div class="ucl-fav-value">{pct(champion, 2)}</div>'
        f'<div class="ucl-fav-ci">CI 95%: {pct(ci_low, 2)} – {pct(ci_high, 2)}</div>'
        '<div class="ucl-fav-split">'
        f'<div><span>Final</span><strong>{pct(final_probability)}</strong></div>'
        f'<div><span>Semifinal</span><strong>{pct(semi_probability)}</strong></div>'
        "</div></div>"
    )


def note(text: str) -> None:
    st.markdown(f'<div class="ucl-note">{escape(text)}</div>', unsafe_allow_html=True)


def chip_row(items: list[str], dark: bool = False) -> None:
    css = "ucl-chip dark" if dark else "ucl-chip"
    html = "".join(
        f'<span class="{css}">{escape(item)}</span>' for item in items
    )
    st.markdown(f'<div class="ucl-pill-row">{html}</div>', unsafe_allow_html=True)


def matchup_banner(team_a: str, team_b: str, venue_label: str) -> None:
    badge_a = team_badge_html(team_a, initials(team_a))
    badge_b = team_badge_html(team_b, initials(team_b))
    st.markdown(
        '<div class="ucl-matchup">'
        '<div class="ucl-matchup-side">'
        f"{badge_a}"
        '<div><div class="ucl-matchup-role">Tim A</div>'
        f'<div class="ucl-matchup-name">{escape(team_a)}</div></div>'
        "</div>"
        '<div class="ucl-matchup-vs">'
        "<strong>VS</strong>"
        f"<span>{escape(venue_label)}</span>"
        "</div>"
        '<div class="ucl-matchup-side right">'
        '<div><div class="ucl-matchup-role">Tim B</div>'
        f'<div class="ucl-matchup-name">{escape(team_b)}</div></div>'
        f"{badge_b}"
        "</div>"
        "</div>",
        unsafe_allow_html=True,
    )


def footer_html(latest_played: date | datetime | None = None) -> str:
    """Build the application footer with data sources and statistical formula credits."""
    mark_uri = app_mark_data_uri()
    mark_html = (
        f'<img class="ucl-footer-mark" src="{mark_uri}" alt="" aria-hidden="true" width="44" height="44" />'
        if mark_uri
        else ""
    )
    date_html = (
        f'<span class="ucl-footer-date">Data terakhir: {escape(format_date_id(latest_played))}</span>'
        if latest_played is not None
        else ""
    )
    return (
        '<footer class="ucl-footer" aria-label="Informasi aplikasi dan kredit">'
        '<div class="ucl-footer-top">'
        '<div class="ucl-footer-brand">'
        f"{mark_html}"
        '<span class="ucl-footer-brand-text">'
        "<strong>SiKupingBesar</strong>"
        "<small>UCL League Simulator</small>"
        "</span>"
        "</div>"
        '<div class="ucl-footer-intro">'
        '<p class="ucl-footer-desc">'
        "Proyek mata kuliah Probabilitas dan Statistika untuk simulasi peluang "
        "Liga Champions UEFA format 36 tim dengan model Poisson dan Monte Carlo."
        "</p>"
        '<p class="ucl-footer-stack">'
        "Dibangun dengan Python &middot; Streamlit &middot; NumPy &middot; SciPy "
        "&middot; pandas &middot; Plotly"
        "</p>"
        "</div>"
        "</div>"
        '<div class="ucl-footer-grid">'
        '<div class="ucl-footer-col">'
        '<div class="ucl-footer-heading" role="heading" aria-level="2">Sumber Data</div>'
        '<ul class="ucl-footer-list">'
        "<li>"
        '<a class="ucl-footer-item-title" href="https://www.football-data.co.uk/" '
        'target="_blank" rel="noopener noreferrer">Football-Data.co.uk</a>'
        '<span class="ucl-footer-item-desc">: 11 liga domestik Eropa 2026/27 &middot; 1.221 laga.</span>'
        "</li>"
        "<li>"
        '<span class="ucl-footer-item-title">Histori UCL 2025/26</span>'
        '<span class="ucl-footer-item-desc">: 189 laga league phase hingga final.</span>'
        "</li>"
        "<li>"
        '<span class="ucl-footer-item-title">Peserta &amp; Jadwal UCL 2026/27</span>'
        '<span class="ucl-footer-item-desc">: 36 klub, 144 laga (90 aktual, 54 simulasi).</span>'
        "</li>"
        "</ul>"
        "</div>"
        '<div class="ucl-footer-col">'
        '<div class="ucl-footer-heading" role="heading" aria-level="2">Sumber Rumus &amp; Referensi</div>'
        '<ul class="ucl-footer-list">'
        "<li>"
        '<span class="ucl-footer-item-title">Maher (1982)</span>'
        '<span class="ucl-footer-item-desc">: model gol Poisson serang-bertahan dan home advantage.</span>'
        "</li>"
        "<li>"
        '<span class="ucl-footer-item-title">Dixon &amp; Coles (1997)</span>'
        '<span class="ucl-footer-item-desc">: peluruhan bobot waktu eksponensial untuk form tim.</span>'
        "</li>"
        "<li>"
        '<span class="ucl-footer-item-title">Wilson (1927)</span>'
        '<span class="ucl-footer-item-desc">: interval kepercayaan proporsi 95% (Wilson score).</span>'
        "</li>"
        "<li>"
        '<span class="ucl-footer-item-title">Pearson (1900)</span>'
        '<span class="ucl-footer-item-desc">: uji goodness-of-fit Chi-square distribusi Poisson.</span>'
        "</li>"
        "<li>"
        '<span class="ucl-footer-item-title">Brier (1950)</span>'
        '<span class="ucl-footer-item-desc">: evaluasi probabilitas multikelas Brier score 1X2.</span>'
        "</li>"
        "</ul>"
        "</div>"
        "</div>"
        '<div class="ucl-footer-bottom">'
        '<span class="ucl-footer-meta">'
        "<span>Tim SiKupingBesar</span>"
        '<span class="ucl-footer-sep" aria-hidden="true">&middot;</span>'
        "<span>TA 2026/2027</span>"
        f"{date_html}"
        "</span>"
        '<span class="ucl-footer-disclaimer">Angka adalah estimasi peluang simulasi, bukan jaminan hasil.</span>'
        "</div>"
        "</footer>"
    )


def render_footer(latest_played: date | datetime | None = None) -> None:
    """Render the styled application footer."""
    st.markdown(footer_html(latest_played), unsafe_allow_html=True)
