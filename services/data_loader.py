"""Loader data market, arsip R2/lokal, konfigurasi filter, preset, dan cache portofolio."""
import glob
import json
import os
import tempfile
import pandas as pd
import streamlit as st
import r2_client

FILE_CONFIG = "config_web.json"
FILE_PRESET = "preset_kustom.json"
FILE_HASIL = "Database/hasil_screener.csv"
FILE_AKUISISI = "Database/data_akuisisi.csv"
KEY_LEDGER = "Buku_Besar/ringkasan_harian.csv.gz"

DEFAULT_CONFIG = {
    "MASTER_FILTERS": {
        "Kategori": {"label": "🏢 Kategori Saham", "options": ["Semua", "Big Cap (Lapis 1)", "Mid Cap (Lapis 2)", "Small Cap (Lapis 3)", "Mid Cap (Lapis 2) + Small Cap (Lapis 3)"]},
        "Status Open": {"label": "🌅 Sinyal Open", "options": ["Semua", "Open = Low (Bullish Kuat)", "Open = High (Tekanan Jual)", "Normal"]},
        "Risk/Reward Ratio": {"label": "⚖️ Risk/Reward", "options": ["Semua", "Sangat Menarik (> 1:3)", "Ideal (1:2)", "Menengah (1:1)", "Tidak Ideal (< 1:1)", "Di Area Support"]},
        "Kelas Transaksi": {"label": "💸 Kelas Transaksi", "options": ["Semua", "Sultan (> 50M/hari)", "Ritel Aktif (5M - 50M)", "Gorengan Sepi (< 5M)"]},
        "Sinyal Cuci Barang": {"label": "🧹 Sinyal Shakeout", "options": ["Semua", "Jarum Bawah (Sinyal Pantulan Kuat)", "Normal"]},
        "Valuasi": {"label": "💎 Valuasi Fundamental", "options": ["Semua", "Undervalued (Murah)", "Fair Value (Wajar)", "Overvalued (Mahal)"]},
        "Posisi VWAP": {"label": "⚖️ Posisi thd VWAP", "options": ["Semua", "Di Atas VWAP (Kuat)", "Di Bawah VWAP (Lemah)", "Persis di VWAP"]},
        "Fase Siklus Bandar": {"label": "🔄 Siklus Wyckoff", "options": ["Semua", "Accumulation (Kumpul Barang)", "Mark-Up (Fase Pesta)", "Distribution (Fase Jualan)", "Mark-Down (Fase Runtuh)", "Sideways"]},
        "RVOL (Anomali Vol)": {"label": "🌋 Ledakan Volume", "options": ["Semua", "Ledakan Ekstrem (> 300%)", "Anomali Tinggi (150-300%)", "Normal (50-150%)", "Sepi (< 50%)"]},
        "Karakter Gorengan": {"label": "🕵️ Karakter Saham", "options": ["Semua", "Spesialis Tiang Jemuran (Banting Pucuk)", "Solid (Jarang Dibanting)", "Normal"]},
        "Status Bandar": {"label": "🕵️ Status Bandar", "options": ["Semua", "Akumulasi Kuat", "Distribusi Kuat", "Normal"]},
        "Tekanan Bandar": {"label": "⚔️ Tekanan Harian", "options": ["Semua", "Dominan Beli (Hajar Kanan)", "Dominan Jual (Guyur)", "Seimbang / Adu Mekanik"]},
        "Kekuatan A/D": {"label": "🧠 Smart Money (A/D)", "options": ["Semua", "Akumulasi Pro (Smart Money)", "Distribusi Pro (Guyuran)", "Netral"]},
        "OBV Trend": {"label": "🌊 Tren Uang (OBV)", "options": ["Semua", "Akumulasi (Naik)", "Distribusi (Turun)", "Netral"]},
        "Pola Candle": {"label": "🕯️ Price Action", "options": ["Semua", "Marubozu (Strong Bullish)", "Hammer (Potensi Reversal)", "Doji (Ragu-ragu)", "Normal"]},
        "Posisi Entry": {"label": "🎯 Jarak ke Support", "options": ["Semua", "Dekat Support (Low Risk)", "Area Tengah", "Rawan Pucuk (High Risk)"]},
        "Vol Breakout": {"label": "🔊 Volume", "options": ["Semua", "Tembus MA20", "Normal"]},
        "RSI (14D)": {"label": "📊 RSI (14D)", "options": ["Semua", "> 50 (Bullish)", "<= 50 (Bearish)"]},
        "MA Signal": {"label": "📈 Tren (MA20)", "options": ["Semua", "Uptrend", "Downtrend"]},
        "Momentum": {"label": "⚡ Momentum", "options": ["Semua", "Positif", "Negatif"]},
        "Total Score": {"label": "⭐ Total Score", "options": ["Semua", 10, 9, 8, 7, 6, 5, 4, 3, 2, 1, 0]},
        "Rekomendasi": {"label": "🎯 Rekomendasi", "options": ["Semua", "BELI", "WAIT & SEE"]},
        "Likuiditas": {"label": "💧 Likuiditas", "options": ["Semua", "> 1 Miliar", "< 1 Miliar"]},
        "Status BB": {"label": "🌐 Bollinger Bands", "options": ["Semua", "Squeeze", "Bottom Rebound", "Breakout Upper", "Normal"]},
        "MA Cross": {"label": "🔀 MA Cross (5/20)", "options": ["Semua", "Golden Cross", "Bullish", "Death Cross", "Bearish"]},
        "Risiko": {"label": "⚠️ Risiko Volatilitas", "options": ["Semua", "Tinggi", "Sedang", "Rendah"]},
        "Status Akuisisi": {"label": "🤝 Sentimen Akuisisi", "options": ["Semua", "TIDAK ADA", "RENCANA AKUISISI", "DALAM AKUISISI"]},
        "MACD": {"label": "📈 MACD", "options": ["Semua", "Strong Bullish", "Bullish MACD", "Strong Bearish", "Bearish MACD"]},
        "Status Stochastic": {"label": "🌊 Stochastic", "options": ["Semua", "Oversold (Jenuh Jual - Peluang)", "Golden Cross (Awal Bullish)", "Overbought (Jenuh Beli - Rawan)", "Death Cross (Awal Bearish)", "Netral / Sideways"]},
        "Status Sentimen": {"label": "📰 Sentimen Berita", "options": ["Semua", "Sentimen Positif 📰", "Sentimen Negatif ⚠️", "Netral / Sepi Berita"]},
        "Prediksi Machine Learning": {"label": "🧠 AI Machine Learning", "options": ["Semua", "🔥 ANOMALI BANDAR (Siap Ledakan)", "⚠️ Anomali (Sudah Terbang)", "Biasa / Mengikuti Pasar"]},
        "Kondisi Supply": {"label": "🏜️ Supply & Demand", "options": ["Semua", "Supply Kering (Siap Pump) 🏜️", "Supply Banjir (Distribusi) 🌊", "Normal / Sedang Transisi"]},
        "Status Fibonacci": {"label": "📏 Level Fibonacci", "options": ["Semua", "Golden Rebound Fibo 61.8% (Golden Ratio) 🎯", "Dekat Support Fibo 61.8% (Golden Ratio)", "Golden Rebound Fibo 50.0% 🎯", "Golden Rebound Fibo 38.2% 🎯", "Mengambang (Jauh dari Fibo)"]},
        "Trend MA (5,20,50)": {"label": "🛤️ Tren MA Trio", "options": ["Semua", "Perfect Uptrend (5>20>50)", "Awal Reversal (5>20)", "Strong Downtrend (5<20<50)", "Konsolidasi / Transisi"]},
        "Status Gap": {"label": "🌅 Status Gap", "options": ["Semua", "Gap Up", "Gap Down", "Normal"]},
        "Vol Breakout MA20": {"label": "🔊 Volume Breakout", "options": ["Semua", "Tembus MA20", "Normal"]},
        "Streak Harian": {"label": "🔥 Streak Harian", "options": ["Semua", "Naik Beruntun", "Turun Beruntun", "Sideways / Stagnan"]},
        "Kelas Perubahan": {"label": "📊 Kelas Perubahan", "options": ["Semua", "🚀 ARA (> +10%)", "📈 Naik Kuat (+5% s/d +10%)", "🌿 Naik Tipis (0 s/d +5%)", "💤 Stagnan (0%)", "🔻 Turun Tipis (-5% s/d 0%)", "🩸 Turun Tajam (< -5%)"]},
        "Pola Sisir": {"label": "🪮 Pola Sisir (Spike Berulang)", "options": ["Semua", "Pola Sisir (Naik)", "Pola Sisir Lemah", "Tidak Ada"]},
        "Net Asing": {"label": "🌍 Aliran Asing (Net)", "options": ["Semua", "Asing Akumulasi (+)", "Asing Distribusi (−)", "Netral (0)"]},
        "Skor Broker Hot": {"label": "🔥 Skor Broker Panas", "options": ["Semua", "Panas (≥ 3)", "Hangat (≥ 1)", "Ada Aktivitas (> 0)"]},
        "Likuiditas Harga": {"label": "💧 Rentang Harga", "options": ["Semua", "Penny (< Rp 200)", "Murah (Rp 200 - 1.000)", "Menengah (Rp 1.000 - 5.000)", "Mahal (> Rp 5.000)"]},
        "RSI Zone": {"label": "📊 RSI Zona Ekstrem", "options": ["Semua", "Oversold (< 30)", "Bearish (30-50)", "Bullish (50-70)", "Overbought (> 70)"]}
    }
}

