"""About page: developer team, course lecturer, and project credits."""

from __future__ import annotations

import base64
from functools import lru_cache
from html import escape
from pathlib import Path
from stat import S_ISREG

import streamlit as st

from ui.components import initials

DEV_PHOTO_DIR = Path(__file__).resolve().parent.parent / "assets" / "depelover"
_IMAGE_MIME: dict[str, str] = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}

LECTURER_INFO: dict[str, str] = {
    "name": "Dr. Muh Asriadi AM, M.Pd.",
    "badge": "Dosen Pengampu",
    "email": "muhasriadi@upi.edu",
    "linkedin": "https://www.linkedin.com/in/dr-muh-asriadi-034a1019b/",
    "id_label": "MATA KULIAH · PROBABILITAS & STATISTIKA",
    "title": "Pembimbing Proyek Probabilitas dan Statistika",
    "description": (
        "Membimbing penerapan model Poisson, simulasi Monte Carlo, dan uji "
        "chi-square dalam pengembangan SiKupingBesar. Turut meninjau metode "
        "dan interpretasi hasil agar sesuai dengan prinsip probabilitas dan statistika."
    ),
    "department": "Program Studi Teknik Informatika · Fakultas Ilmu Komputer",
    "photo": "",
}

DEVELOPERS: tuple[dict[str, str], ...] = (
    {
        "name": "Febriansyah Nugraha",
        "id_label": "TIM INTI · 01",
        "role": "Simulasi & Pemodelan Statistik",
        "description": (
            "Mengembangkan model kekuatan serangan dan pertahanan tim serta "
            "simulasi Monte Carlo. Mengolah performa terkini tim dan memeriksa "
            "konsistensi data pertandingan sebagai dasar perhitungan."
        ),
        "cohort": "Probabilitas & Statistika",
        "modules": "core/ratings.py · core/simulate.py · core/pipeline.py",
        "accent": "#FFB800",
        "photo": "febri.png",
        "github": "https://github.com/Laleilish",
        "email": "nfebri622@gmail.com",
    },
    {
        "name": "Ilyassa Putra",
        "id_label": "TIM INTI · 02",
        "role": "Desain Antarmuka & Pengalaman Pengguna",
        "description": (
            "Merancang tampilan bertema Liga Champions dengan navigasi yang "
            "mudah digunakan. Mengembangkan tabel, kartu kandidat juara, dan "
            "pengaturan simulasi agar informasi lebih mudah dipahami."
        ),
        "cohort": "Probabilitas & Statistika",
        "modules": "views/dashboard.py · views/tabel.py · views/simulator.py · ui/",
        "accent": "#E09E00",
        "photo": "ilyas.png",
        "github": "https://github.com/IlyassaPutra-png",
        "email": "ilyasputra6071@gmail.com",
    },
    {
        "name": "Raden Hamizan Rizky Kusuma",
        "id_label": "TIM INTI · 03",
        "role": "Analisis & Validasi Model",
        "description": (
            "Mengembangkan analisis pertemuan antartim dan mengevaluasi hasil "
            "simulasi melalui hukum bilangan besar, uji chi-square, dan skor Brier. "
            "Menyusun dokumentasi metode agar proses perhitungan mudah diikuti."
        ),
        "cohort": "Probabilitas & Statistika",
        "modules": "views/head_to_head.py · views/statistik.py · views/metodologi.py · core/stats.py",
        "accent": "#C68A00",
        "photo": "raden.png",
        "github": "https://github.com/hamizanraden",
        "email": "hamizanraden@gmail.com",
    },
)


