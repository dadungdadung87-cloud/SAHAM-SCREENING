"""Tab 1 (Market Overview) dan Tab 2 (Screener Utama)."""
from datetime import datetime
import numpy as np
import pandas as pd
import streamlit as st
from services import ui_theme as ui


def render_tab_market(df_hasil, rejim_pasar):
    st.markdown("### 📊 Ringkasan Pasar IHSG")
    if rejim_pasar:
        _kes = rejim_pasar.get("kesimpulan", "")
        _warna = "#22c55e" if _kes == "RAMAI" else ("#ef4444" if _kes == "HATI-HATI" else "#eab308")
        st.markdown(f"""<div class='bandar-box' style="border-left-color:{_warna}">
        🧭 <b>Rejim Pasar: {_kes}</b> — breadth {rejim_pasar.get('breadth', 0)}
        ({rejim_pasar.get('naik', 0)} naik / {rejim_pasar.get('turun', 0)} turun).
        {'Kondisi pasar mendukung strategi momentum.' if _kes == 'RAMAI' else ('Pasar melemah — perketat disiplin, kecilkan posisi.' if _kes == 'HATI-HATI' else 'Pasar netral, selektif dalam entry.')}
        </div>""", unsafe_allow_html=True)

    df = df_hasil.copy()
    total_saham = len(df)
    saham_naik = len(df[df['Change (%)'] > 0]) if 'Change (%)' in df.columns else 0
    saham_turun = len(df[df['Change (%)'] < 0]) if 'Change (%)' in df.columns else 0
    saham_stagnan = total_saham - saham_naik - saham_turun

    if 'Turnover' not in df.columns:
        if 'Volume' in df.columns and 'Harga (Rp)' in df.columns:
            df['Turnover'] = df['Harga (Rp)'] * df['Volume'] * 100
        else:
            df['Turnover'] = 0

    if saham_naik > (saham_turun * 1.5):
        sentimen_teks, warna_sentimen = "🔥 Sangat Bullish", "#4ade80"
    elif saham_turun > (saham_naik * 1.5):
        sentimen_teks, warna_sentimen = "🩸 Sangat Bearish", "#f87171"
    else:
        sentimen_teks, warna_sentimen = "⚖️ Konsolidasi (Ragu)", "#facc15"

    m1, m2, m3, m4, m5 = st.columns(5)
    m1.markdown(f"<div class='metric-container'><h3>🔍 Total Saham</h3><h2>{total_saham}</h2></div>", unsafe_allow_html=True)
    m2.markdown(f"<div class='metric-container'><h3>🟢 Menguat</h3><h2 style='color: #4ade80;'>{saham_naik}</h2></div>", unsafe_allow_html=True)
    m3.markdown(f"<div class='metric-container'><h3>🔴 Melemah</h3><h2 style='color: #f87171;'>{saham_turun}</h2></div>", unsafe_allow_html=True)
    m4.markdown(f"<div class='metric-container'><h3>⚪ Stagnan</h3><h2 style='color: #94a3b8;'>{saham_stagnan}</h2></div>", unsafe_allow_html=True)
    m5.markdown(f"<div class='metric-container'><h3>🧭 Sentimen Pasar</h3><h3 style='color: {warna_sentimen}; margin-top:5px;'>{sentimen_teks}</h3></div>", unsafe_allow_html=True)

    st.markdown("---")
    c1, c2 = st.columns(2)
    c3, c4 = st.columns(2)

    def render_top_table(df_top, cols, format_dict):
        styler = df_top[cols].style.format(format_dict)
        tabel_warna = styler.map(ui.warna_tabel, subset=['Change (%)']) if hasattr(styler, 'map') else styler.applymap(ui.warna_tabel, subset=['Change (%)'])
        st.dataframe(tabel_warna, use_container_width=True, hide_index=True)

    with c1:
        st.markdown("#### 🔥 Top Gainers")
        if 'Change (%)' in df.columns:
            render_top_table(df.nlargest(10, 'Change (%)'), ['Ticker', 'Harga (Rp)', 'Change (%)'], {'Harga (Rp)': ui.format_angka, 'Change (%)': ui.format_pct})
    with c2:
        st.markdown("#### 🩸 Top Losers")
        if 'Change (%)' in df.columns:
            render_top_table(df.nsmallest(10, 'Change (%)'), ['Ticker', 'Harga (Rp)', 'Change (%)'], {'Harga (Rp)': ui.format_angka, 'Change (%)': ui.format_pct})
    st.markdown("<br>", unsafe_allow_html=True)
    with c3:
        st.markdown("#### 🌊 Top Volume")
        if 'Volume' in df.columns:
            render_top_table(df.nlargest(10, 'Volume'), ['Ticker', 'Harga (Rp)', 'Volume', 'Change (%)'], {'Harga (Rp)': ui.format_angka, 'Volume': ui.format_singkat_vol, 'Change (%)': ui.format_pct})
    with c4:
        st.markdown("#### 💰 Top Value (Turnover)")
        if 'Turnover' in df.columns:
            render_top_table(df.nlargest(10, 'Turnover'), ['Ticker', 'Harga (Rp)', 'Turnover', 'Change (%)'], {'Harga (Rp)': ui.format_angka, 'Turnover': ui.format_singkat_rp, 'Change (%)': ui.format_pct})