KOLOM_FUND_EXODUS = {
    "Market Cap": "Mkt Cap (Exodus)",
    "Current PE Ratio (TTM)": "PE TTM (Exodus)",
    "Current Price to Book Value": "PBV (Exodus)",
    "Current Price to Sales (TTM)": "P/S TTM (Exodus)",
    "Earnings Yield (TTM)": "Earnings Yield",
    "Dividend Yield": "Div Yield",
    "Piotroski F-Score": "F-Score",
    "EPS Rating": "EPS Rating",
    "Relative Strength Rating": "RS Rating",
    "Current Book Value Per Share": "BVPS (Exodus)",
    "PEG Ratio": "PEG",
}


@st.cache_data(ttl=300, show_spinner=False)
def _muat_arsip_r2():
    keys = r2_client.list_arsip()
    keys.sort(reverse=True)
    hasil = []
    for key in keys[:5]:
        date_str = key.split("_")[-1].replace(".csv", "")
        tmp = os.path.join(tempfile.gettempdir(), f"arsip_r2_{date_str}.csv")
        if r2_client.download_arsip(key, tmp):
            try:
                hasil.append((date_str, pd.read_csv(tmp)))
            except Exception:
                pass
    return hasil


def _muat_arsip_lokal():
    arsip_files = glob.glob("Arsip_Data_Harian/screener_*.csv")
    arsip_files.sort(reverse=True)
    hasil = []
    for file in arsip_files[:5]:
        date_str = file.split("_")[-1].replace(".csv", "")
        try:
            hasil.append((date_str, pd.read_csv(file)))
        except Exception:
            pass
    return hasil


