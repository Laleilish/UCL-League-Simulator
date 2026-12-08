"""Methodology: formulas, assumptions, and limitations, written for assessment."""

from __future__ import annotations

import streamlit as st

from ui.components import note, section_header


def render() -> None:
    section_header(
        "Metodologi",
        "Transparansi model",
        "Semua rumus, asumsi, dan keterbatasan yang dipakai SiKupingBesar.",
    )

    st.markdown(
        """
SiKupingBesar memprediksi peluang juara Liga Champions dengan **simulasi Monte
Carlo**. Kekuatan menyerang dan bertahan tiap tim diestimasi dari hasil laga
liga domestik dan UCL, lalu sisa musim dimainkan ribuan kali dengan jumlah gol
yang dibangkitkan dari distribusi Poisson.
        """
    )

    left, right = st.columns(2)
    with left:
        st.subheader("Model gol")
        st.markdown(
            "Jumlah gol tiap tim dalam satu laga dimodelkan sebagai variabel acak "
            "Poisson:"
        )
        st.latex(r"G_{home} \sim \mathrm{Poisson}(\lambda_{home}), \quad " r"G_{away} \sim \mathrm{Poisson}(\lambda_{away})")
        st.latex(
            r"\lambda_{home} = \mu \cdot H \cdot a_{home} \cdot d_{away}"
        )
        st.latex(
            r"\lambda_{away} = \mu \cdot a_{away} \cdot d_{home}"
        )
        st.markdown(
            r"""
- $\mu$ adalah rata-rata gol dasar per tim per laga.
- $H$ adalah home advantage.
- $a_i$ adalah kekuatan menyerang tim $i$.
- $d_i$ adalah kelemahan bertahan tim $i$; nilai lebih besar berarti pertahanan lebih lemah.
            """
        )
    with right:
        st.subheader("Estimasi parameter")
        st.markdown(
            "Parameter diestimasi dengan iterasi maximum likelihood berbobot. "
            "Bobot tiap laga menurun secara eksponensial dan dibedakan menurut "
            "kompetisi:"
        )
        st.latex(
            r"w_i = 0{,}5^{\,\text{umur}_i / \text{half-life}} \times "
            r"\begin{cases} 1 & \text{UCL} \\ w_{dom} & \text{liga domestik} \end{cases}"
        )
        st.markdown(
            "Shrinkage Bayesian menarik rating ke prior koefisien UEFA (asosiasi "
            "liga & rekam jejak klub) sehingga dominasi liga lokal dan tim "
            "dengan sedikit laga tetap terkalibrasi:"
        )
        st.latex(
            r"\hat{a}_i = \frac{\sum_j w_j g_{ij} + k \, a_{0,i}}"
            r"{\sum_j w_j (\lambda_{ij}/a_i) + k}, \quad "
            r"a_{0,i} = \sqrt{s_i}, \quad d_{0,i} = \frac{1}{\sqrt{s_i}}"
        )
        st.markdown(
            "Rumus yang sama dipakai untuk $\\hat{d}_i$ dengan target $d_{0,i}$. "
            "Prior $s_i$ menggabungkan **UEFA Association Coefficient** (level "
            "kompetisi liga) dan **UEFA Club Coefficient** (rekam jejak Eropa "
            "5 musim). Nilai $k$ dan bobot prior dapat diatur di halaman Simulator."
        )

    st.subheader("Alur simulasi Monte Carlo")
    st.markdown(
        r"""
1. Hitung klasemen awal (poin, selisih gol, dan gol dicetak) dari seluruh laga UCL yang sudah dimainkan (MD1–5) dengan menggunakan aturan poin standar UEFA (*menang = 3, seri = 1, kalah = 0*) sebagai titik awal yang identik untuk seluruh $N$ simulasi.
2. Simulasikan skor setiap laga sisa League Phase (MD6–8) sebanyak $N$ kali secara serentak dengan menggunakan distribusi **Poisson** berparameter. Parameter distribusi ditentukan berdasarkan kekuatan serangan dan pertahanan masing-masing tim, faktor keuntungan bermain di kandang (home advantage), serta rata-rata dari generator acak, agar hasil simulasi dapat direproduksi. Hasil setiap pertandingan kemudian digunakan untuk memperbarui poin, selisih gol, dan jumlah gol yang dicetak oleh masing-masing tim.
3. Urutkan klasemen akhir League Phase untuk ke-36 tim pada tiap simulasi dengan menggunakan aturan *tiebreak* berjenjang: **poin → selisih gol → jumlah gol dicetak → undian acak seragam** (jika ketiganya masih sama persis), lalu catat tim yang finis di **Top 8** dan **Top 24**.
4. Tentukan peserta 16 Besar lewat babak Playoff (peringkat 1–8 lolos otomatis; peringkat 9–24 berpasangan cermin: 9 vs 24, 10 vs 23, …, 16 vs 17 dengan tim unggulan menjadi tuan rumah di leg kedua) **dengan menggunakan** simulasi **Poisson dua leg** (memakai *home advantage* $H$ di masing-masing leg kandang) lalu membandingkan **agregat gol**; jika agregat imbang, pemenang ditentukan lewat **undian 50:50** sebagai aproksimasi perpanjangan waktu dan adu penalti.
5. Mensimulasikan babak gugur hingga Final. Babak 16 Besar, Perempat Final, dan Semifinal menggunakan mekanisme Poisson dua leg dengan penentuan pemenang berdasarkan agregat gol dan undian 50:50 jika imbang. Final menggunakan Poisson satu leg di tempat netral tanpa home advantage, dengan undian 50:50 apabila skor berakhir imbang.
6. Hitung peluang lolos tiap tahap dan metrik ringkasan (Top 24, Top 8, 16 Besar, Perempat Final, Semifinal, Final, Juara, serta rata-rata poin & posisi) **dengan menggunakan** **frekuensi relatif Monte Carlo** ($\hat{p} = \text{jumlah simulasi lolos} / N$) dan **nilai ekspektasi empiris**, lalu ukur ketidakpastian peluang juara dengan **interval kepercayaan Wilson 95%**.
        """
    )

    st.subheader("Interval kepercayaan dan validasi")
    col_ci, col_chi, col_brier = st.columns(3)
    with col_ci:
        st.markdown("**Wilson 95%** untuk peluang juara:")
        st.latex(
            r"\frac{\hat{p} + \frac{z^2}{2n} \pm "
            r"z\sqrt{\frac{\hat{p}(1-\hat{p})}{n} + \frac{z^2}{4n^2}}}"
            r"{1 + \frac{z^2}{n}}"
        )
    with col_chi:
        st.markdown("**Uji Chi-square** kecocokan gol dengan Poisson:")
        st.latex(
            r"\chi^2 = \sum_{k} \frac{(O_k - E_k)^2}{E_k}"
        )
        st.caption("Derajat bebas = jumlah bin − 1 − 1 parameter μ.")
    with col_brier:
        st.markdown("**Brier score** 1X2 (semakin kecil semakin baik):")
        st.latex(
            r"BS = \frac{1}{N}\sum_{i=1}^{N}\sum_{k=1}^{3}(p_{ik} - o_{ik})^2"
        )
        st.caption("Nilai acuan seragam adalah 0,667.")

    st.subheader("Konsep mata kuliah yang diterapkan")
    st.markdown(
        """
| Konsep | Penerapan di aplikasi |
| --- | --- |
| Distribusi Poisson | Model jumlah gol tiap tim per laga |
| Variabel acak dan nilai ekspektasi | Rata-rata poin dan posisi hasil simulasi |
| Monte Carlo dan Law of Large Numbers | Mesin simulasi dan grafik konvergensi |
| Estimasi proporsi dan interval kepercayaan | Peluang juara dengan CI Wilson 95% |
| Distribusi gabungan dan independensi | Matriks skor Head-to-Head |
| Uji hipotesis (Chi-square) | Menguji kecocokan gol dengan Poisson |
| Evaluasi probabilistik | Brier score 1X2 |
        """
    )

    st.subheader("Asumsi")
    st.markdown(
        """
- Gol kedua tim dalam satu laga saling independen.
- Kekuatan tim dianggap tetap selama sisa musim; hanya bobot form saat
  estimasi yang berubah.
- Laga yang lebih lama diberi bobot lebih kecil, dan laga UCL lebih berat
  daripada liga domestik.
- Playoff, 16 besar, perempat final, dan semifinal disederhanakan menjadi
  bracket dua leg standar.
- Jika agregat knockout imbang, peluang lolos dibagi 50:50.
- Final dianggap dimainkan di tempat netral tanpa home advantage.
        """
    )

    st.subheader("Keterbatasan")
    st.markdown(
        """
- Tidak ada data cedera, skorsing, transfer, rotasi pemain, atau motivasi.
- Kekuatan antarliga dihubungkan oleh histori laga UCL serta dikalibrasi oleh
  prior Bayesian dari koefisien asosiasi dan koefisien klub UEFA; pada
  backtest 2025/26, hanya koefisien asosiasi pra-2025/26 (2021/22–2024/25)
  yang dipakai dan snapshot koefisien klub 2026/27 dinonaktifkan agar bebas
  kebocoran data.
- Asumsi Poisson tidak selalu cocok untuk sepak bola; uji Chi-square
  ditampilkan agar penyimpangan terlihat.
- Brier score bersifat **in-sample**, jadi cenderung optimistis. Backtest
  walk-forward per matchday adalah pengembangan lanjutan.
- Bracket knockout tidak persis sama dengan aturan seeding resmi UEFA.
- Angka adalah peluang, bukan jaminan hasil.
        """
    )

    st.subheader("Reproduksibilitas dan data")
    st.markdown(
        """
Simulasi memakai `numpy.random.default_rng(seed)`. Seed dan parameter yang sama
menghasilkan tabel identik. Data dibaca dari CSV dengan kolom `date`, `home`,
`away`, `home_goals`, `away_goals`, dan `competition`; dataset harus memuat
tepat 36 tim UCL. Dataset bawaan menggabungkan 11 liga domestik 2026/27
(1.221 laga), **189 laga UCL 2025/26** dan **90 laga kualifikasi UCL 2026/27**
sebagai histori rating, **144 laga League Phase UCL 2026/27** (90 laga MD1–MD5
aktual yang sudah dimainkan dan 54 laga MD6–MD8 yang disimulasikan) dari
`data/UCL/ucl_2026_27.csv`, serta dua tabel **koefisien UEFA**
(`data/UEFA/uefa_association_coefficients_2025_26.csv` dan
`data/UEFA/uefa_club_coefficients_2026_27.csv`). Hasil historis UCL, kualifikasi,
MD1–MD5, dan prior koefisien UEFA dipakai bersama untuk mengkalibrasi kekuatan
antarliga. Dataset dibangun ulang dengan `build_dataset.py` dari file di
subfolder `data/` (Liga Domestik, UCL, UEFA).
        """
    )
    note(
        "Model dipisahkan dari tampilan di folder core/ agar bisa diuji tanpa "
        "Streamlit. Semua pengaturan dapat diubah di halaman Simulator dan "
        "langsung dipakai oleh halaman lain."
    )