def render_tab_screener(df_hasil, master_filters, manual_override_cb):
    def reset_semua_filter():
        for k, info in master_filters.items():
            if f"main_{k}" in st.session_state:
                st.session_state[f"main_{k}"] = info["options"][0]
        st.session_state["pencarian_ticker"] = ""
        st.session_state["pencarian_broker"] = ""
        st.session_state["batas_harga_min"] = 0
        st.session_state["batas_harga_max"] = 0

    grup_filter = [
        ("🏢 Fundamental & Likuiditas", ["Kategori", "Valuasi", "Kelas Transaksi", "Likuiditas", "Likuiditas Harga", "Status Akuisisi", "Status Sentimen"]),
        ("📈 Teknikal Klasik", ["RSI (14D)", "RSI Zone", "MA Signal", "Trend MA (5,20,50)", "MA Cross", "MACD", "Status Stochastic", "Status BB"]),
        ("🎯 Entry, Exit & Risiko", ["Risk/Reward Ratio", "Posisi Entry", "Status Open", "Status Gap", "Sinyal Cuci Barang", "Pola Candle", "Risiko"]),
        ("🕵️ Bandarmologi & Volume", ["Status Bandar", "Tekanan Bandar", "OBV Trend", "Kekuatan A/D", "RVOL (Anomali Vol)", "Karakter Gorengan", "Vol Breakout MA20"]),
        ("🌊 Siklus & Behavior", ["Fase Siklus Bandar", "Kondisi Supply", "Streak Harian", "Kelas Perubahan", "Prediksi Machine Learning", "Total Score", "Rekomendasi"]),
        ("🆕 Filter Baru (Net Asing & Sisir)", ["Pola Sisir", "Net Asing", "Skor Broker Hot"]),
    ]

    with st.expander("🛠️ Buka Panel Filter Lengkap (Dikelompokkan)", expanded=False):
        st.button("🔄 Reset Semua Filter ke Bawaan (Semua)", on_click=reset_semua_filter, use_container_width=True)

        def _render_grup(nama_grup, daftar_key, col_count=3):
            st.markdown(f"**{nama_grup}**")
            cols = st.columns(col_count)
            hasil = {}
            for idx, db_key in enumerate(daftar_key):
                if db_key not in master_filters:
                    continue
                info = master_filters[db_key]
                with cols[idx % col_count]:
                    val_sekarang = st.session_state.get(f"main_{db_key}", info["options"][0])
                    idx_opsi = info["options"].index(val_sekarang) if val_sekarang in info["options"] else 0
                    hasil[db_key] = st.selectbox(info["label"], info["options"], index=idx_opsi, key=f"main_{db_key}", on_change=manual_override_cb)
            return hasil

        st.markdown("---")
        filter_terpilih = {}
        for nama_grup, daftar_key in grup_filter:
            filter_terpilih.update(_render_grup(nama_grup, daftar_key, col_count=3))
            st.markdown("")

    col_search, col_broker, col_min, col_max = st.columns([1.5, 1.5, 1, 1])
    with col_search:
        search_ticker = st.text_input("🔍 Cari Kode Saham", "", placeholder="Contoh: BBCA", key="pencarian_ticker")
    with col_broker:
        search_broker = st.text_input("👤 Cari Kode Broker", "", placeholder="Contoh: MG / YP", key="pencarian_broker")
    with col_min:
        min_price = st.number_input("⬇️ Harga Minimal (Rp)", min_value=0, value=0, step=10, key="batas_harga_min")
    with col_max:
        max_price = st.number_input("⬆️ Harga Maksimal (Rp)", min_value=0, value=0, step=10, key="batas_harga_max")

    df_filtered = df_hasil.copy()
    if search_ticker:
        df_filtered = df_filtered[df_filtered["Ticker"].astype(str).str.contains(search_ticker.upper(), na=False)]
    if search_broker and "Broksum" in df_filtered.columns:
        df_filtered = df_filtered[df_filtered["Broksum"].astype(str).str.contains(search_broker.upper(), na=False)]
    if min_price > 0:
        df_filtered = df_filtered[df_filtered["Harga (Rp)"] >= min_price]
    if max_price > 0:
        df_filtered = df_filtered[df_filtered["Harga (Rp)"] <= max_price]

    match_contains = {
        "Streak Harian": {"Naik Beruntun": "Naik", "Turun Beruntun": "Turun", "Sideways / Stagnan": "Sideways"},
        "Status Gap": {"Gap Up": "Gap Up", "Gap Down": "Gap Down", "Normal": "Normal"},
    }

    for db_key, nilai in filter_terpilih.items():
        if nilai == "Semua":
            continue
        if db_key == "RSI (14D)" and "RSI (14D)" in df_filtered.columns:
            df_filtered = df_filtered[df_filtered["RSI (14D)"] > 50] if "Bullish" in nilai else df_filtered[df_filtered["RSI (14D)"] <= 50]
        elif db_key == "Total Score" and "Total Score" in df_filtered.columns:
            df_filtered = df_filtered[df_filtered["Total Score"] == int(nilai)]
        elif db_key == "Kategori" and nilai == "Mid Cap (Lapis 2) + Small Cap (Lapis 3)" and "Kategori" in df_filtered.columns:
            df_filtered = df_filtered[df_filtered["Kategori"].isin(["Mid Cap (Lapis 2)", "Small Cap (Lapis 3)"])]
        elif db_key == "Vol Breakout MA20" and "Vol Breakout" in df_filtered.columns:
            df_filtered = df_filtered[df_filtered["Vol Breakout"] == nilai]
        elif db_key == "Pola Sisir" and "Pola Sisir" in df_filtered.columns:
            kol = df_filtered["Pola Sisir"].astype(str)
            if nilai == "Pola Sisir (Naik)":
                df_filtered = df_filtered[kol.str.contains("Pola Sisir", na=False) & ~kol.str.contains("Lemah", na=False)]
            elif nilai == "Pola Sisir Lemah":
                df_filtered = df_filtered[kol.str.contains("Lemah", na=False)]
            elif nilai == "Tidak Ada":
                df_filtered = df_filtered[~kol.str.contains("Pola Sisir", na=False)]
        elif db_key == "Net Asing" and "Net Asing (Rp)" in df_filtered.columns:
            _nf = pd.to_numeric(df_filtered["Net Asing (Rp)"], errors="coerce")
            if nilai == "Asing Akumulasi (+)":
                df_filtered = df_filtered[_nf > 0]
            elif nilai == "Asing Distribusi (−)":
                df_filtered = df_filtered[_nf < 0]
            elif nilai == "Netral (0)":
                df_filtered = df_filtered[_nf == 0]
        elif db_key == "Skor Broker Hot" and "Skor Broker" in df_filtered.columns:
            _sb = pd.to_numeric(df_filtered["Skor Broker"], errors="coerce").fillna(0)
            if nilai == "Panas (≥ 3)":
                df_filtered = df_filtered[_sb >= 3]
            elif nilai == "Hangat (≥ 1)":
                df_filtered = df_filtered[_sb >= 1]
            elif nilai == "Ada Aktivitas (> 0)":
                df_filtered = df_filtered[_sb > 0]
        elif db_key == "Likuiditas Harga":
            _hp = pd.to_numeric(df_filtered.get("Harga (Rp)"), errors="coerce")
            if nilai == "Penny (< Rp 200)":
                df_filtered = df_filtered[_hp < 200]
            elif nilai == "Murah (Rp 200 - 1.000)":
                df_filtered = df_filtered[(_hp >= 200) & (_hp <= 1000)]
            elif nilai == "Menengah (Rp 1.000 - 5.000)":
                df_filtered = df_filtered[(_hp > 1000) & (_hp <= 5000)]
            elif nilai == "Mahal (> Rp 5.000)":
                df_filtered = df_filtered[_hp > 5000]
        elif db_key == "RSI Zone" and "RSI (14D)" in df_filtered.columns:
            _rsi = pd.to_numeric(df_filtered["RSI (14D)"], errors="coerce")
            if nilai == "Oversold (< 30)":
                df_filtered = df_filtered[_rsi < 30]
            elif nilai == "Bearish (30-50)":
                df_filtered = df_filtered[(_rsi >= 30) & (_rsi <= 50)]
            elif nilai == "Bullish (50-70)":
                df_filtered = df_filtered[(_rsi > 50) & (_rsi <= 70)]
            elif nilai == "Overbought (> 70)":
                df_filtered = df_filtered[_rsi > 70]
        elif db_key in match_contains:
            if db_key in df_filtered.columns:
                pola = match_contains[db_key].get(nilai, "")
                if pola:
                    df_filtered = df_filtered[df_filtered[db_key].astype(str).str.contains(pola, na=False, case=False)]
        elif db_key == "Kelas Perubahan" and "Change (%)" in df_filtered.columns:
            chg = pd.to_numeric(df_filtered["Change (%)"], errors="coerce")
            if nilai == "🚀 ARA (> +10%)":
                df_filtered = df_filtered[chg > 10]
            elif nilai == "📈 Naik Kuat (+5% s/d +10%)":
                df_filtered = df_filtered[(chg >= 5) & (chg <= 10)]
            elif nilai == "🌿 Naik Tipis (0 s/d +5%)":
                df_filtered = df_filtered[(chg > 0) & (chg < 5)]
            elif nilai == "💤 Stagnan (0%)":
                df_filtered = df_filtered[chg == 0]
            elif nilai == "🔻 Turun Tipis (-5% s/d 0%)":
                df_filtered = df_filtered[(chg <= 0) & (chg >= -5)]
            elif nilai == "🩸 Turun Tajam (< -5%)":
                df_filtered = df_filtered[chg < -5]
        elif db_key in df_filtered.columns:
            df_filtered = df_filtered[df_filtered[db_key] == nilai]

    if df_filtered.empty:
        st.warning("Tidak ada data sesuai filter.")
        return

    st.caption(f"Menampilkan **{len(df_filtered)}** saham yang lolos filter dari total **{len(df_hasil)}** saham.")
    st.markdown("<div class='view-mode-container'>", unsafe_allow_html=True)
    mode_tampilan = st.radio(
        "👁️ Pilih Mode Tampilan Tabel:",
        ["🚀 Ringkasan Cepat", "👤 Bandarmologi & Wyckoff", "📈 Teknikal & Support", "💎 Fundamental & Likuiditas", "🌌 Tampilkan Semua Kolom"],
        horizontal=True,
    )
    st.markdown("</div>", unsafe_allow_html=True)

    cp1, cp2, _ = st.columns([1, 1, 2])
    with cp1:
        per_hal = st.selectbox("Tampilkan baris:", [20, 50, 100])
    tot_hal = int(np.ceil(len(df_filtered) / per_hal))
    with cp2:
        hal_aktif = st.selectbox("Halaman:", range(1, tot_hal + 1)) if tot_hal > 0 else 1

    idx_awal = (hal_aktif - 1) * per_hal
    df_tampil = df_filtered.iloc[idx_awal: idx_awal + per_hal].copy()
    if "Total Score" in df_tampil.columns:
        df_tampil["Total Score"] = df_tampil["Total Score"].apply(ui.format_skor)

    kolom_ringkasan = ["Ticker", "Harga (Rp)", "Change (%)", "Value Transaksi", "Volume", "Broksum", "Rekomendasi", "Status Open", "Posisi VWAP", "Total Score", "Auto Trading Plan"]
    kolom_bandar = ["Ticker", "Harga (Rp)", "Change (%)", "Value Transaksi", "Broksum", "Fase Siklus Bandar", "Kekuatan A/D", "Status Bandar", "RVOL (Anomali Vol)", "Karakter Gorengan", "Tekanan Bandar", "OBV Trend", "Kondisi Supply", "Prediksi Machine Learning"]
    kolom_teknikal = ["Ticker", "Harga (Rp)", "Change (%)", "Value Transaksi", "Auto Trading Plan", "Risk/Reward Ratio", "Status Fibonacci", "Sinyal Cuci Barang", "Posisi Entry", "Pola Candle", "Trend MA (5,20,50)", "MA Signal", "Status BB", "RSI (14D)", "MACD", "Status Stochastic"]
    kolom_fundamental = [
        "Ticker", "Harga (Rp)", "Value Transaksi", "Kategori", "Valuasi", "PER (x)", "PBV (x)", "Kelas Transaksi", "Likuiditas", "Status Sentimen",
        "Mkt Cap (Exodus)", "PE TTM (Exodus)", "PBV (Exodus)", "P/S TTM (Exodus)", "Earnings Yield", "Div Yield", "F-Score", "EPS Rating", "RS Rating", "BVPS (Exodus)", "PEG",
        "Net Asing (Rp)", "Skor Broker",
    ]
    kolom_semua = [
        "Ticker", "Value Transaksi", "Broksum", "Status Open", "Risk/Reward Ratio", "Status Fibonacci", "Auto Trading Plan", "Streak Harian", "Sinyal Cuci Barang", "Kategori", "Kelas Transaksi", "Valuasi", "Harga (Rp)", "PER (x)", "PBV (x)", "Harga MA20", "Posisi VWAP", "Support", "Resistance", "Posisi Entry", "Pola Candle", "Change (%)", "Volume", "RVOL (Anomali Vol)", "Vol Breakout", "Status Gap", "Fase Siklus Bandar", "Karakter Gorengan", "Tekanan Bandar", "Kekuatan A/D", "Status Bandar", "OBV Trend", "RSI (14D)", "Momentum", "Trend MA (5,20,50)", "MA Signal", "MA Cross", "MACD", "Status Stochastic", "Status BB", "Risiko", "Likuiditas", "Status Sentimen", "Prediksi Machine Learning", "Kondisi Supply", "Total Score", "Rekomendasi",
        "Mkt Cap (Exodus)", "PE TTM (Exodus)", "PBV (Exodus)", "P/S TTM (Exodus)", "Earnings Yield", "Div Yield", "F-Score", "EPS Rating", "RS Rating", "BVPS (Exodus)", "PEG",
    ]

    if "Ringkasan" in mode_tampilan:
        kolom_pilih = kolom_ringkasan
    elif "Bandarmologi" in mode_tampilan:
        kolom_pilih = kolom_bandar
    elif "Teknikal" in mode_tampilan:
        kolom_pilih = kolom_teknikal
    elif "Fundamental" in mode_tampilan:
        kolom_pilih = kolom_fundamental
    else:
        kolom_pilih = kolom_semua

    kolom_ada = [c for c in kolom_pilih if c in df_tampil.columns]
    format_dict = {}
    for col in ["Harga (Rp)", "Harga MA20", "Support", "Resistance", "Volume"]:
        if col in df_tampil.columns:
            format_dict[col] = ui.format_angka
    if "Change (%)" in df_tampil.columns:
        format_dict["Change (%)"] = ui.format_pct
    if "Momentum" in df_tampil.columns:
        format_dict["Momentum"] = ui.format_mom
    if "Value Transaksi" in df_tampil.columns:
        format_dict["Value Transaksi"] = ui.format_singkat_rp
    for col in ["PER (x)", "PBV (x)"]:
        if col in df_tampil.columns:
            format_dict[col] = ui.format_desimal

    _fund_num = lambda v: "-" if pd.isna(v) or v == 0 else f"{v:,.2f}"
    _fund_int = lambda v: "-" if pd.isna(v) or v == 0 else f"{v:.0f}"
    for col in ["PE TTM (Exodus)", "PBV (Exodus)", "P/S TTM (Exodus)", "Earnings Yield", "Div Yield", "BVPS (Exodus)", "PEG", "Skor Broker"]:
        if col in df_tampil.columns:
            format_dict[col] = _fund_num
    for col in ["F-Score", "EPS Rating", "RS Rating"]:
        if col in df_tampil.columns:
            format_dict[col] = _fund_int
    for col in ["Mkt Cap (Exodus)", "Net Asing (Rp)"]:
        if col in df_tampil.columns:
            format_dict[col] = ui.format_singkat_rp
    if "RSI (14D)" in df_tampil.columns:
        format_dict["RSI (14D)"] = "{:.0f}"

    styler_obj = df_tampil[kolom_ada].style.format(format_dict)
    subset_warna = [c for c in kolom_ada if c not in ["Ticker", "Auto Trading Plan"]]
    tabel_akhir = styler_obj.map(ui.warna_tabel, subset=subset_warna) if hasattr(styler_obj, 'map') else styler_obj.applymap(ui.warna_tabel, subset=subset_warna)
    st.dataframe(tabel_akhir, use_container_width=True, hide_index=True)

    st.markdown("---")
    col_dl, col_wl = st.columns([1, 1])
    with col_dl:
        csv_filter = df_filtered[kolom_ada].to_csv(index=False).encode('utf-8')
        st.download_button(
            label="📥 Download Data Tabel CSV",
            data=csv_filter,
            file_name=f"Screener_View_{datetime.now().strftime('%Y%m%d_%H%M')}.csv",
            mime="text/csv",
            key="dl_tab2",
        )
    with col_wl:
        ui.render_salin_dengan_acak(df_filtered["Ticker"].tolist(), key_state="acak_tab2", key_btn="btn_acak_tab2")
        st.caption("Klik icon 'Copy' untuk paste massal ke Tab AI — atau 🔀 untuk acak urutan.")