def muat_arsip():
    return _muat_arsip_r2() or _muat_arsip_lokal()


def get_historical_summary(ticker):
    cols = ["Waktu Update", "Ticker", "Harga (Rp)", "Volume", "Posisi VWAP", "OBV Trend", "Tekanan Bandar", "Fase Siklus Bandar", "Trend MA (5,20,50)"]
    df_list = []
    for date_str, df in muat_arsip():
        try:
            ada_cols = [c for c in cols if c in df.columns]
            temp_df = df[ada_cols]
            temp_df = temp_df[temp_df["Ticker"] == ticker]
            if not temp_df.empty:
                temp_df = temp_df.copy()
                temp_df["Tanggal"] = date_str
                df_list.append(temp_df)
        except Exception:
            pass
    if not df_list:
        return None
    df_history = pd.concat(df_list, ignore_index=True).sort_values(by=["Tanggal", "Waktu Update"])
    summary_text = f"REKAM JEJAK ARSIP HARIAN SAHAM {ticker}:\n\n"
    for date, group in df_history.groupby("Tanggal"):
        summary_text += (
            f"📅 {date} | Buka: {group.iloc[0]['Harga (Rp)']} | Tutup: {group.iloc[-1]['Harga (Rp)']} | "
            f"Max Vol Harian: {group['Volume'].max()} | Tekanan Akhir: {group.iloc[-1]['Tekanan Bandar']} | "
            f"Siklus Wyckoff: {group.iloc[-1]['Fase Siklus Bandar']}\n"
        )
    return summary_text


