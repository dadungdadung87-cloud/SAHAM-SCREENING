"""Styling CSS dan formatter/pewarnaan tabel Streamlit untuk app.py."""
import io
import random
import pandas as pd
import streamlit as st


def inject_css():
    """Pasang tema visual dark fintech untuk AlgoTrade Screener Pro."""
    st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;600&display=swap');

    :root {
        --bg-primary: #0a0f1e;
        --bg-secondary: #101830;
        --bg-tertiary: #1a2440;
        --border-color: #233152;
        --border-soft: #1c2942;
        --text-primary: #f1f5f9;
        --text-secondary: #b8c4d9;
        --text-muted: #7c8aa5;
        --accent-blue: #22d3ee;
        --accent-indigo: #6366f1;
        --accent-emerald: #34d399;
        --success: #10b981;
        --danger: #f43f5e;
        --warning: #f59e0b;
        --radius-sm: 8px;
        --radius-md: 12px;
        --radius-lg: 16px;
        --shadow-sm: 0 2px 8px rgba(2,6,23,0.45);
        --shadow-md: 0 8px 24px rgba(2,6,23,0.55);
        --shadow-glow: 0 0 24px rgba(34,211,238,0.15);
    }

    .stApp {
        background:
            radial-gradient(1200px 500px at 15% -5%, rgba(34,211,238,0.07) 0%, transparent 55%),
            radial-gradient(900px 450px at 90% 0%, rgba(99,102,241,0.08) 0%, transparent 50%),
            linear-gradient(180deg, #0a0f1e 0%, #0c1327 100%);
        background-attachment: fixed;
    }

    html, body, [class*="css"], .stApp {
        font-family: 'Plus Jakarta Sans', system-ui, sans-serif;
        color: var(--text-secondary);
    }
    code, pre, [data-testid="stMarkdownContainer"] code, .stCode {
        font-family: 'JetBrains Mono', monospace !important;
    }

    .main-header {
        background: linear-gradient(135deg, rgba(34,211,238,0.10) 0%, rgba(99,102,241,0.12) 55%, rgba(16,24,48,0.4) 100%);
        border: 1px solid var(--border-color);
        border-radius: var(--radius-lg);
        padding: 22px 28px;
        margin-bottom: 18px;
        box-shadow: var(--shadow-md), var(--shadow-glow);
        position: relative;
        overflow: hidden;
    }
    .main-header::before {
        content: "";
        position: absolute; inset: 0 0 auto 0; height: 3px;
        background: linear-gradient(90deg, #22d3ee, #6366f1, #34d399);
    }

    h1 {
        font-weight: 800;
        font-size: 2.05rem;
        letter-spacing: -0.02em;
        background: linear-gradient(100deg, #67e8f9 0%, #a5b4fc 60%, #6ee7b7 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
        padding-bottom: 6px;
        margin-bottom: 6px;
    }
    h2 { color: var(--text-primary); font-weight: 700; letter-spacing: -0.01em;
         border-left: 4px solid var(--accent-blue); padding-left: 12px; }
    h3 { color: var(--text-primary); font-weight: 700; }
    h4 { color: var(--text-secondary); font-weight: 600; margin-top: 4px; }
    .stMarkdown p { color: var(--text-secondary); line-height: 1.6; }
    a { color: var(--accent-blue); }

    @keyframes fadeUp { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: translateY(0); } }
    [data-testid="stVerticalBlock"] > div { animation: fadeUp 0.35s ease both; }

    .stDataFrame {
        border-radius: var(--radius-lg);
        overflow: hidden;
        box-shadow: var(--shadow-md);
        border: 1px solid var(--border-color);
        background: var(--bg-secondary);
    }
    .stDataFrame thead tr th {
        font-weight: 700 !important;
        font-size: 0.75rem !important;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        background-color: var(--bg-tertiary) !important;
        color: var(--accent-blue) !important;
        padding: 12px 14px !important;
        border-bottom: 2px solid rgba(34,211,238,0.4) !important;
    }
    .stDataFrame tbody td {
        padding: 10px 14px !important;
        font-size: 0.88rem !important;
        border-bottom: 1px solid var(--border-soft) !important;
    }
    .stDataFrame tbody tr:nth-child(even) { background-color: rgba(26,36,64,0.4); }
    .stDataFrame tbody tr:hover { background-color: rgba(34,211,238,0.07) !important; transition: background 0.15s ease; }

    .metric-container {
        border-radius: var(--radius-lg);
        padding: 20px 14px;
        text-align: center;
        border: 1px solid var(--border-color);
        background: linear-gradient(160deg, var(--bg-secondary) 0%, var(--bg-primary) 130%);
        color: var(--text-primary);
        margin-bottom: 18px;
        box-shadow: var(--shadow-sm);
        transition: transform 0.2s ease, box-shadow 0.2s ease, border-color 0.2s ease;
        position: relative;
        overflow: hidden;
    }
    .metric-container::after {
        content: "";
        position: absolute; top: 0; left: 0; right: 0; height: 2px;
        background: linear-gradient(90deg, transparent, rgba(34,211,238,0.55), transparent);
    }
    .metric-container:hover { transform: translateY(-3px); box-shadow: var(--shadow-md), var(--shadow-glow); border-color: rgba(34,211,238,0.4); }
    .metric-container h3 { font-size: 0.92rem; color: var(--text-muted); font-weight: 600; }
    .metric-container h2 { font-size: 1.9rem; border: none; padding: 0; color: var(--text-primary); }

    [data-testid="stMetric"] {
        background: linear-gradient(160deg, var(--bg-secondary) 0%, var(--bg-primary) 130%);
        border: 1px solid var(--border-color);
        border-radius: var(--radius-md);
        padding: 14px 16px;
        box-shadow: var(--shadow-sm);
    }
    [data-testid="stMetricLabel"] p { color: var(--text-muted) !important; font-size: 0.82rem !important; }
    [data-testid="stMetricValue"] { color: var(--text-primary); font-weight: 700; }

    .bandar-box {
        border-left: 4px solid var(--danger);
        background: linear-gradient(90deg, rgba(244,63,94,0.09) 0%, transparent 100%);
        padding: 14px 18px;
        border-radius: var(--radius-sm);
        margin-bottom: 14px;
        color: var(--text-secondary);
    }
    .bandar-box-green {
        border-left: 4px solid var(--accent-emerald);
        background: linear-gradient(90deg, rgba(16,185,129,0.09) 0%, transparent 100%);
        padding: 14px 18px;
        border-radius: var(--radius-sm);
        margin-bottom: 14px;
        color: var(--text-secondary);
    }

    .stTabs [data-baseweb="tab-list"] {
        gap: 10px;
        border-bottom: 1px solid var(--border-color);
        padding-bottom: 2px;
    }
    .stTabs [data-baseweb="tab"] {
        height: 46px;
        font-weight: 600;
        font-size: 0.92rem;
        padding: 0 20px;
        border-radius: var(--radius-sm);
        color: var(--text-muted);
        transition: all 0.18s ease;
    }
    .stTabs [data-baseweb="tab"]:hover { color: var(--text-primary); background: rgba(34,211,238,0.06); }
    .stTabs [aria-selected="true"] {
        background: linear-gradient(135deg, rgba(34,211,238,0.14) 0%, rgba(99,102,241,0.14) 100%) !important;
        border-bottom: 3px solid var(--accent-blue) !important;
        color: var(--text-primary) !important;
        box-shadow: 0 4px 14px rgba(34,211,238,0.10);
    }

    .view-mode-container {
        background: linear-gradient(135deg, var(--bg-primary) 0%, var(--bg-secondary) 100%);
        padding: 12px 18px;
        border-radius: var(--radius-md);
        margin-bottom: 14px;
        border: 1px solid var(--border-color);
    }
    .streamlit-expander {
        border-radius: var(--radius-md) !important;
        border: 1px solid var(--border-color) !important;
        overflow: hidden;
        background: var(--bg-secondary);
    }

    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #080d1a 0%, #0d1528 100%);
        border-right: 1px solid var(--border-color);
    }
    section[data-testid="stSidebar"] .stMarkdown h1 { font-size: 1.05rem; color: var(--accent-blue); }

    .stButton > button {
        border-radius: var(--radius-sm);
        font-weight: 600;
        font-size: 0.88rem;
        transition: all 0.16s ease;
        border: 1px solid var(--border-color);
        background: var(--bg-secondary);
        color: var(--text-secondary);
    }
    .stButton > button:hover {
        border-color: var(--accent-blue);
        color: var(--text-primary);
        background-color: rgba(34,211,238,0.08);
        transform: translateY(-1px);
        box-shadow: 0 4px 14px rgba(34,211,238,0.12);
    }
    .stButton > button[kind="primary"], .stButton > button[data-testid="baseButton-primary"] {
        background: linear-gradient(135deg, #0891b2 0%, #4f46e5 100%) !important;
        border: none !important;
        color: #fff !important;
        box-shadow: 0 4px 16px rgba(34,211,238,0.25);
    }
    .stButton > button[kind="primary"]:hover { filter: brightness(1.12); transform: translateY(-1px); }
    .stDownloadButton > button {
        background: linear-gradient(135deg, var(--bg-tertiary) 0%, var(--bg-secondary) 100%);
        border: 1px solid rgba(34,211,238,0.45);
        color: var(--accent-blue);
    }

    .stSelectbox, .stNumberInput, .stTextInput { margin-bottom: 8px; }
    [data-baseweb="input"], [data-baseweb="select"] > div {
        background-color: var(--bg-secondary) !important;
        border-color: var(--border-color) !important;
    }

    .stMarkdown hr { margin: 20px 0; border-color: var(--border-soft); }
    .stVerticalBlock > div { gap: 0.6rem; }
    .stAlert { border-radius: var(--radius-md) !important; border: 1px solid var(--border-color); }

    ::-webkit-scrollbar { width: 10px; height: 10px; }
    ::-webkit-scrollbar-track { background: var(--bg-primary); }
    ::-webkit-scrollbar-thumb { background: var(--bg-tertiary); border-radius: 8px; border: 2px solid var(--bg-primary); }
    ::-webkit-scrollbar-thumb:hover { background: #2c3d63; }
    </style>
    """, unsafe_allow_html=True)


def format_skor(s):
    return "⭐" * int(s) if pd.notna(s) and int(s) > 0 else "-"


def format_pct(v):
    return f"{'▲ ' if v > 0 else '▼ '}{v:+.2f}%" if pd.notna(v) and v != 0 else "0.00%"


def format_mom(v):
    return "▲ Positif" if v == "Positif" else ("▼ Negatif" if v == "Negatif" else v)


def format_desimal(v):
    return f"{v:.2f}" if pd.notna(v) and v != 0 else "-"


def format_angka(v):
    return f"{int(v):,}".replace(",", ".") if pd.notna(v) else "-"


def format_singkat_vol(v):
    if pd.isna(v):
        return "-"
    if v >= 1_000_000:
        return f"{v / 1_000_000:.2f} M Lot"
    if v >= 1_000:
        return f"{v / 1_000:.2f} K Lot"
    return f"{v:.0f} Lot"


def format_singkat_rp(v):
    if pd.isna(v) or v == 0:
        return "-"
    if v >= 1_000_000_000_000:
        return f"🔥 Rp {v / 1_000_000_000_000:.2f} T"
    if v >= 1_000_000_000:
        return f"💰 Rp {v / 1_000_000_000:.2f} M"
    if v >= 1_000_000:
        return f"🪙 Rp {v / 1_000_000:.2f} Jt"
    return f"Rp {v:,.0f}".replace(",", ".")


def warna_tabel(val):
    if isinstance(val, (int, float)):
        return 'color: #22c55e; font-weight: 600;' if val > 0 else ('color: #ef4444; font-weight: 600;' if val < 0 else '')
    if isinstance(val, str):
        if any(x in val for x in [
            "Positif", "Uptrend", "BELI", "Breakout Upper", "Bottom Rebound", "DALAM AKUISISI", "Rendah", "▲",
            "Golden Cross", "Bullish", "Tembus MA20", "Akumulasi", "Big Cap", "Gap Up", "Dominan Beli", "Undervalued",
            "Marubozu", "Dekat Support", "Hammer", "Di Atas VWAP", "Sultan", "Ledakan Ekstrem", "Solid", "Mark-Up",
            "Jarum Bawah", "Naik", "Open = Low", "Sangat Menarik", "Perfect Uptrend", "Awal Reversal", "Acc"
        ]):
            return 'color: #22c55e; font-weight: 600;'
        if any(x in val for x in [
            "Negatif", "Downtrend", "WAIT & SEE", "Tinggi", "▼", "Death Cross", "Bearish", "Distribusi", "Small Cap",
            "Gap Down", "Dominan Jual", "Overvalued", "Rawan Pucuk", "Di Bawah VWAP", "Gorengan Sepi", "Sepi",
            "Tiang Jemuran", "Mark-Down", "Turun", "Open = High", "Tidak Ideal", "Strong Downtrend", "Dist",
            "Token Mati", "Gagal", "Timeout"
        ]):
            return 'color: #ef4444; font-weight: 600;'
        if val == "> 1 Miliar":
            return 'color: #3b82f6; font-weight: 600;'
        if any(x in val for x in [
            "Squeeze", "RENCANA AKUISISI", "Sedang", "Mid Cap", "Seimbang", "Fair Value", "Area Tengah", "Doji",
            "Ritel Aktif", "Anomali", "Accumulation", "Sideways", "Ideal", "Menengah", "Konsolidasi / Transisi", "Neutral"
        ]):
            return 'color: #eab308; font-weight: 600;'
        if "⭐" in val:
            return 'color: #22c55e;' if len(val) >= 6 else 'color: #ef4444;'
    return ''


def render_salin_dengan_acak(daftar_ticker, key_state, key_btn):
    sumber = "|".join(daftar_ticker)
    key_sumber = f"{key_state}_sumber"
    if st.session_state.get(key_sumber) != sumber:
        st.session_state[key_state] = daftar_ticker[:]
        st.session_state[key_sumber] = sumber

    def _acak():
        urutan_lama = st.session_state.get(key_state, [])
        urutan_baru = urutan_lama[:]
        if len(urutan_baru) > 1:
            while urutan_baru == urutan_lama:
                random.shuffle(urutan_baru)
        st.session_state[key_state] = urutan_baru

    st.markdown("**📋 Salin Daftar Saham:**")
    col_kode, col_btn = st.columns([12, 1])
    with col_kode:
        st.code("\n".join(st.session_state.get(key_state, daftar_ticker)), language="text")
    with col_btn:
        st.button("🔀", key=key_btn, on_click=_acak, use_container_width=True,
                  help="Acak urutan — dijamin berbeda setiap klik")


def render_strategy_table(df_subset, file_name):
    if not df_subset.empty:
        df_subset = df_subset.copy()
        sort_cols = [c for c in ['Total Score', 'Volume'] if c in df_subset.columns]
        if sort_cols:
            df_subset = df_subset.sort_values(by=sort_cols, ascending=[False, False]).reset_index(drop=True)
        if "Total Score" in df_subset.columns:
            df_subset["Total Score"] = df_subset["Total Score"].apply(format_skor)

        kolom_utama = ["Ticker", "Harga (Rp)", "Change (%)", "Value Transaksi", "Volume", "Total Score", "Auto Trading Plan"]
        kolom_tambahan = [
            "Kelas Transaksi", "Broksum", "Trend MA (5,20,50)", "RVOL (Anomali Vol)", "Tekanan Bandar",
            "Status Bandar", "Kekuatan A/D", "Sinyal Cuci Barang", "Status BB", "MA Signal"
        ]
        kolom_tampil = [c for c in kolom_utama + kolom_tambahan if c in df_subset.columns]

        styler = df_subset[kolom_tampil].style.format({
            "Harga (Rp)": format_angka,
            "Volume": format_angka,
            "Change (%)": format_pct,
            "Value Transaksi": format_singkat_rp,
        })
        subset_warna = [c for c in kolom_tampil if c not in ["Ticker", "Auto Trading Plan"]]
        tabel_jadi = styler.map(warna_tabel, subset=subset_warna) if hasattr(styler, 'map') else styler.applymap(warna_tabel, subset=subset_warna)

        st.dataframe(tabel_jadi, use_container_width=True, hide_index=True)

        c1, c2 = st.columns([1, 1])
        buffer = io.BytesIO()
        with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
            tabel_jadi.to_excel(writer, index=False, sheet_name='Screener')
        c1.download_button(
            label=f"📥 Download {file_name} (Excel)",
            data=buffer.getvalue(),
            file_name=f"{file_name}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            key=f"dl_{file_name}",
        )
        with c2:
            render_salin_dengan_acak(
                df_subset["Ticker"].tolist(),
                key_state=f"acak_{file_name}",
                key_btn=f"btn_acak_{file_name}",
            )
            st.caption("Klik icon 'Copy' untuk paste ke Tab AI — atau 🔀 untuk acak urutan.")
    else:
        st.info("🔍 Belum ada pergerakan saham yang memenuhi kriteria strategi ini pada sesi saat ini.")
