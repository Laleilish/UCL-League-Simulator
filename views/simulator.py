"""Simulator page: dataset upload plus all model settings."""

from __future__ import annotations

import io

import streamlit as st
import streamlit.components.v1 as components

from core.pipeline import (
    DataValidationError,
    ModelRun,
    Settings,
    dataset_summary,
    load_matches,
)
from ui.components import (
    chip_row,
    format_date_id,
    int_id,
    metric_card,
    metric_grid,
    note,
    number,
    section_header,
)
from ui.state import (
    DATA_PATH,
    get_sim_matches,
    reset_sim_dataset,
    set_sim_matches,
)
from ui.tables import render_ratings_table

_TEMPLATE_CSV = (
    "date,home,away,home_goals,away_goals,competition\n"
    "2026-08-15,Arsenal,Chelsea,2,1,Premier League\n"
    "2025-09-16,Real Madrid,Liverpool,3,1,UCL 2025/26\n"
    "2026-09-15,Bayern Munich,Inter,2,0,UCL\n"
    "2026-09-16,Barcelona,Paris Saint-Germain,,,UCL\n"
)


def _show_upload_error(error: object) -> None:
    if isinstance(error, DataValidationError):
        st.error("Dataset ditolak. Perbaiki hal berikut lalu unggah lagi.")
        for issue in error.issues:
            st.markdown(f"- {issue}")
    elif error:
        st.error(str(error))


def _apply_pending_upload() -> bool:
    """Validate and apply pending uploaded CSV when user submits the form."""
    pending = st.session_state.get("sim_pending_file")
    if pending is None:
        if get_sim_matches() is None:
            st.session_state["sim_upload_error"] = (
                "Unggah dataset CSV terlebih dahulu sebelum menjalankan simulasi."
            )
            return False
        return True

    name, raw = pending
    try:
        matches = load_matches(io.BytesIO(raw))
    except (DataValidationError, Exception) as exc:  # noqa: BLE001
        st.session_state["sim_upload_error"] = exc
        st.session_state["sim_matches"] = None
        st.session_state["sim_dataset_label"] = None
        return False

    set_sim_matches(matches, f"Unggahan · {name}")
    st.session_state["sim_upload_error"] = None
    return True