def _avatar_svg(label: str, is_lecturer: bool = False) -> str:
    """Render a stylized academic/developer portrait tile in SiKupingBesar colours."""
    safe = escape(label)
    if is_lecturer:
        return (
            '<div class="ucl-ab-lec-photo" aria-hidden="true">'
            '<svg viewBox="0 0 160 172" xmlns="http://www.w3.org/2000/svg">'
            "<defs>"
            '<linearGradient id="lecBg" x1="0" y1="0" x2="1" y2="1">'
            '<stop offset="0%" stop-color="#261D02"/>'
            '<stop offset="100%" stop-color="#1A1400"/>'
            "</linearGradient>"
            '<radialGradient id="lecGlow" cx="78%" cy="20%" r="55%">'
            '<stop offset="0%" stop-color="rgba(255,184,0,0.38)"/>'
            '<stop offset="100%" stop-color="rgba(255,184,0,0)"/>'
            "</radialGradient>"
            "</defs>"
            '<rect width="160" height="172" rx="16" fill="url(#lecBg)"/>'
            '<rect width="160" height="172" rx="16" fill="url(#lecGlow)"/>'
            '<circle cx="80" cy="64" r="27" fill="#FFB800" opacity="0.92"/>'
            '<path d="M34 156 C34 122 54 106 80 106 C106 106 126 122 126 156 Z" fill="#FFF4D2" opacity="0.22"/>'
            '<path d="M52 156 L68 114 L80 132 L92 114 L108 156 Z" fill="#FFB800" opacity="0.28"/>'
            f'<text x="80" y="72" text-anchor="middle" fill="#1A1400" font-family="Inter,Segoe UI,sans-serif" font-weight="800" font-size="20">{safe}</text>'
            "</svg>"
            "</div>"
        )
    return (
        '<div class="ucl-ab-dev-photo" aria-hidden="true">'
        '<svg viewBox="0 0 68 68" xmlns="http://www.w3.org/2000/svg">'
        "<defs>"
        '<linearGradient id="devBg" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0%" stop-color="#FFF3CC"/>'
        '<stop offset="100%" stop-color="#F5E6B8"/>'
        "</linearGradient>"
        "</defs>"
        '<rect width="68" height="68" rx="14" fill="url(#devBg)"/>'
        '<circle cx="56" cy="12" r="18" fill="rgba(255,184,0,0.25)"/>'
        '<circle cx="34" cy="26" r="12.5" fill="#1A1400"/>'
        '<path d="M14 64 C14 48 22 42 34 42 C46 42 54 48 54 64 Z" fill="#1A1400" opacity="0.88"/>'
        f'<text x="34" y="30" text-anchor="middle" fill="#FFB800" font-family="Inter,Segoe UI,sans-serif" font-weight="800" font-size="10">{safe}</text>'
        "</svg>"
        "</div>"
    )


@lru_cache(maxsize=16)
def _read_image_data_uri(
    path: Path, mime: str, mtime_ns: int, ctime_ns: int, size: int
) -> str:
    """Read and base64-encode a local portrait image keyed by file metadata."""
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def _photo_data_uri(filename: str | None) -> str | None:
    """Return a cached data URI for a portrait inside DEV_PHOTO_DIR, or None."""
    if not filename:
        return None
    path = DEV_PHOTO_DIR / filename
    mime = _IMAGE_MIME.get(path.suffix.lower())
    if not mime:
        return None
    try:
        file_stat = path.stat()
        if not S_ISREG(file_stat.st_mode):
            return None
        return _read_image_data_uri(
            path,
            mime,
            file_stat.st_mtime_ns,
            file_stat.st_ctime_ns,
            file_stat.st_size,
        )
    except OSError:
        return None


def _avatar_html(
    name: str,
    label: str,
    photo: str | None = None,
    is_lecturer: bool = False,
) -> str:
    """Render a portrait photo when available, otherwise fall back to an SVG tile."""
    uri = _photo_data_uri(photo)
    if uri:
        photo_class = "ucl-ab-lec-photo" if is_lecturer else "ucl-ab-dev-photo"
        return f'<div class="{photo_class}"><img src="{uri}" alt="{escape(name)}" loading="lazy" /></div>'
    return _avatar_svg(label, is_lecturer=is_lecturer)


