"""AlgoTrade Screener Pro — Orchestrator Streamlit modular (7 tab)."""
import json
import os
import sys
import time
import streamlit as st

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

st.set_page_config(page_title="Screener Saham IHSG", layout="wide", initial_sidebar_state="expanded")

try:
    from streamlit_autorefresh import st_autorefresh
    AUTOREFRESH_OK = True
except Exception:
    AUTOREFRESH_OK = False
    st_autorefresh = None

import sidang_lib
from services import data_loader as dl
from services import ui_theme as ui
from services.tab_asisten_ai import render_tab_asisten_ai
from services.tab_market_screener import render_tab_market, render_tab_screener
from services.tab_portofolio import render_tab_portofolio
from services.tab_riwayat_detektif import render_tab_detektif, render_tab_riwayat
from services.tab_v7 import render_tab_v7

ui.inject_css()

MASTER_FILTERS = dl.load_master_filters()
daftar_preset_aktif = dl.muat_preset(MASTER_FILTERS)
if "preset_selector" not in st.session_state:
    st.session_state.preset_selector = "Matikan Preset (Manual)"


def apply_preset():
    if st.session_state.preset_selector != "Matikan Preset (Manual)":
        for k, v in daftar_preset_aktif[st.session_state.preset_selector].items():
            if k in MASTER_FILTERS:
                st.session_state[f"main_{k}"] = v


def manual_override():
    st.session_state.preset_selector = "Matikan Preset (Manual)"


df_hasil, SUMBER_DATA, SUMBER_FUND = dl.load_data_and_metadata()
REJIM_PASAR, SKOR_RUMUS = dl.muat_rejim_dan_skor(BASE_DIR)

# =====================================================================
# SIDEBAR & HEADER
# =====================================================================
if not df_hasil.empty and "Terakhir Update" in df_hasil.columns:
    waktu_update = str(df_hasil["Terakhir Update"].iloc[0]) + " WIB"
    st.sidebar.markdown(f"""
        <div style="border: 2px solid #06b6d4; padding: 10px; border-radius: 4px; text-align: center; margin-bottom: 15px; background-color: #0f172a; box-shadow: 0 4px 6px rgba(0,0,0,0.3);">
            <span style="font-size: 12px; color: #94a3b8; font-weight: 600;">Waktu Terakhir Update:</span><br>
            <strong style="color: #06b6d4; font-size: 14px;">{waktu_update}</strong>
        </div>
    """, unsafe_allow_html=True)

st.sidebar.caption(f"📡 Sumber Data: {SUMBER_DATA}")
if REJIM_PASAR:
    _kes = REJIM_PASAR.get("kesimpulan", "")
    _ikon = "🟢" if _kes == "RAMAI" else ("🔴" if _kes == "HATI-HATI" else "🟡")
    st.sidebar.markdown(
        f"""<div style="border:1px solid #334155;border-radius:8px;padding:8px 10px;margin:4px 0;background:#0f172a">
        <span style="font-size:11px;color:#94a3b8">🧭 REJIM PASAR: <b style="color:#f8fafc">{_kes}</b></span><br>
        <span style="font-size:11px;color:#94a3b8">{_ikon} {REJIM_PASAR.get('naik', 0)} naik / {REJIM_PASAR.get('turun', 0)} turun (breadth {REJIM_PASAR.get('breadth', 0)})</span>
        </div>""", unsafe_allow_html=True)
if SKOR_RUMUS:
    _top3 = sorted(SKOR_RUMUS.items(), key=lambda x: -x[1].get("rate", 0))[:3]
    _txt = " · ".join(f"{k}: {v.get('rate', 0)}%" for k, v in _top3 if v.get("trades"))
    if _txt:
        st.sidebar.caption(f"🎯 Skor rumus (naik≥5% dlm 3 hari): {_txt}")
if SUMBER_FUND:
    st.sidebar.caption(SUMBER_FUND)

if st.sidebar.button("🔃 Sync & Muat Ulang Data Server", use_container_width=True):
    with st.spinner("Menarik data terbaru dari Cloudflare R2..."):
        time.sleep(1)
    st.cache_data.clear()
    st.rerun()

if st.sidebar.button("🔄 Refresh Sekarang", use_container_width=True, help="Bersihkan cache tampilan agar data terbaru termuat tanpa pindah tab."):
    st.cache_data.clear()
    st.rerun()

