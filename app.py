"""SiKupingBesar entry point: theme, navbar, and page routing."""

from __future__ import annotations

import streamlit as st

from core.pipeline import DataValidationError, ModelRun
from ui.components import render_footer
from ui.navbar import render_navbar
from ui.state import get_model, get_sim_model, init_state
from ui.theme import configure_page, inject_css
from views import about, dashboard, head_to_head, metodologi, simulator, statistik, tabel


def _render_error(error: Exception | None) -> None:
    st.error("Halaman belum bisa ditampilkan karena dataset atau model bermasalah.")
    if isinstance(error, DataValidationError):
        for issue in error.issues:
            st.markdown(f"- {issue}")
    elif error is not None:
        st.write(str(error))
    with st.expander("Detail teknis"):
        if error is not None:
            st.exception(error)
    st.info(
        "Buka halaman Simulator untuk memuat dataset yang valid atau memakai "
        "kembali dataset bawaan."
    )


def _footer(model: ModelRun | None) -> None:
    render_footer(model.latest_played if model is not None else None)


def main() -> None:
    configure_page()
    inject_css()
    init_state()
    page = render_navbar()

    with st.container(key="page"):
        if page == "Simulator":
            model, error = get_sim_model()
            simulator.render(model, error)
        elif page == "About":
            model, _ = get_model()
            about.render()
        elif page == "Metodologi":
            model, _ = get_model()
            metodologi.render()
        else:
            model, error = get_model()
            if model is None:
                _render_error(error)
            elif page == "Dashboard":
                dashboard.render(model)
            elif page == "Tabel":
                tabel.render(model)
            elif page == "Head-to-Head":
                head_to_head.render(model)
            elif page == "Statistik":
                statistik.render(model)
            else:
                dashboard.render(model)

        _footer(model)


if __name__ == "__main__":
    main()