def get_forensic_data(ticker):
    cols = ["Waktu Update", "Ticker", "Harga (Rp)", "Volume", "Posisi VWAP", "OBV Trend", "Tekanan Bandar", "Fase Siklus Bandar", "Trend MA (5,20,50)", "Status BB", "RVOL (Anomali Vol)"]
    df_list = []
    for date_str, df in muat_arsip():
        try:
            ada_cols = [c for c in cols if c in df.columns]
            temp_df = df[ada_cols]
            temp_df = temp_df[temp_df["Ticker"] == ticker]
            if not temp_df.empty:
                temp_df = temp_df.copy()
                temp_df["Tanggal"] = date_str
                df_list.append(temp_df)
        except Exception:
            pass
    if not df_list:
        return None
    df_history = pd.concat(df_list, ignore_index=True).sort_values(by=["Tanggal", "Waktu Update"])
    tanggal_unik = sorted(df_history["Tanggal"].unique())
    if len(tanggal_unik) > 1:
        tanggal_unik = tanggal_unik[:-1][-3:]
    else:
        return "Data historis sebelum hari ini belum tersedia di arsip."
    df_history = df_history[df_history["Tanggal"].isin(tanggal_unik)]
    summary_text = f"REKAM JEJAK H-3 SEBELUM MELEDAK SAHAM {ticker}:\n"
    for date, group in df_history.groupby("Tanggal"):
        last = group.iloc[-1]
        summary_text += (
            f"📅 {date} | Tutup: {last['Harga (Rp)']} | Vol: {group['Volume'].max()} | "
            f"Tekanan: {last['Tekanan Bandar']} | Siklus: {last['Fase Siklus Bandar']} | "
            f"OBV: {last.get('OBV Trend', 'N/A')} | RVOL: {last.get('RVOL (Anomali Vol)', 'N/A')} | "
            f"BB: {last.get('Status BB', 'N/A')}\n"
        )
    return summary_text


@st.cache_data(ttl=3600)
def muat_buku_besar():
    try:
        tmp = os.path.join(tempfile.gettempdir(), "ringkasan_harian_web.csv.gz")
        if r2_client.download_arsip(KEY_LEDGER, tmp):
            return pd.read_csv(tmp)
    except Exception:
        pass
    return pd.DataFrame()


@st.cache_data(ttl=3600)
def muat_arsip_harian(tanggal):
    try:
        tmp = os.path.join(tempfile.gettempdir(), f"arsip_web_{tanggal}.csv")
        if r2_client.download_arsip(f"Arsip_Data_Harian/screener_{tanggal}.csv", tmp):
            return pd.read_csv(tmp)
    except Exception:
        pass
    return pd.DataFrame()


def load_master_filters():
    if not os.path.exists(FILE_CONFIG):
        with open(FILE_CONFIG, "w") as f:
            json.dump(DEFAULT_CONFIG, f, indent=4)
    else:
        with open(FILE_CONFIG, "r") as f:
            cek_config = json.load(f)
        if "Status Fibonacci" not in cek_config.get("MASTER_FILTERS", {}) or "Kelas Perubahan" not in cek_config.get("MASTER_FILTERS", {}):
            master_lama = cek_config.get("MASTER_FILTERS", {})
            master_gabungan = dict(DEFAULT_CONFIG["MASTER_FILTERS"])
            for k, v in master_lama.items():
                if k in master_gabungan:
                    master_gabungan[k] = v
            cek_config["MASTER_FILTERS"] = master_gabungan
            with open(FILE_CONFIG, "w") as f:
                json.dump(cek_config, f, indent=4)

    with open(FILE_CONFIG, "r") as f:
        web_config = json.load(f)
    if "Mid Cap (Lapis 2) + Small Cap (Lapis 3)" not in web_config["MASTER_FILTERS"]["Kategori"]["options"]:
        web_config["MASTER_FILTERS"]["Kategori"]["options"] = [
            "Semua", "Big Cap (Lapis 1)", "Mid Cap (Lapis 2)", "Small Cap (Lapis 3)", "Mid Cap (Lapis 2) + Small Cap (Lapis 3)"
        ]
        with open(FILE_CONFIG, "w") as f:
            json.dump(web_config, f, indent=4)
    return web_config["MASTER_FILTERS"]


