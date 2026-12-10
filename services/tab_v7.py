"""Tab 7 — Screener BSJP Tepat Sasaran v7 + perbandingan langsung dengan Rumus v6."""
from datetime import datetime
import pandas as pd
import streamlit as st
from services import screener_v7 as v7
from services import ui_theme as ui


@st.cache_data(ttl=300, show_spinner=False)
def _hitung_v7(_stempel, df_hasil):
    return v7.hitung_tab7(df_hasil)


def render_tab_v7(df_hasil, daftar_rumus_v6):
    st.markdown("## 🎯 Screener BSJP Tepat Sasaran v7")
    st.caption(
        f"Versi {v7.VERSI_V7} — lapisan penyaringan tambahan DI ATAS 9 rumus lama (tidak mengubah tab mana pun). "
        "Skor komposit = 40% teknikal + 30% fundamental (PER/PBV/Piotroski/EPS/RS) + 20% likuiditas + 10% net asing. "
        "🔒 Tab ini hanya MEMBACA — tidak pernah membeli/menjual/mengubah portofolio."
    )

    stempel = str(df_hasil["Terakhir Update"].iloc[0]) if (not df_hasil.empty and "Terakhir Update" in df_hasil.columns) else "kosong"
    df_v7_semua = _hitung_v7(stempel, df_hasil)

    if df_v7_semua.empty:
        st.info("Data kosong — tidak ada kandidat yang bisa dihitung.")
        return

    with st.expander("🛠️ Panel Filter Tepat Sasaran", expanded=True):
        c1, c2, c3, c4 = st.columns(4)
        min_skor = c1.slider("⭐ Skor Komposit Minimal", 0, 100, 60, 5, key="v7_min_skor")
        min_harga = c2.number_input("⬇️ Harga Min (Rp)", 0, 1_000_000, 50, 50, key="v7_min_harga")
        max_harga = c3.number_input("⬆️ Harga Maks (Rp)", 0, 10_000_000, 0, 500, key="v7_max_harga", help="0 = tanpa batas atas")
        pilihan_kat = c4.multiselect("🏢 Kategori", sorted(df_v7_semua["Kategori"].dropna().unique()), key="v7_kategori")

        c5, c6, c7, c8 = st.columns(4)
        minta_likuid = c5.checkbox("💧 Wajib Likuid (> 1 Miliar)", value=True, key="v7_likuid")
        tolak_gorengan = c6.checkbox("🚫 Tolak Gorengan Sepi", value=True, key="v7_no_gorengan")
        per_maks = c7.number_input("💰 PER Maksimal (x)", 0, 500, 30, 5, key="v7_per",
                                   help="0 = tanpa filter PER. Saham rugi (PER negatif) lolos hanya jika skor ≥ 70")
        pbv_maks = c8.number_input("📚 PBV Maksimal (x)", 0, 100, 5, 1, key="v7_pbv", help="0 = tanpa filter PBV")

        c9, c10, c11, _ = st.columns(4)
        min_pio = c9.slider("🧮 Piotroski F-Score Min", 0, 9, 0, 1, key="v7_pio", help="0 = tanpa filter. Skor 7-9 = fundamental kuat")
        hanya_beli = c10.checkbox("🎯 Hanya Rekomendasi BELI", value=False, key="v7_beli")
        top_n = c11.selectbox("Tampilkan Top", [10, 15, 20, 30, 50], index=1, key="v7_topn")

    df_v7_hasil = v7.filter_tepat_sasaran(
        df_v7_semua, min_skor=min_skor, min_harga=min_harga, max_harga=max_harga,
        minta_likuid=minta_likuid, tolak_gorengan=tolak_gorengan,
        per_maks=per_maks, pbv_maks=pbv_maks, min_piotroski=min_pio,
    )
    if pilihan_kat and "Kategori" in df_v7_hasil.columns:
        df_v7_hasil = df_v7_hasil[df_v7_hasil["Kategori"].isin(pilihan_kat)]
    if hanya_beli:
        df_v7_hasil = df_v7_hasil[df_v7_hasil["Rekomendasi"].astype(str).str.contains("BELI", na=False)]

    st.markdown("---")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("🎯 Kandidat Lolos", f"{len(df_v7_hasil)}", delta=f"dari {len(df_v7_semua)} saham", delta_color="off")
    if not df_v7_hasil.empty:
        m2.metric("⭐ Skor Tertinggi", f"{df_v7_hasil['Skor Komposit'].max():.1f}", delta=str(df_v7_hasil.iloc[0]["Ticker"]), delta_color="off")
        m3.metric("💰 Nilai Tx Tertinggi", ui.format_singkat_rp(df_v7_hasil["Nilai Tx (Rp)"].max()))
        m4.metric("📊 Rata-rata Skor", f"{df_v7_hasil['Skor Komposit'].mean():.1f}")

    st.markdown("### 🏆 Hasil Screening Tepat Sasaran")
    if df_v7_hasil.empty:
        st.info("Tidak ada saham yang lolos semua filter. Longgarkan slider/kriteria di atas.")
    else:
        df_tampil = df_v7_hasil.head(top_n).copy()
        kolom_tampil = [c for c in [
            "Ticker", "Harga (Rp)", "Change (%)", "Skor Komposit", "Skor Teknikal",
            "Skor Fundamental", "Skor Likuiditas", "Net Asing", "PER (x)", "PBV (x)",
            "Piotroski", "Kategori", "Valuasi", "Likuiditas", "Kelas Transaksi",
            "Rekomendasi", "Nilai Tx (Rp)",
        ] if c in df_tampil.columns]
        df_tampil = df_tampil[kolom_tampil]

        fmt_v7 = {}
        if "Harga (Rp)" in df_tampil:
            fmt_v7["Harga (Rp)"] = ui.format_angka
        if "Change (%)" in df_tampil:
            fmt_v7["Change (%)"] = ui.format_pct
        if "Nilai Tx (Rp)" in df_tampil:
            fmt_v7["Nilai Tx (Rp)"] = ui.format_singkat_rp
        for c in ["Skor Komposit", "Skor Teknikal", "Skor Fundamental", "Skor Likuiditas", "Net Asing"]:
            if c in df_tampil:
                fmt_v7[c] = lambda v: f"{v:.1f}" if isinstance(v, (int, float)) and pd.notna(v) else "-"
        for c in ["PER (x)", "PBV (x)"]:
            if c in df_tampil:
                fmt_v7[c] = lambda v: f"{v:.2f}" if pd.notna(v) else "-"

        def warnai_skor(v):
            if isinstance(v, (int, float)) and pd.notna(v):
                if v >= 75:
                    return "background-color:#14532d;color:#fff;font-weight:700"
                if v >= 60:
                    return "background-color:#166534;color:#fff"
                if v >= 45:
                    return "background-color:#713f12;color:#fff"
                return "background-color:#7f1d1d;color:#fff"
            return ""

        kolom_skor = [c for c in ["Skor Komposit", "Skor Teknikal", "Skor Fundamental", "Skor Likuiditas", "Net Asing"] if c in df_tampil.columns]
        sty = df_tampil.style.format(fmt_v7)
        if kolom_skor:
            sty = sty.map(warnai_skor, subset=kolom_skor)
        if "Change (%)" in df_tampil.columns:
            sty = sty.map(ui.warna_tabel, subset=["Change (%)"])
        st.dataframe(sty, use_container_width=True, hide_index=True)

        c_dl1, c_dl2 = st.columns(2)
        c_dl1.download_button(
            "📥 Download CSV",
            df_v7_hasil.to_csv(index=False).encode(),
            file_name=f"bsjp_v7_{datetime.now().strftime('%Y%m%d_%H%M')}.csv",
            mime="text/csv",
            key="v7_dl_csv",
        )
        with c_dl2:
            daftar_t = df_tampil["Ticker"].tolist()
            st.code("\n".join(daftar_t), language="text")
            st.caption(f"Top {len(daftar_t)} ticker — salin manual untuk dipaste ke tab lain.")

    st.markdown("---")
    st.markdown("### 🔀 Perbandingan dengan 9 Rumus Lama")
    st.caption("Ticker v7 yang JUGA muncul di salah satu 9 rumus BSJP = sinyal konfirmasi ganda (paling kuat).")
    semua_rumus_lama = set()
    for i in range(1, 10):
        df_r = daftar_rumus_v6.get(i, pd.DataFrame())
        if not df_r.empty:
            semua_rumus_lama.update(df_r["Ticker"].astype(str).str.upper())
    if semua_rumus_lama and not df_v7_hasil.empty:
        df_v7_hasil = df_v7_hasil.copy()
        df_v7_hasil["_dobel"] = df_v7_hasil["Ticker"].isin(semua_rumus_lama)
        n_dobel = int(df_v7_hasil["_dobel"].sum())
        st.markdown(f"🔀 **{n_dobel} dari {len(df_v7_hasil)}** kandidat v7 juga lolos 9 rumus BSJP (konfirmasi ganda).")
        kolom_dobel = [c for c in ["Ticker", "Harga (Rp)", "Skor Komposit", "Rekomendasi", "_dobel"] if c in df_v7_hasil.columns]
        with st.expander(f"📋 Lihat {n_dobel} kandidat konfirmasi ganda", expanded=(0 < n_dobel <= 15)):
            st.dataframe(
                df_v7_hasil[df_v7_hasil["_dobel"]][kolom_dobel].style.format(
                    {"Harga (Rp)": ui.format_angka, "Skor Komposit": lambda v: f"{v:.1f}"}
                ),
                use_container_width=True, hide_index=True,
            )
    else:
        st.info("Tidak ada kandidat v7 yang overlap dengan 9 rumus BSJP saat ini.")

    st.markdown("---")
    st.markdown(f"### 📊 Sebaran Skor Komposit (semua {len(df_v7_semua)} saham)")
    st.bar_chart(df_v7_semua["Skor Komposit"].clip(0, 100).round(0).astype(int).value_counts().sort_index())