def _settings_form(settings: Settings) -> None:
    sim_options = [1_000, 2_500, 5_000, 10_000, 25_000, 50_000, 100_000]
    current_sims = (
        settings.n_sims if settings.n_sims in sim_options else 10_000
    )

    with st.form("simulator_settings"):
        top_left, top_right = st.columns([2.2, 1.0], vertical_alignment="center")
        with top_left:
            st.caption(
                "Atur parameter model lalu jalankan ulang simulasi untuk melihat "
                "dampaknya pada tabel kekuatan tim."
            )
        with top_right:
            submitted = st.form_submit_button(
                "Terapkan & jalankan simulasi",
                type="primary",
                width="stretch",
            )

        left, right = st.columns(2)
        with left:
            n_sims = st.select_slider(
                "Jumlah simulasi",
                options=sim_options,
                value=current_sims,
                format_func=int_id,
                help="Lebih banyak simulasi membuat interval kepercayaan lebih sempit.",
            )
            half_life = st.slider(
                "Half-life form (hari)",
                min_value=90,
                max_value=1095,
                step=15,
                value=int(settings.half_life_days),
                help="Laga yang lebih tua diberi bobot eksponensial yang lebih kecil.",
            )
            domestic_weight = st.slider(
                "Bobot liga domestik",
                min_value=0.05,
                max_value=1.0,
                step=0.05,
                value=float(settings.domestic_weight),
                help="Laga UCL selalu berbobot 1,0 sebagai penghubung antarliga.",
            )
        with right:
            seed = st.number_input(
                "Seed acak",
                min_value=0,
                max_value=2_000_000_000,
                value=int(settings.seed),
                step=1,
                help="Seed yang sama dan parameter yang sama menghasilkan hasil identik.",
            )
            home_mode = st.radio(
                "Home advantage",
                options=("auto", "manual"),
                index=0 if settings.home_advantage_mode == "auto" else 1,
                format_func=lambda value: (
                    "Estimasi dari data" if value == "auto" else "Atur manual"
                ),
                horizontal=True,
            )
            manual_home = st.slider(
                "Nilai home advantage",
                min_value=0.80,
                max_value=1.60,
                step=0.01,
                value=float(settings.home_advantage),
                help=(
                    "Hanya dipakai jika mode manual dipilih. Mode estimasi "
                    "memakai nilai yang dihitung dari data."
                ),
            )

        with st.expander("Pengaturan lanjutan"):
            shrinkage = st.slider(
                "Shrinkage rating",
                min_value=0,
                max_value=20,
                step=1,
                value=int(settings.shrinkage),
                help=(
                    "Semakin besar, rating tim dengan sedikit laga makin ditarik "
                    "ke nilai prior."
                ),
            )
            use_uefa_priors = st.checkbox(
                "Gunakan prior koefisien UEFA",
                value=bool(settings.use_uefa_priors),
                help=(
                    "Mengalibrasi level liga (UEFA Association) dan rekam jejak Eropa "
                    "(UEFA Club Coefficient) agar dominasi liga lokal tidak mengalahkan "
                    "tim dari liga yang lebih kompetitif."
                ),
            )
            uefa_assoc_strength = st.slider(
                "Bobot koefisien liga UEFA",
                min_value=0.0,
                max_value=1.2,
                step=0.05,
                value=float(settings.uefa_assoc_strength),
                help="Seberapa kuat perbedaan level liga UEFA memengaruhi prior rating.",
            )
            uefa_club_strength = st.slider(
                "Bobot koefisien klub UEFA",
                min_value=0.0,
                max_value=1.2,
                step=0.05,
                value=float(settings.uefa_club_strength),
                help="Seberapa kuat koefisien 5 musim klub UEFA memengaruhi prior rating.",
            )

    if submitted:
        try:
            updated = Settings(
                n_sims=int(n_sims),
                seed=int(seed),
                half_life_days=float(half_life),
                domestic_weight=float(domestic_weight),
                shrinkage=float(shrinkage),
                home_advantage_mode=str(home_mode),
                home_advantage=float(manual_home),
                use_uefa_priors=bool(use_uefa_priors),
                uefa_assoc_strength=float(uefa_assoc_strength),
                uefa_club_strength=float(uefa_club_strength),
            )
        except ValueError as exc:
            st.error(str(exc))
        else:
            st.session_state["sim_settings"] = updated
            if _apply_pending_upload():
                st.session_state["scroll_to_ratings"] = True
            else:
                st.session_state["scroll_to_ratings"] = False
            st.rerun()