def muat_preset(master_filters):
    preset_bawaan = {
        "🌙 BSJP (Beli Sore 15:45)": {k: "Semua" for k in master_filters},
        "⚡ HAKA Sesi Pagi (Open=Low)": {k: "Semua" for k in master_filters},
        "🚀 Gorengan Aktif (High Risk)": {k: "Semua" for k in master_filters},
        "🎣 Pantulan Reversal Emas": {k: "Semua" for k in master_filters},
        "🔥 Bluechip Terakumulasi": {k: "Semua" for k in master_filters},
    }
    preset_bawaan["🌙 BSJP (Beli Sore 15:45)"].update({"Tekanan Bandar": "Dominan Beli (Hajar Kanan)", "Karakter Gorengan": "Solid (Jarang Dibanting)", "Status Bandar": "Akumulasi Kuat", "MA Signal": "Uptrend", "Rekomendasi": "BELI"})
    preset_bawaan["⚡ HAKA Sesi Pagi (Open=Low)"].update({"Status Open": "Open = Low (Bullish Kuat)", "Risk/Reward Ratio": "Sangat Menarik (> 1:3)"})
    preset_bawaan["🚀 Gorengan Aktif (High Risk)"].update({"Kategori": "Small Cap (Lapis 3)", "RVOL (Anomali Vol)": "Ledakan Ekstrem (> 300%)", "Posisi VWAP": "Di Atas VWAP (Kuat)"})
    preset_bawaan["🎣 Pantulan Reversal Emas"].update({"Sinyal Cuci Barang": "Jarum Bawah (Sinyal Pantulan Kuat)", "Kekuatan A/D": "Akumulasi Pro (Smart Money)"})
    preset_bawaan["🔥 Bluechip Terakumulasi"].update({"Status Bandar": "Akumulasi Kuat", "Kategori": "Big Cap (Lapis 1)", "MA Signal": "Uptrend"})

    if os.path.exists(FILE_PRESET):
        try:
            with open(FILE_PRESET, "r") as f:
                preset_bawaan.update(json.load(f))
        except Exception:
            pass
    return preset_bawaan


@st.cache_data(ttl=120, show_spinner=False)
def _load_data_saham_raw():
    df = None
    sumber = "❓"
    try:
        tmp = os.path.join(tempfile.gettempdir(), "hasil_screener_r2.csv")
        if r2_client.download_arsip("Database/hasil_screener.csv", tmp):
            df = pd.read_csv(tmp)
            sumber = "☁️ R2 (real-time)"
    except Exception:
        df = None
    if df is None or df.empty:
        sumber = "📁 Lokal/Git (cadangan) — R2 GAGAL"
        if not os.path.exists(FILE_HASIL):
            return pd.DataFrame(), sumber
        df = pd.read_csv(FILE_HASIL)

    if os.path.exists(FILE_AKUISISI):
        df_akuisisi = pd.read_csv(FILE_AKUISISI)
        if "Status Akuisisi" in df.columns:
            df = df.drop(columns=["Status Akuisisi"])
        df = df.merge(df_akuisisi, on="Ticker", how="left")
        df["Status Akuisisi"] = df["Status Akuisisi"].fillna("TIDAK ADA")
    else:
        df["Status Akuisisi"] = "TIDAK ADA"
    return df, sumber


@st.cache_data(ttl=1800, show_spinner=False)
def _muat_fundamental_exodus():
    try:
        tmp = os.path.join(tempfile.gettempdir(), "fundamental_exodus.csv")
        if r2_client.download_arsip("Database/fundamental_exodus.csv", tmp):
            return pd.read_csv(tmp)
    except Exception:
        pass
    fp = os.path.join("Database", "fundamental_exodus.csv")
    if os.path.exists(fp):
        try:
            return pd.read_csv(fp)
        except Exception:
            pass
    return pd.DataFrame()