PRESET_UI_TAMPIL = False
if PRESET_UI_TAMPIL:
    st.sidebar.title("⚙️ Preset Filter Cepat")
    st.sidebar.info("Gunakan **'BSJP (Beli Sore 15:45)'** untuk mencari saham yang mantap dibeli sebelum penutupan bursa! (Auto SELL semua sisa posisi jam 15:00)")
    opsi_preset = ["Matikan Preset (Manual)"] + list(daftar_preset_aktif.keys())
    idx_default = opsi_preset.index(st.session_state.preset_selector) if st.session_state.preset_selector in opsi_preset else 0
    st.sidebar.selectbox("📌 Pilih Preset Aktif:", opsi_preset, index=idx_default, key="preset_selector", on_change=apply_preset)
    kustom_presets = json.load(open(dl.FILE_PRESET)) if os.path.exists(dl.FILE_PRESET) else {}
    with st.sidebar.expander("🛠️ Manajemen Preset Kustom"):
        tab_edit, tab_hapus = st.tabs(["📝 Buat/Edit", "🗑️ Hapus"])
        with tab_edit:
            opsi_edit = ["-- Buat Baru --"] + list(kustom_presets.keys())
            pilih_edit = st.selectbox("Pilih Preset:", opsi_edit, key="select_edit")
            nama_preset_baru = st.text_input(
                "Nama Preset Baru:" if pilih_edit == "-- Buat Baru --" else "Simpan sebagai:",
                value="" if pilih_edit == "-- Buat Baru --" else pilih_edit,
                key="nama_preset_edit",
            )
            nilai_awal = {k: info['options'][0] for k, info in MASTER_FILTERS.items()} if pilih_edit == "-- Buat Baru --" else kustom_presets[pilih_edit]
            kustom_input = {
                k: st.selectbox(f"P-{info['label']}", info['options'],
                                index=info['options'].index(nilai_awal.get(k, info['options'][0])) if nilai_awal.get(k, info['options'][0]) in info['options'] else 0,
                                key=f"edit_{k}")
                for k, info in MASTER_FILTERS.items()
            }
            if st.button("💾 Simpan Preset") and nama_preset_baru.strip():
                if pilih_edit != "-- Buat Baru --" and pilih_edit != nama_preset_baru.strip():
                    del kustom_presets[pilih_edit]
                kustom_presets[nama_preset_baru.strip()] = kustom_input
                json.dump(kustom_presets, open(dl.FILE_PRESET, "w"), indent=4)
                st.session_state.preset_selector = nama_preset_baru.strip()
                st.success("Preset berhasil disimpan!")
                st.rerun()
        with tab_hapus:
            if kustom_presets:
                pilih_hapus = st.selectbox("Pilih Preset untuk Dihapus:", list(kustom_presets.keys()))
                if st.button("🗑️ Hapus Preset"):
                    del kustom_presets[pilih_hapus]
                    json.dump(kustom_presets, open(dl.FILE_PRESET, "w"), indent=4)
                    if st.session_state.preset_selector == pilih_hapus:
                        st.session_state.preset_selector = "Matikan Preset (Manual)"
                    st.rerun()
            else:
                st.info("Belum ada preset kustom.")

st.markdown("""
<div class="main-header">
  <h1 style="margin:0 0 6px 0;">⚡ AlgoTrade Screener <span style="font-weight:500;opacity:.85;">Pro</span></h1>
  <p style="margin:0;color:var(--text-secondary);font-size:0.98rem;">
    Detektor Jejak Bandar · Anomali Volume · Strategi BSJP — <span style="color:var(--accent-blue);font-weight:600;">IHSG Ultimate</span>
  </p>
</div>
""", unsafe_allow_html=True)

# =====================================================================
# ROUTING 7 TAB (SATU SUMBER RUMUS v6.2 DARI sidang_lib.hitung_rumus)
# =====================================================================
if df_hasil.empty:
    st.warning("⏳ Data `hasil_screener.csv` belum tersedia atau kosong.")
else:
    @st.cache_data(ttl=120, show_spinner=False)
    def _hitung_rumus_cached(_stempel, _df):
        return sidang_lib.hitung_rumus(_df)

    _stempel_data = str(df_hasil["Terakhir Update"].iloc[0]) if "Terakhir Update" in df_hasil.columns else "kosong"
    daftar_rumus_v6 = _hitung_rumus_cached(_stempel_data, df_hasil)

    tab1, tab2, tab3, tab4, tab5, tab6, tab7 = st.tabs([
        "📊 Market Overview",
        "📌 Screener Utama",
        "🤖 Asisten AI Spesial",
        "💼 Portofolio Bot",
        "📚 Riwayat Transaksi",
        "🕵️ Detektif Ledakan & Chat",
        "🎯 BSJP Tepat Sasaran v7",
    ])

    with tab1:
        render_tab_market(df_hasil, REJIM_PASAR)
    with tab2:
        render_tab_screener(df_hasil, MASTER_FILTERS, manual_override)
    with tab3:
        render_tab_asisten_ai(df_hasil, daftar_rumus_v6, AUTOREFRESH_OK, st_autorefresh)
    with tab4:
        render_tab_portofolio()
    with tab5:
        render_tab_riwayat()
    with tab6:
        render_tab_detektif(df_hasil)
    with tab7:
        render_tab_v7(df_hasil, daftar_rumus_v6)