def _github_icon_svg() -> str:
    return (
        '<svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">'
        '<path d="M12 .75a11.25 11.25 0 0 0-3.558 21.922c.563.104.768-.244.768-.542 '
        '0-.267-.01-.975-.015-1.914-3.13.68-3.791-1.509-3.791-1.509-.512-1.3-1.25-1.646-1.25-1.646 '
        '-1.022-.7.078-.686.078-.686 1.13.08 1.724 1.16 1.724 1.16 '
        '1.005 1.722 2.638 1.225 3.28.937.102-.728.393-1.225.715-1.507 '
        '-2.499-.284-5.126-1.25-5.126-5.565 0-1.23.44-2.233 1.16-3.02 '
        '-.117-.285-.503-1.43.11-2.98 0 0 .945-.303 3.094 1.154a10.8 10.8 0 0 1 5.625 0 '
        'c2.148-1.457 3.092-1.154 3.092-1.154.614 1.55.228 2.695.112 2.98 '
        '.722.787 1.158 1.79 1.158 3.02 0 4.327-2.63 5.278-5.137 5.557 '
        '.404.349.765 1.034.765 2.084 0 1.504-.014 2.718-.014 3.087 '
        '0 .3.203.65.774.54A11.252 11.252 0 0 0 12 .75Z"/>'
        "</svg>"
    )


def _mail_icon_svg() -> str:
    return (
        '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" '
        'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="2" y="4" width="20" height="16" rx="3"></rect>'
        '<path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7"></path>'
        "</svg>"
    )


def _external_icon_svg() -> str:
    return (
        '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" '
        'stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"></path>'
        '<polyline points="15 3 21 3 21 9"></polyline>'
        '<line x1="10" y1="14" x2="21" y2="3"></line>'
        "</svg>"
    )


