"""Tab 5 (Riwayat Transaksi 9 Rumus) dan Tab 6 (Detektif Ledakan & Ruang Obrolan AI)."""
import json
import os
import re
import tempfile
from datetime import datetime
import pandas as pd
import streamlit as st
import r2_client
from services import ai_engine as ai
from services import data_loader as dl

try:
    from services import alpha_features as af
    ALPHA_OK = True
except Exception:
    ALPHA_OK = False


@st.cache_data(ttl=300, show_spinner=False)
def _muat_semua_histori():
    bingkai = []
    for i in range(1, 10):
        fp = f"Database/histori_transaksi_rumus_{i}.csv"
        if os.path.exists(fp):
            try:
                h = pd.read_csv(fp)
                if not h.empty:
                    h["Rumus"] = f"R{i}"
                    bingkai.append(h)
            except Exception:
                pass
    return pd.concat(bingkai, ignore_index=True) if bingkai else pd.DataFrame()


def render_tab_riwayat():
    st.markdown("## 📚 Riwayat Transaksi — Rekap 9 Rumus")
    st.caption("Seluruh histori jual (TP / CL / square-off / suspend) dari 9 arena digabung, dirangkum per rumus, per saham, dan per status.")
    df_riwayat = _muat_semua_histori()

    if df_riwayat.empty:
        st.info("📭 Belum ada histori transaksi di 9 arena. Riwayat muncul setelah ada posisi yang terjual (TP/CL/jual sore).")
        return

    for kolom in ["Total_Return_Rp", "Return_%"]:
        df_riwayat[kolom] = pd.to_numeric(df_riwayat[kolom], errors="coerce")
    df_riwayat["Status Inti"] = df_riwayat["Status"].astype(str).str.extract(r'([A-Z_]+)')[0].fillna("LAIN")
    df_riwayat["Hasil"] = df_riwayat["Return_%"].apply(lambda x: "🟢 WIN" if x > 0 else ("🔴 LOSS" if x < 0 else "⚪ BE"))

    total_rp = df_riwayat["Total_Return_Rp"].sum()
    n_win = int((df_riwayat["Return_%"] > 0).sum())
    n_loss = int((df_riwayat["Return_%"] < 0).sum())
    n_be = int(len(df_riwayat) - n_win - n_loss)
    winrate = (n_win / len(df_riwayat) * 100) if len(df_riwayat) else 0.0
    gp = df_riwayat.loc[df_riwayat["Total_Return_Rp"] > 0, "Total_Return_Rp"].sum()
    gl = abs(df_riwayat.loc[df_riwayat["Total_Return_Rp"] < 0, "Total_Return_Rp"].sum())
    pf = (gp / gl) if gl > 0 else float("inf")
    best = df_riwayat.loc[df_riwayat["Return_%"].idxmax()] if df_riwayat["Return_%"].notna().any() else None
    worst = df_riwayat.loc[df_riwayat["Return_%"].idxmin()] if df_riwayat["Return_%"].notna().any() else None

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("💰 Total P/L Semua Arena", f"Rp {total_rp:,.0f}".replace(",", "."),
              delta=f"{'+' if total_rp >= 0 else ''}{total_rp / 9e8 * 100:.2f}% dari modal 900jt",
              delta_color="normal" if total_rp >= 0 else "inverse")
    k2.metric("🎯 Winrate", f"{winrate:.1f}%", delta=f"{n_win}W / {n_loss}L / {n_be}BE", delta_color="off")
    k3.metric("⚖️ Profit Factor", "∞" if pf == float("inf") else f"{pf:.2f}")
    k4.metric("🏆 Trade Terbaik", f"{best['Return_%']:+.2f}%", delta=f"{best['Ticker']} (R{int(str(best['Rumus'])[1:])})" if best is not None else "-")
    k5.metric("💀 Trade Terburuk", f"{worst['Return_%']:+.2f}%", delta=f"{worst['Ticker']} (R{int(str(worst['Rumus'])[1:])})" if worst is not None else "-")

    # Kurva Equity Kumulatif & Perbandingan Era Pra-v6.2 vs v6.2 (>= 2026-12-11)
    df_eq = df_riwayat.copy()
    df_eq["_dt_jual"] = pd.to_datetime(df_eq.get("Tanggal_Jual"), errors="coerce")
    df_eq["_dt_beli"] = pd.to_datetime(df_eq.get("Tanggal_Beli"), errors="coerce")
    df_eq_valid = df_eq.dropna(subset=["_dt_jual"]).sort_values("_dt_jual")
    if not df_eq_valid.empty:
        with st.expander("📈 Kurva Equity & Pemantau Era Aturan BSJP (Pra-v6.2 vs v6.2)", expanded=False):
            df_eq_valid["_tgl_jual"] = df_eq_valid["_dt_jual"].dt.strftime("%Y-%m-%d")
            harian = df_eq_valid.groupby("_tgl_jual")["Total_Return_Rp"].sum().cumsum()
            st.line_chart(harian)
            st.caption("Kurva akumulasi Realized P/L gabungan 9 arena per tanggal jual.")

            batas_v62 = pd.Timestamp("2026-12-11")
            era_rows = []
            for label_era, mask in [
                ("Pra-v6.2 (beli < 11 Des 2026)", df_eq["_dt_beli"] < batas_v62),
                ("Era v6.2 (beli ≥ 11 Des 2026)", df_eq["_dt_beli"] >= batas_v62),
            ]:
                sub_e = df_eq[mask]
                if sub_e.empty:
                    era_rows.append({"Era": label_era, "Trade": 0, "Winrate": "-", "Profit Factor": "-", "Total P/L": "Rp 0"})
                else:
                    w_e = int((sub_e["Return_%"] > 0).sum())
                    gp_e = sub_e.loc[sub_e["Total_Return_Rp"] > 0, "Total_Return_Rp"].sum()
                    gl_e = abs(sub_e.loc[sub_e["Total_Return_Rp"] < 0, "Total_Return_Rp"].sum())
                    pf_e = "∞" if gl_e == 0 and gp_e > 0 else (f"{gp_e / gl_e:.2f}" if gl_e > 0 else "0.00")
                    era_rows.append({
                        "Era": label_era,
                        "Trade": len(sub_e),
                        "Winrate": f"{w_e / len(sub_e) * 100:.1f}%",
                        "Profit Factor": pf_e,
                        "Total P/L": f"Rp {sub_e['Total_Return_Rp'].sum():,.0f}".replace(",", "."),
                    })
            st.dataframe(pd.DataFrame(era_rows), width="stretch", hide_index=True)

    sub_arena, sub_semua, sub_peringkat, sub_status = st.tabs(
        ["🏟️ Semua Arena (Lapis 2)", "📋 Semua Transaksi", "🏅 Leaderboard Rumus", "🧾 Breakdown Status"])

    with sub_arena:
        def _warnai2(v):
            if isinstance(v, (int, float)) and not pd.isna(v):
                return "color:#22c55e;font-weight:600" if v > 0 else ("color:#ef4444;font-weight:600" if v < 0 else "")
            return ""
        for i in range(1, 10):
            df_a = df_riwayat[df_riwayat["Rumus"] == f"R{i}"].copy()
            rp_a = df_a["Total_Return_Rp"].sum()
            w_a, l_a, n_a = int((df_a["Return_%"] > 0).sum()), int((df_a["Return_%"] < 0).sum()), len(df_a)
            warna_pl = "#22c55e" if rp_a > 0 else ("#ef4444" if rp_a < 0 else "#94a3b8")
            ikon = "🟢" if rp_a > 0 else ("🔴" if rp_a < 0 else "⚪")
            st.markdown(
                f"""<div style="display:flex;justify-content:space-between;align-items:center;background:#1e293b;
                border:1px solid #334155;border-left:5px solid {warna_pl};border-radius:8px;padding:9px 14px;margin:10px 0 4px;">
                <span style="font-weight:800;color:#f8fafc;font-size:1rem">🏛️ ARENA {i} — Lapis 2: Histori Transaksi</span>
                <span style="color:{warna_pl};font-weight:700">{ikon} Rp {rp_a:,.0f} &nbsp;|&nbsp; {n_a} trade &nbsp;|&nbsp; {w_a}W/{l_a}L</span>
                </div>""", unsafe_allow_html=True)
            if df_a.empty:
                st.info(f"Belum ada transaksi untuk Arena {i}.")
                continue
            hist_a = dl.muat_histori_arena(i)
            if not hist_a.empty and "Tanggal_Jual" in hist_a.columns:
                hist_a = hist_a.sort_values("Tanggal_Jual", ascending=False)
            sty = hist_a.style
            kw = [c for c in ["Total_Return_Rp", "Return_%"] if c in hist_a.columns]
            if kw:
                sty = sty.map(_warnai2, subset=kw) if hasattr(sty, "map") else sty.applymap(_warnai2, subset=kw)
            fmt = {c: "Rp {:,.0f}" for c in ["Harga_Beli", "Harga_Jual", "Total_Return_Rp"] if c in hist_a.columns}
            if "Return_%" in hist_a.columns:
                fmt["Return_%"] = "{:+.2f}%"
            st.dataframe(sty.format(fmt) if fmt else sty, width="stretch", hide_index=True)

    with sub_semua:
        c1, c2, c3, c4 = st.columns(4)
        f_status = c1.multiselect("Status:", sorted(df_riwayat["Status Inti"].unique()), key="rw_status")
        f_rumus = c2.multiselect("Rumus:", [f"R{i}" for i in range(1, 10)], key="rw_rumus")
        f_hasil = c3.multiselect("Hasil:", ["🟢 WIN", "🔴 LOSS", "⚪ BE"], key="rw_hasil")
        f_ticker = c4.text_input("Cari Ticker:", key="rw_ticker").upper().strip()
        df_s = df_riwayat.copy()
        if f_status:
            df_s = df_s[df_s["Status Inti"].isin(f_status)]
        if f_rumus:
            df_s = df_s[df_s["Rumus"].isin(f_rumus)]
        if f_hasil:
            df_s = df_s[df_s["Hasil"].isin(f_hasil)]
        if f_ticker:
            df_s = df_s[df_s["Ticker"].astype(str).str.contains(f_ticker, na=False)]
        st.caption(f"Menampilkan {len(df_s)} dari {len(df_riwayat)} transaksi.")
        df_tampil = df_s.sort_values("Tanggal_Jual", ascending=False).drop(columns=["Status Inti"], errors="ignore")
        fmt2 = {c: "Rp {:,.0f}" for c in ["Harga_Beli", "Harga_Jual", "Total_Return_Rp"] if c in df_tampil.columns}
        if "Return_%" in df_tampil.columns:
            fmt2["Return_%"] = "{:+.2f}%"
        st.dataframe(df_tampil.style.format(fmt2) if fmt2 else df_tampil, width="stretch", hide_index=True)
        if not df_s.empty:
            st.download_button("📥 Download CSV", df_s.to_csv(index=False).encode(),
                               file_name=f"riwayat_transaksi_{datetime.now().strftime('%Y%m%d_%H%M')}.csv", mime="text/csv")

    with sub_peringkat:
        g_r = df_riwayat.groupby("Rumus").agg(
            Trade=("Ticker", "count"), Win=("Return_%", lambda x: int((x > 0).sum())),
            Loss=("Return_%", lambda x: int((x < 0).sum())), Total_PL=("Total_Return_Rp", "sum"),
            Rata_Return=("Return_%", "mean"), Equity=("Total_Return_Rp", lambda x: 1e8 + x.sum()),
        ).reset_index()
        g_r["Winrate_%"] = (g_r["Win"] / g_r["Trade"] * 100).round(1)
        g_r = g_r.sort_values("Total_PL", ascending=False)
        g_r["Total_PL"] = g_r["Total_PL"].map(lambda v: f"Rp {v:,.0f}".replace(",", "."))
        g_r["Equity"] = g_r["Equity"].map(lambda v: f"Rp {v:,.0f}".replace(",", "."))
        g_r["Rata_Return"] = g_r["Rata_Return"].map(lambda v: f"{v:+.2f}%")
        st.dataframe(g_r, width="stretch", hide_index=True)
        st.caption("Diurutkan dari P/L terbesar. Equity = modal awal Rp100jt + P/L terealisasi arena tsb.")
        st.bar_chart(df_riwayat.groupby("Rumus")["Total_Return_Rp"].sum())

    with sub_status:
        g_s = df_riwayat.groupby("Status Inti").agg(
            Jumlah=("Ticker", "count"), Total_PL=("Total_Return_Rp", "sum"), Rata_Return=("Return_%", "mean"),
        ).reset_index().sort_values("Jumlah", ascending=False)
        g_s["Total_PL"] = g_s["Total_PL"].map(lambda v: f"Rp {v:,.0f}".replace(",", "."))
        g_s["Rata_Return"] = g_s["Rata_Return"].map(lambda v: f"{v:+.2f}%")
        st.dataframe(g_s, width="stretch", hide_index=True)
        st.caption("Statistik per jenis exit: TP, CL, square-off, suspend, dll.")
    st.markdown("---")