def render(model: ModelRun | None, error: Exception | None) -> None:
    section_header(
        "Simulator",
        "Kontrol model",
        "Unggah dataset khusus Simulator dan atur parameter. Dataset unggahan hanya "
        "berlaku di halaman Simulator tanpa mengubah data halaman lain.",
    )

    matches = get_sim_matches()
    summary = dataset_summary(matches) if matches is not None else None

    if summary:
        metric_grid(
            [
                metric_card(
                    "Dataset aktif",
                    str(summary["matches"]),
                    st.session_state.get("sim_dataset_label", "—"),
                ),
                metric_card(
                    "Laga dimainkan",
                    str(summary["played"]),
                    (
                        f"UCL {summary['ucl_played']} · domestik "
                        f"{summary['played'] - summary['ucl_played'] - summary['ucl_history']}"
                        f" · histori {summary['ucl_history']}"
                    ),
                ),
                metric_card(
                    "Jadwal UCL tersisa",
                    str(summary["ucl_remaining"]),
                    f"data per {format_date_id(summary['last_played'])}",
                ),
                metric_card(
                    "Tim UCL",
                    str(summary["teams"]),
                    f"{summary['competitions']} liga domestik",
                ),
            ]
        )

    _show_upload_error(st.session_state.get("sim_upload_error"))
    if error is not None:
        st.error(f"Simulasi belum bisa dijalankan: {error}")

    st.write("")
    dataset_col, action_col = st.columns([2.2, 1.0], vertical_alignment="bottom")
    with dataset_col:
        uploaded = st.file_uploader(
            "Unggah dataset CSV",
            type=["csv"],
            key=f"sim_uploader_{st.session_state.get('sim_uploader_key', 0)}",
            help=(
                "Kolom wajib: date, home, away, home_goals, away_goals, "
                "competition. Kosongkan gol untuk laga yang belum dimainkan. "
                "Pakai competition = UCL untuk laga musim ini dan UCL 2025/26 "
                "untuk histori rating."
            ),
        )
        if uploaded is not None:
            st.session_state["sim_pending_file"] = (uploaded.name, uploaded.getvalue())
        elif st.session_state.get("sim_pending_file") is not None:
            reset_sim_dataset()
            st.rerun()
    with action_col:
        if DATA_PATH.exists():
            st.download_button(
                "Unduh dataset bawaan",
                data=DATA_PATH.read_bytes(),
                file_name="matches.csv",
                mime="text/csv",
                width="stretch",
            )
        st.download_button(
            "Unduh template",
            data=_TEMPLATE_CSV,
            file_name="template_dataset.csv",
            mime="text/csv",
            width="stretch",
        )

    st.write("")
    _settings_form(
        st.session_state.get("sim_settings", st.session_state.get("settings", Settings()))
    )

    if model is not None and error is None:
        with st.container(key="sim_results"):
            chip_row(
                [
                    f"{int_id(model.n_sims)} simulasi",
                    f"seed {model.settings.seed}",
                    f"half-life {int(model.settings.half_life_days)} hari",
                    f"bobot domestik {number(model.settings.domestic_weight, 2)}",
                    f"shrinkage {model.settings.shrinkage:g}",
                    (
                        f"prior UEFA ({number(model.settings.uefa_assoc_strength, 2)} / "
                        f"{number(model.settings.uefa_club_strength, 2)})"
                        if model.settings.use_uefa_priors
                        else "prior UEFA nonaktif"
                    ),
                    f"home advantage ×{number(model.ratings.home_advantage, 3)}",
                ]
            )

            metric_grid(
                [
                    metric_card(
                        "Waktu jalan",
                        f"{number(model.duration_seconds, 2)} s",
                        f"{int_id(model.n_sims)} simulasi",
                    ),
                    metric_card(
                        "Rata-rata gol dasar",
                        f"μ = {number(model.ratings.mu, 2)}",
                        "per tim per laga",
                    ),
                    metric_card(
                        "Home advantage",
                        f"×{number(model.ratings.home_advantage, 2)}",
                        "dipakai di simulasi",
                    ),
                    metric_card(
                        "Laga dipakai",
                        str(model.ratings.matches_used),
                        f"rating {len(model.ratings.teams)} tim",
                    ),
                ]
            )

            section_header(
                "Kekuatan tim",
                "Rating kekuatan tim",
                "Diurutkan dari rasio kekuatan bersih (Serang ÷ Bertahan). "
                "Nilai bertahan lebih besar berarti pertahanan lebih lemah.",
                anchor_id="rating-kekuatan-tim",
            )
            render_ratings_table(model.ratings.to_frame())
            st.caption(
                "Rating di-shrink ke prior koefisien UEFA (asosiasi + klub) agar "
                "dominasi liga lokal dan tim dengan sedikit laga tetap terkalibrasi."
            )

        if st.session_state.pop("scroll_to_ratings", False):
            components.html(
                """
                <script>
                (function () {
                    var target = window.parent.document.getElementById("rating-kekuatan-tim");
                    if (target) {
                        target.scrollIntoView({ behavior: "smooth", block: "start" });
                    }
                })();
                </script>
                """,
                height=0,
            )
    else:
        st.session_state["scroll_to_ratings"] = False

    if model is not None and model.n_sims >= 50_000:
        note(
            f"Simulasi {int_id(model.n_sims)} memakan waktu lebih lama. "
            "Turunkan jumlah simulasi untuk eksplorasi cepat."
        )