def about_cards_html(
    lecturer: dict[str, str] = LECTURER_INFO,
    developers: tuple[dict[str, str], ...] = DEVELOPERS,
) -> str:
    """Build the full reference-inspired About page HTML with Mahasiswa above Dosen Pengampu."""
    header_html = (
        '<div class="ucl-ab-hero">'
        '<div class="ucl-ab-eyebrow-row">'

        '<span class="ucl-ab-version">v1.0.0 &middot; TA 2026/2027</span>'
        "</div>"
        '<h1 class="ucl-ab-title">Di Balik SiKupingBesar</h1>'
        '<p class="ucl-ab-lede">'
        "SiKupingBesar dikembangkan oleh tiga mahasiswa sebagai proyek mata kuliah "
        "Probabilitas dan Statistika dengan bimbingan dosen pengampu. Aplikasi ini "
        "menggunakan model Poisson dan simulasi Monte Carlo untuk mengeksplorasi "
        "peluang hasil pertandingan dan perjalanan tim di Liga Champions."
        "</p>"
        "</div>"
        '<hr class="ucl-ab-divider" />'
    )

    # 1. MAHASISWA PENGEMBANG (placed FIRST as requested)
    dev_cards: list[str] = []
    for dev in developers:
        name = dev["name"]
        badge_letters = initials(name)
        contact_links: list[str] = []
        if dev.get("github"):
            contact_links.append(
                f'<a class="ucl-ab-icon-btn" href="{escape(dev["github"])}" '
                f'target="_blank" rel="noopener noreferrer" title="GitHub {escape(name)}" '
                f'aria-label="GitHub {escape(name)}">{_github_icon_svg()}</a>'
            )
        if dev.get("email"):
            contact_links.append(
                f'<a class="ucl-ab-icon-btn" href="mailto:{escape(dev["email"])}" '
                f'title="Email {escape(name)}" aria-label="Email {escape(name)}">{_mail_icon_svg()}</a>'
            )
        dev_cards.append(
            '<div class="ucl-ab-dev-card">'
            '<div class="ucl-ab-dev-head">'
            f"{_avatar_html(name, badge_letters, photo=dev.get('photo'), is_lecturer=False)}"
            '<span class="ucl-ab-dev-id">Tim Inti</span>'
            "</div>"
            f'<h3 class="ucl-ab-dev-name">{escape(name)}</h3>'
            '<div class="ucl-ab-role-wrap">'
            f'<span class="ucl-ab-role-pill">{escape(dev["role"])}</span>'
            "</div>"
            '<div class="ucl-ab-dev-foot">'
            f'<span class="ucl-ab-cohort">{escape(dev["cohort"])}</span>'
            '<div class="ucl-ab-icon-group">'
            f'{"".join(contact_links)}'
            "</div></div></div>"
        )

    students_section = (
        '<div class="ucl-ab-sec-bar">'
        '<div class="ucl-ab-sec-left">'
        '<h2 class="ucl-ab-sec-title">Develover</h2>'
        f'<span class="ucl-ab-count">{len(developers)}</span>'
        "</div>"
        '<span class="ucl-ab-sec-sub">Perancangan dan Pengembangan Aplikasi</span>'
        "</div>"
        f'<div class="ucl-ab-dev-grid">{"".join(dev_cards)}</div>'
    )

    # 2. DOSEN PENGAMPU (placed BELOW Mahasiswa Pengembang as requested)
    lec_name = lecturer["name"]
    lec_initials = initials(lec_name)
    lecturer_section = (
        '<div class="ucl-ab-sec-bar is-spaced">'
        '<div class="ucl-ab-sec-left">'
        '<h2 class="ucl-ab-sec-title">Dosen Pengampu</h2>'
        "</div>"
        '<span class="ucl-ab-sec-sub">Bimbingan Akademik dan Metodologi</span>'
        "</div>"
        '<div class="ucl-ab-lec-card">'
        f"{_avatar_html(lec_name, lec_initials, photo=lecturer.get('photo'), is_lecturer=True)}"
        '<div class="ucl-ab-lec-body">'
        '<div class="ucl-ab-lec-badges">'
        f'<span class="ucl-ab-lec-pill">{escape(lecturer["badge"])}</span>'
        f'<span class="ucl-ab-lec-nidn">{escape(lecturer["id_label"])}</span>'
        "</div>"
        f'<h3 class="ucl-ab-lec-name">{escape(lec_name)}</h3>'
        f'<div class="ucl-ab-lec-title">{escape(lecturer["title"])}</div>'
        f'<p class="ucl-ab-lec-desc">{escape(lecturer["description"])}</p>'
        '<div class="ucl-ab-lec-foot">'
        f'<span class="ucl-ab-lec-dept">{escape(lecturer["department"])}</span>'
        '<div class="ucl-ab-lec-actions">'
        f'<a class="ucl-ab-btn-light" href="mailto:{escape(lecturer["email"])}">{_mail_icon_svg()}<span>Email Akademik</span></a>'
        f'<a class="ucl-ab-btn-dark" href="{escape(lecturer["linkedin"])}" target="_blank" rel="noopener noreferrer"><span>LinkedIn</span>{_external_icon_svg()}</a>'
        "</div></div></div></div>"
    )

    # 3. TEKNOLOGI & LISENSI FOOTER BANNER
    tech_section = (
        '<div class="ucl-ab-tech-bar">'
        '<div class="ucl-ab-tech-text">'
        '<h3 class="ucl-ab-tech-title">Teknologi &amp; Tujuan Pengembangan</h3>'
        '<p class="ucl-ab-tech-sub">'
        "Dikembangkan dengan Python, Streamlit, NumPy, SciPy, pandas, dan Plotly "
        "sebagai sarana pembelajaran penerapan probabilitas dan statistika dalam sepak bola."
        "</p>"
        "</div>"
        '<div class="ucl-ab-tech-actions">'
        '<span class="ucl-ab-btn-light"><span>Poisson &amp; Monte Carlo</span></span>'
        '<span class="ucl-ab-btn-dark"><span>Dokumentasi Teknis</span></span>'
        "</div></div>"
    )

    return f'<div class="ucl-ab-wrap">{header_html}{students_section}{lecturer_section}{tech_section}</div>'


def render() -> None:
    st.markdown(about_cards_html(), unsafe_allow_html=True)