def render_tab_detektif(df_hasil):
    st.markdown("## 🕵️ Detektif Ledakan & Ruang Obrolan AI")
    st.caption("Angka dihitung LOKAL dari arsip intraday R2 (snapshot 5-menitan) + Buku Besar Harian (50 hari, gzip ±1MB). AI gratis hanya menyusun narasi — tidak berhitung.")
    st.caption("🔒 **Pagar keamanan:** Tab ini hanya MEMBACA & MENGANALISIS — tidak pernah membeli, menjual, atau mengubah portofolio/sinyal Anda.")

    if ALPHA_OK:
        with st.expander("🚀 AlphaScan Pro — Analisis Canggih", expanded=False):
            sub1, sub2 = st.tabs(["📊 Pasar", "🎯 Risiko & Performa"])
            with sub1:
                mb = af.market_breadth(df_hasil)
                if mb:
                    c1, c2, c3, c4 = st.columns(4)
                    c1.metric("🟢 Advance", mb["advance"])
                    c2.metric("🔴 Decline", mb["decline"])
                    c3.metric("📈 A/D Line", mb["ad_line"])
                    c4.metric("🧭 Status", mb["status"])
                    st.caption(f"A/D Ratio (Adv/Dec): {mb['ratio']}")
                st.markdown("---")
                sr = af.sector_rotation(df_hasil)
                if sr:
                    st.markdown("#### 🌐 Arus Dana per Kategori")
                    for kat, pct in sr:
                        st.markdown(f"`{kat}` **{pct}%** {'█' * int(pct / 3)}")
                    st.markdown("---")
                gs = af.premarket_gap_scanner(df_hasil, 2.0)
                if gs:
                    gc1, gc2 = st.columns(2)
                    with gc1:
                        st.markdown("##### ⬆️ Gap Up >2%")
                        st.dataframe(gs["gap_up"], hide_index=True, width="stretch") if not gs["gap_up"].empty else st.info("Tidak ada")
                    with gc2:
                        st.markdown("##### ⬇️ Gap Down >2%")
                        st.dataframe(gs["gap_down"], hide_index=True, width="stretch") if not gs["gap_down"].empty else st.info("Tidak ada")
            with sub2:
                st.markdown("#### 🧮 Position Sizing Calculator")
                ps_c1, ps_c2, ps_c3, ps_c4 = st.columns(4)
                hasil_ps = af.position_sizing(
                    ps_c1.number_input("Modal (Rp)", value=100000000, step=10000000, key="ps_modal"),
                    ps_c2.number_input("Risk %", value=2.0, step=0.5, key="ps_risk"),
                    ps_c3.number_input("Entry Price", value=1000.0, step=50.0, key="ps_entry"),
                    ps_c4.number_input("ATR", value=50.0, step=10.0, key="ps_atr"),
                )
                if hasil_ps:
                    st.success(f"Lot optimal: **{hasil_ps['lot']}** | SL: Rp {hasil_ps['sl']:,.0f} | TP: Rp {hasil_ps['tp_atr15']:,.0f} | Modal keluar Rp {hasil_ps['modal_keluar']:,.0f}")
                st.markdown("---")
                st.markdown("#### 🏆 Leaderboard Rumus BSJP")
                lb_af = af.strategy_leaderboard()
                st.dataframe(lb_af, width="stretch", hide_index=True) if lb_af is not None else st.info("Belum ada data histori transaksi.")
                st.markdown("---")
                st.markdown("#### 📉 Drawdown Analysis")
                rd_c1, _ = st.columns([1, 3])
                rumus_dd = rd_c1.selectbox("Pilih Rumus", [f"R{i}" for i in range(1, 10)], key="dd_rumus")
                dd = af.drawdown_analysis(int(rumus_dd[1]))
                st.warning(f"Max Drawdown: **{dd['max_drawdown_pct']}%** | Equity sekarang: Rp {dd['equity_now']:,.0f} | Peak: Rp {dd['peak']:,.0f}") if dd else st.info(f"Belum ada histori untuk {rumus_dd}.")

    st.markdown("---")
    hari_ini = (datetime.utcnow() + pd.Timedelta(hours=7)).strftime("%Y-%m-%d")
    lb = dl.muat_buku_besar()
    tgl_opsi = sorted(lb["Tanggal"].astype(str).unique(), reverse=True) if not lb.empty else []
    arsip_hari_ini = dl.muat_arsip_harian(hari_ini)
    if not arsip_hari_ini.empty and hari_ini not in tgl_opsi:
        tgl_opsi = [hari_ini] + tgl_opsi

    def _set_otopsi(t, tgl):
        st.session_state["otopsi_ticker"] = t
        st.session_state["otopsi_tanggal"] = tgl

    def anomali_intraday(df_day, ticker):
        g = df_day[df_day["Ticker"] == ticker].copy()
        if g.empty:
            return [], None
        cw = next((c for c in ["Waktu Update", "Terakhir Update"] if c in g.columns), g.columns[0])
        g["_jam"] = g[cw].astype(str).str.split(" ").str[-1].str[:5]
        g = g.sort_values("_jam")
        h = pd.to_numeric(g["Harga (Rp)"], errors="coerce")
        v = pd.to_numeric(g["Volume"], errors="coerce")
        c = pd.to_numeric(g["Change (%)"], errors="coerce")
        swing = (h.max() - h.min()) / h.min() * 100 if h.min() else 0.0
        ringkas = {"Open": h.iloc[0], "High": h.max(), "Low": h.min(), "Close": h.iloc[-1],
                   "Swing_%": round(swing, 2), "Puncak_Change_%": round(c.max(), 2) if not c.isna().all() else 0.0, "Slot": len(g)}
        ciri = []
        dv = v.diff().fillna(0)
        if len(dv) > 9:
            rata, akhir = dv.iloc[1:-6].mean(), dv.tail(6).sum()
            if rata and rata > 0 and akhir / (rata * 6) >= 2.5:
                ciri.append(f"🌋 Ledakan volume sesi akhir: 30 menit terakhir ≈{akhir / (rata * 6):.1f}x rata-rata slot")
        ta, tk = str(g.iloc[0].get("Tekanan Bandar", "")), str(g.iloc[-1].get("Tekanan Bandar", ""))
        if "Jual" in ta and "Beli" in tk:
            ciri.append(f"🔄 Pressure flip: {ta} → {tk}")
        bbs = g["Status BB"].astype(str).tolist() if "Status BB" in g.columns else []
        if "Squeeze" in bbs and any("Breakout" in b for b in bbs[bbs.index("Squeeze"):]):
            ciri.append("🌐 Squeeze → Breakout Upper dalam satu hari")
        if swing < 3 and "Beli" in tk and "Akumulasi" in str(g.iloc[-1].get("Kekuatan A/D", "")):
            ciri.append(f"🤫 Silent accumulation: harga flat (swing {swing:.1f}%) tapi {tk} + {g.iloc[-1].get('Kekuatan A/D')}")
        p15 = g[g["_jam"] >= "15:00"]
        if len(p15) > 0 and len(h) > len(p15):
            dasar = h.iloc[-len(p15) - 1]
            if dasar:
                jump = (h.iloc[-1] - dasar) / dasar * 100
                if jump >= 1.5:
                    ciri.append(f"⏰ Closing jump: {jump:+.1f}% setelah 15:00")
        if not c.isna().all() and abs(c.iloc[0]) >= 2:
            ciri.append(f"🚪 Gap open: {c.iloc[0]:+.1f}% di snapshot pertama")
        if "Posisi VWAP" in g.columns:
            rk = (g["Posisi VWAP"].astype(str) == "Di Atas VWAP (Kuat)").mean()
            if rk >= 0.7:
                ciri.append(f"🛡️ Ditahan di atas VWAP {rk * 100:.0f}% waktu perdagangan")
        return ciri, ringkas

    def kenapa_lolos(r):
        get = lambda k: str(r.get(k, ""))
        vk, vo = get("Posisi VWAP") == "Di Atas VWAP (Kuat)", get("Posisi VWAP") != "Di Bawah VWAP (Lemah)"
        ap = get("Kekuatan A/D") == "Akumulasi Pro (Smart Money)"
        _score = pd.to_numeric(r.get("Total Score", 0), errors="coerce")
        _score = 0 if pd.isna(_score) else int(_score)
        cek = {
            1: [("Tekanan HAKA", get("Tekanan Bandar") == "Dominan Beli (Hajar Kanan)"), ("VWAP kuat/Marubozu", vk or get("Pola Candle") == "Marubozu (Strong Bullish)"), ("Supply tidak banjir", "Banjir" not in get("Kondisi Supply"))],
            2: [("Marubozu", get("Pola Candle") == "Marubozu (Strong Bullish)"), ("Tembus MA20", get("Vol Breakout") == "Tembus MA20"), ("Supply tidak banjir", "Banjir" not in get("Kondisi Supply"))],
            3: [("Sisir Aktif (spike 12H)", "spike 12H" in get("Pola Sisir")), ("Supply tidak banjir", "Banjir" not in get("Kondisi Supply"))],
            4: [("Hammer/Jarum Bawah", get("Pola Candle") == "Hammer (Potensi Reversal)" or get("Sinyal Cuci Barang") == "Jarum Bawah (Sinyal Pantulan Kuat)"), ("VWAP tidak lemah", vo), ("Smart Money A/D / Bekal", ap)],
            5: [("Smart Money A/D", ap), ("Tekanan HAKA", get("Tekanan Bandar") == "Dominan Beli (Hajar Kanan)"), ("Supply tidak banjir", "Banjir" not in get("Kondisi Supply"))],
            6: [("Fase Mark-Up", get("Fase Siklus Bandar") == "Mark-Up (Fase Pesta)"), ("HAKA / Tembus MA20", get("Tekanan Bandar") == "Dominan Beli (Hajar Kanan)" or get("Vol Breakout") == "Tembus MA20")],
            7: [("Rebound besar >=8%", True), ("Tembus MA20", get("Vol Breakout") == "Tembus MA20"), ("HAKA / Smart Money / MACD", get("Tekanan Bandar") == "Dominan Beli (Hajar Kanan)" or ap or get("MACD") == "Strong Bullish")],
            8: [("MACD Bullish", get("MACD") in ("Strong Bullish", "Bullish MACD")), ("HAKA / Smart Money", get("Tekanan Bandar") == "Dominan Beli (Hajar Kanan)" or ap)],
            9: [("Score >= 5", _score >= 5), ("HAKA / Tembus MA20 / MACD", get("Tekanan Bandar") == "Dominan Beli (Hajar Kanan)" or get("Vol Breakout") == "Tembus MA20" or get("MACD") == "Strong Bullish")],
        }
        return {i: [lab for lab, ok in pairs if not ok] for i, pairs in cek.items() if any(not ok for _, ok in pairs)}

    def tren_50h(ticker):
        if lb.empty:
            return None
        g = lb[lb["Ticker"] == ticker].sort_values("Tanggal").tail(50).copy()
        if g.empty:
            return None
        for kol in ["Volume", "Close"]:
            g[kol] = pd.to_numeric(g[kol], errors="coerce")
        g["MA5_vol"] = g["Volume"].rolling(5).mean()
        g["MA20_vol"] = g["Volume"].rolling(20).mean()
        g["MA50_vol"] = g["Volume"].rolling(50).mean()
        g["MA20_close"] = g["Close"].rolling(20).mean()
        return g

    def narasi_ai(konteks, pertanyaan):
        prompt = f"""Kamu analis detektif pasar saham Indonesia. FAKTA hanya dari BLOK DATA di bawah; untuk edukasi/konsep gunakan pengetahuan umum. Jika fakta tidak ada, katakan jujur. Jawab Bahasa Indonesia, analitis, tanpa basa-basi.
        BLOK DATA:
        {konteks}
        PERTANYAAN: {pertanyaan}"""
        return ai.panggil_ai_teks(prompt)

    def simpan_kasus(entry):
        try:
            tmp = os.path.join(tempfile.gettempdir(), "kasus_web.json")
            data = []
            if r2_client.download_arsip("Buku_Besar/kasus_ledakan.json", tmp):
                try:
                    data = json.load(open(tmp))
                except Exception:
                    data = []
            data.append(entry)
            json.dump(data[-200:], open(tmp, "w"), indent=2)
            r2_client.upload_arsip(tmp, "Buku_Besar/kasus_ledakan.json")
        except Exception:
            pass

    if not tgl_opsi:
        st.info("📖 Buku Besar belum ada. Jalankan sekali di laptop: `./.venv/bin/python bangun_buku_besar.py --backfill`")
    c1, c2 = st.columns([1, 1])
    ticker_inp = c1.text_input("Kode saham:", placeholder="Contoh: LAPD", key="otopsi_ticker").strip().upper()
    tanggal_inp = c2.selectbox("Tanggal otopsi:", tgl_opsi if tgl_opsi else [hari_ini], key="otopsi_tanggal")

    if not lb.empty and tgl_opsi:
        tgl_chip = hari_ini if hari_ini in tgl_opsi else tgl_opsi[0]
        dfx = lb[lb["Tanggal"].astype(str) == tgl_chip]
        df_ledakan = dfx[(pd.to_numeric(dfx["Swing_%"], errors="coerce") >= 10) | (pd.to_numeric(dfx["Puncak_Change_%"], errors="coerce") >= 10)].sort_values("Swing_%", ascending=False).head(12)
        if not df_ledakan.empty:
            st.markdown(f"**🔥 Terdeteksi swing low→high ≥10% pada {tgl_chip}** *(saham yang pagi terbang lalu sore turun TETAP tertangkap)*:")
            n_col = min(len(df_ledakan), 6)
            chips = st.columns(n_col)
            for i, (_, r) in enumerate(df_ledakan.head(n_col).iterrows()):
                chips[i].button(f"{r.Ticker} ⤴{float(r['Swing_%']):.0f}%", key=f"chip_{r.Ticker}_{tgl_chip}", on_click=_set_otopsi, args=(r.Ticker, tgl_chip))

    st.markdown("---")
    tpl = st.columns(4)
    aksi = None
    with tpl[0]:
        if st.button("🩺 Otopsi H-1", width="stretch"):
            aksi = "otopsi"
        if st.button("🚫 Kenapa lolos radar?", width="stretch"):
            aksi = "lolos"
    with tpl[1]:
        if st.button("📈 Tren 50H (MA5/20/50)", width="stretch"):
            aksi = "tren"
        if st.button("🎯 Checklist siap gap-up", width="stretch"):
            aksi = "gapup"
    with tpl[2]:
        if st.button("🧬 Ciri ledakan (naratif)", width="stretch"):
            aksi = "dna"
        if st.button("⏱️ Fokus sesi akhir 14:00+", width="stretch"):
            aksi = "sesi"
    with tpl[3]:
        if st.button("💡 Usulan rumus baru", width="stretch"):
            aksi = "rumus"
        if st.button("🗑️ Bersihkan chat", width="stretch"):
            st.session_state["chat_detektif"] = []
            st.rerun()

    if aksi and ticker_inp and tanggal_inp:
        df_day = dl.muat_arsip_harian(tanggal_inp)
        ciri, ringkas = anomali_intraday(df_day, ticker_inp) if not df_day.empty else ([], None)
        row_h1 = None
        if not df_day.empty and not df_day[df_day["Ticker"] == ticker_inp].empty:
            row_h1 = df_day[df_day["Ticker"] == ticker_inp].iloc[-1]
        elif not lb.empty:
            lbb = lb[(lb["Ticker"] == ticker_inp) & (lb["Tanggal"].astype(str) == tanggal_inp)]
            if not lbb.empty:
                row_h1 = lbb.iloc[-1]
        if row_h1 is None:
            st.warning(f"❌ Tidak ada data {ticker_inp} pada {tanggal_inp}.")
        else:
            konteks = f"SAHAM {ticker_inp} TANGGAL {tanggal_inp}\n"
            if ringkas:
                konteks += f"OHLC intraday: Open {ringkas['Open']} High {ringkas['High']} Low {ringkas['Low']} Close {ringkas['Close']} | Swing {ringkas['Swing_%']}% | Puncak change {ringkas['Puncak_Change_%']}%\n"
            konteks += f"Baris penutup hari: Tekanan {row_h1.get('Tekanan Bandar', row_h1.get('Tekanan'))} | Siklus {row_h1.get('Fase Siklus Bandar', row_h1.get('Siklus'))} | A/D {row_h1.get('Kekuatan A/D', row_h1.get('AD'))} | BB {row_h1.get('Status BB', row_h1.get('BB'))} | RVOL {row_h1.get('RVOL (Anomali Vol)', row_h1.get('RVOL'))} | Supply {row_h1.get('Kondisi Supply', row_h1.get('Supply'))} | Score {row_h1.get('Total Score', row_h1.get('Score'))} | Rekomendasi {row_h1.get('Rekomendasi')}\n"
            if ciri:
                konteks += "ANOMALI TERDETEKSI:\n- " + "\n- ".join(ciri) + "\n"
            gt = tren_50h(ticker_inp)
            if gt is not None and len(gt) > 1:
                l = gt.iloc[-1]
                konteks += f"TREN 50H: hari ke-{len(gt)} | Close {l['Close']} vs MA20 {l['MA20_close']:.0f} | Vol terakhir {l['Volume']:.0f} vs MA5 {l['MA5_vol']:.0f} / MA20 {l['MA20_vol']:.0f} / MA50 {l['MA50_vol']:.0f}\n"

            if aksi == "otopsi":
                st.markdown(f"### 🩺 Otopsi {ticker_inp} — {tanggal_inp}")
                if ringkas:
                    st.dataframe(pd.DataFrame([ringkas]), width="stretch", hide_index=True)
                st.markdown("**Ciri anomali yang terdeteksi mesin:**")
                st.markdown("\n".join(f"- {x}" for x in ciri) if ciri else "- Tidak ada anomali besar; hari itu tenang.")
                pertanyaan = f"Jelaskan secara naratif mengapa pergerakan {ticker_inp} pada {tanggal_inp} penting/tidak sebagai persiapan ledakan hari berikutnya."
            elif aksi == "lolos":
                gagal = kenapa_lolos(row_h1)
                st.markdown(f"### 🚫 Kenapa {ticker_inp} tidak masuk screener pada {tanggal_inp}?")
                for i, buruk in gagal.items():
                    st.markdown(f"- **Rumus {i} gagal:** " + ", ".join(buruk))
                konteks += f"SYARAT RUMUS YANG GAGAL: {gagal}\n"
                pertanyaan = f"Berdasarkan syarat yang gagal ini, jelaskan kenapa radar melewatkan {ticker_inp} dan ciri mana yang sebenarnya sudah memberi petunjuk."
            elif aksi == "tren":
                st.markdown(f"### 📈 Tren 50H {ticker_inp}")
                if gt is None:
                    st.warning("Buku Besar belum punya riwayat saham ini.")
                else:
                    st.line_chart(gt.set_index("Tanggal")[["Close", "MA20_close"]])
                    st.bar_chart(gt.set_index("Tanggal")[["Volume"]])
                pertanyaan = f"Interpretasikan tren 50 hari {ticker_inp}: ada build-up senyap atau tidak?"
            elif aksi == "gapup":
                cek = [
                    ("Tutup dekat high intraday (≥98%)", ringkas and ringkas["Close"] >= 0.98 * ringkas["High"]),
                    ("Swing intraday ≥5%", ringkas and ringkas["Swing_%"] >= 5),
                    ("Volume >2x MA20 volume", gt is not None and len(gt) > 1 and gt['Volume'].iloc[-1] > 2 * gt['MA20_vol'].iloc[-1]),
                    ("Tekanan akhir Dominan Beli", "Beli" in str(row_h1.get("Tekanan Bandar", row_h1.get("Tekanan")))),
                    ("A/D Akumulasi", "Akumulasi" in str(row_h1.get("Kekuatan A/D", row_h1.get("AD")))),
                    ("Supply tidak banjir", "Banjir" not in str(row_h1.get("Kondisi Supply", row_h1.get("Supply")))),
                ]
                skor = sum(1 for _, ok in cek if ok)
                st.markdown(f"### 🎯 Checklist siap gap-up {ticker_inp} — skor {skor}/{len(cek)}")
                for lab, ok in cek:
                    st.markdown(f"- {'✅' if ok else '❌'} {lab}")
                st.markdown(f"**Kesimpulan mesin:** {'SIAP GAP-UP' if skor >= 4 else 'MERAGUKAN' if skor >= 2 else 'TIDAK SIAP'} (angka oleh mesin, bukan AI)")
                konteks += f"CHECKLIST GAPUP: skor {skor}/{len(cek)}\n"
                pertanyaan = "Beri opini singkat atas checklist gap-up ini."
            elif aksi == "dna":
                pertanyaan = f"Sebut dan jelaskan ciri-ciri ledakan yang terlihat pada {ticker_inp} tanggal {tanggal_inp} berdasarkan BLOK DATA, dalam bentuk daftar ciri TERLIHAT vs TIDAK TERLIHAT."
            elif aksi == "sesi":
                if df_day.empty:
                    st.warning("Arsip intraday tanggal itu tidak tersedia.")
                else:
                    gs = df_day[df_day["Ticker"] == ticker_inp].copy()
                    cw = next((c for c in ["Waktu Update", "Terakhir Update"] if c in gs.columns), gs.columns[0])
                    gs["_jam"] = gs[cw].astype(str).str.split(" ").str[-1].str[:5]
                    gs = gs[gs["_jam"] >= "14:00"]
                    st.dataframe(gs[["_jam", "Harga (Rp)", "Volume", "Change (%)", "Tekanan Bandar"]].tail(20), width="stretch", hide_index=True)
                pertanyaan = f"Analisis sesi akhir (14:00-tutup) {ticker_inp} pada {tanggal_inp}: ada persiapan mark-up apa?"
            else:
                pertanyaan = f"Berdasarkan kasus {ticker_inp} {tanggal_inp} yang lolos radar, usulkan 1 rumus/filter BARU yang konkret."

            with st.spinner("Mesin menghitung + AI menyusun narasi..."):
                jawab, mesin = narasi_ai(konteks, pertanyaan)
            st.markdown(jawab)
            st.caption(f"⚡ Narasi via {mesin} | angka dihitung lokal.")
            simpan_kasus({"tanggal_otopsi": str(datetime.utcnow() + pd.Timedelta(hours=7))[:19],
                          "ticker": ticker_inp, "tanggal_data": tanggal_inp, "mode": aksi,
                          "ciri": ciri, "ringkas": ringkas})

    st.markdown("---")
    st.markdown("### 🗨️ Obrolan bebas (konteks: data lokal Anda)")
    if "chat_detektif" not in st.session_state:
        st.session_state["chat_detektif"] = []
    for m in st.session_state["chat_detektif"]:
        with st.chat_message(m["role"]):
            st.markdown(m["content"])
    if pesan := st.chat_input("Tanya apa saja: analisa, edukasi, atau lanjutan otopsi di atas..."):
        st.session_state["chat_detektif"].append({"role": "user", "content": pesan})
        with st.chat_message("user"):
            st.markdown(pesan)
        with st.chat_message("assistant"):
            with st.spinner("Berpikir..."):
                ctx = ""
                tk = re.findall(r"\b[A-Z]{4}\b", pesan.upper())
                tk = [t for t in tk if not lb.empty and t in set(lb["Ticker"])] or (tk[:1] if tk else [])
                for t in tk[:2]:
                    gt = tren_50h(t)
                    if gt is not None and len(gt):
                        l = gt.iloc[-1]
                        ctx += f"{t}: close {l['Close']} swing terakhir {l['Swing_%']}% vol {l['Volume']:.0f} (MA20 {l['MA20_vol']:.0f})\n"
                jawab, mesin = narasi_ai(ctx or "(tidak ada data lokal relevan)", pesan)
            st.markdown(jawab)
            st.caption(f"⚡ via {mesin}")
        st.session_state["chat_detektif"].append({"role": "assistant", "content": jawab})