def load_data_and_metadata():
    df_hasil, sumber_data = _load_data_saham_raw()
    if not df_hasil.empty and 'Volume' in df_hasil.columns and 'Harga (Rp)' in df_hasil.columns:
        df_hasil = df_hasil.copy()
        df_hasil['Value Transaksi'] = df_hasil['Harga (Rp)'] * df_hasil['Volume'] * 100

    sumber_fund = ""
    try:
        if not df_hasil.empty:
            df_fund = _muat_fundamental_exodus()
            if not df_fund.empty and "Ticker" in df_fund.columns:
                df_fund = df_fund.rename(columns=KOLOM_FUND_EXODUS)
                kolom_baru = [c for c in KOLOM_FUND_EXODUS.values() if c in df_fund.columns]
                stempel_fund = df_fund["Diambil"].iloc[0] if "Diambil" in df_fund.columns else "?"
                df_fund = df_fund[["Ticker"] + kolom_baru].copy()
                df_fund["Ticker"] = df_fund["Ticker"].astype(str).str.upper().str.strip()
                df_hasil["Ticker"] = df_hasil["Ticker"].astype(str).str.upper().str.strip()
                for c in kolom_baru:
                    df_fund[c] = pd.to_numeric(df_fund[c], errors="coerce")
                df_hasil = df_hasil.merge(df_fund, on="Ticker", how="left")
                sumber_fund = f"🧪 Fundamental Exodus: {len(df_fund)} saham (per {stempel_fund})"
            else:
                sumber_fund = "🧪 Fundamental Exodus: belum ada (jalankan fetcher_exodus.py fundamental)"
    except Exception as e:
        sumber_fund = f"🧪 Fundamental Exodus: gagal dimuat ({str(e)[:60]})"

    return df_hasil, sumber_data, sumber_fund


def muat_rejim_dan_skor(base_dir):
    rejim, skor = "", {}
    for rp, alt in [("feed/rejim.json", os.path.join(base_dir, "..", "DATA-CENTER", "feed", "rejim.json"))]:
        pf = rp if os.path.exists(rp) else alt
        if os.path.exists(pf):
            try:
                rejim = json.load(open(pf))
            except Exception:
                pass
    for se, alt2 in [("feed/skor_rumus.json", os.path.join(base_dir, "..", "DATA-CENTER", "feed", "skor_rumus.json"))]:
        sf = se if os.path.exists(se) else alt2
        if os.path.exists(sf):
            try:
                skor = json.load(open(sf)).get("ringkasan", {})
            except Exception:
                pass
    return rejim, skor


@st.cache_data(ttl=300, show_spinner=False)
def muat_portofolio_arena(rumus_id):
    fp = os.path.join("Database", f"portofolio_aktif_rumus_{rumus_id}.csv")
    if not os.path.exists(fp):
        return pd.DataFrame()
    try:
        return pd.read_csv(fp)
    except Exception:
        return pd.DataFrame()


@st.cache_data(ttl=300, show_spinner=False)
def muat_histori_arena(rumus_id):
    fh = os.path.join("Database", f"histori_transaksi_rumus_{rumus_id}.csv")
    if not os.path.exists(fh):
        return pd.DataFrame()
    try:
        return pd.read_csv(fh)
    except Exception:
        return pd.DataFrame()


@st.cache_data(ttl=300, show_spinner=False)
def muat_sinyal_arena(rumus_id):
    fs = os.path.join("Database", f"sinyal_ai_rumus_{rumus_id}.csv")
    if not os.path.exists(fs):
        return pd.DataFrame()
    try:
        return pd.read_csv(fs)
    except Exception:
        return pd.DataFrame()


@st.cache_data(ttl=300, show_spinner=False)
def muat_keranjang_radar(stempel_now, versi_sidang):
    try:
        fp = os.path.join("Database", "cache_autopilot.json")
        if os.path.exists(fp):
            with open(fp) as f:
                cm = json.load(f)
            if cm.get("versi") == versi_sidang and cm.get("keranjang") and cm.get("stempel_data") == stempel_now:
                return cm["keranjang"], "cache_cocok"
    except Exception:
        pass
    ker, ada = {}, False
    for i in range(1, 10):
        fs = f"Database/sinyal_ai_rumus_{i}.csv"
        if os.path.exists(fs):
            try:
                ds = pd.read_csv(fs)
                ker[f"RUMUS {i}"] = (ds["Ticker"].tolist() + ["", "", "", "", ""])[:5]
                ada = True
            except Exception:
                ker[f"RUMUS {i}"] = ["", "", "", "", ""]
        else:
            ker[f"RUMUS {i}"] = ["", "", "", "", ""]
    return (ker if ada else None), "sinyal"
