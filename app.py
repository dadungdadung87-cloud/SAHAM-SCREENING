# =====================================================================
# 🗺️  PETA PART app.py v5.0
# ---------------------------------------------------------------------
# PART 01 : IMPOR MODUL (+ autorefresh)
# PART 02 : FUNGSI AI KLASIK
# PART 03 : MESIN AUTO-PILOT CEPAT + narasi bersama
# PART 04 : SISTEM ARSIP CERDAS
# PART 05 : PENGATURAN UI/UX & CSS
# PART 06 : LOAD KONFIGURASI JSON
# PART 07 : PRESET & LOAD DATA SAHAM
# PART 08 : HEADER & SIDEBAR
# PART 09 : FORMATTER & PEWARNAAN TABEL
# PART 10 : TAB 1 - MARKET OVERVIEW
# PART 11 : TAB 2 - SCREENER UTAMA
# PART 12 : TAB 3 - ASISTEN AI (RUMUS v6.1 + RADAR LIVE)
# PART 13 : TAB 4 - PORTOFOLIO BOT (+ KURASI)
# PART 14 : TAB 5 - DETEKTIF LEDAKAN
# =====================================================================


# =====================================================================
# >>> PART 01 : IMPOR MODUL <<<
# =====================================================================
import io
import streamlit as st
import pandas as pd
import numpy as np
import os
import json
import glob
import time
import re
import random
from datetime import datetime

# IMPORT UNTUK AI OPENROUTER & GOOGLE
from openai import OpenAI
import google.generativeai as genai

import r2_client

# REFRESH OTOMATIS UNTUK RADAR LIVE (TAB 3)
try:
    from streamlit_autorefresh import st_autorefresh
    AUTOREFRESH_OK = True
except Exception:
    AUTOREFRESH_OK = False


# =====================================================================
# >>> PART 02 : FUNGSI AI KLASIK (Hakim, OpenRouter, Turnamen) <<<
# =====================================================================
def ai_hakim_klasemen(data_top15, api_key):
    import google.generativeai as genai
    import time
    genai.configure(api_key=api_key)
    
    prompt = f"""
    Select EXACTLY 5 Tickers that have the highest combination of 'Score' and 'Volume' from the data below.
    Calculate 'Target_TP' (+5% from Harga) and 'Target_CL' (-3% from Harga).
    
    DATA:
    {data_top15}
    
    Output a JSON array containing objects with EXACTLY 3 keys: "Ticker", "Target_TP", "Target_CL".
    """
    
    daftar_model_aktif = []
    try:
        for m in genai.list_models():
            if 'generateContent' in m.supported_generation_methods:
                nama_bersih = m.name.replace("models/", "")
                if "1.5" in nama_bersih:
                    daftar_model_aktif.insert(0, nama_bersih)
                else:
                    daftar_model_aktif.append(nama_bersih)
    except Exception as e:
        return f"Error_AI (Gagal menyalakan radar): {e}"

    if not daftar_model_aktif:
        return "Error_AI: Tidak ada satupun model Gemini yang online untuk API Key ini."

    pesan_error_terakhir = ""
    for nama_model in daftar_model_aktif:
        try:
            model = genai.GenerativeModel(
                nama_model,
                generation_config=genai.types.GenerationConfig(
                    temperature=0.0, 
                    response_mime_type="application/json"
                )
            )
            response = model.generate_content(prompt)
            return response.text
        except Exception as e:
            pesan_error_terakhir = str(e)
            time.sleep(1) 
            continue 
            
    return f"Error_AI (Semua model aktif gagal eksekusi): {pesan_error_terakhir}"

# AI BANDAR (V6)
def analisa_bandar_ai_multisaham(data_saham_dict, pilihan_ai):
    try:
        OPENROUTER_API_KEY = st.secrets.get("OPENROUTER_API_KEY", os.environ.get("OPENROUTER_API_KEY"))
    except:
        OPENROUTER_API_KEY = None
    if not OPENROUTER_API_KEY: return "❌ Kunci API OpenRouter belum dipasang!"

    model_andalan = "openrouter/free" 

    try:
        client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=OPENROUTER_API_KEY)
        
        payload_text = ""
        for ticker, data in data_saham_dict.items():
            payload_text += f"\n--- STOCK: {ticker} ---\n"
            payload_text += f"Current Price: Rp {data['harga']}\n"
            payload_text += f"Today's Change: {data['change']}%\n"
            payload_text += f"Broker Summary: {data['broksum']}\n"
            payload_text += f"Wyckoff Phase: {data['status']}\n"
            payload_text += f"Technical Score: {data['skor']}/10\n"
            payload_text += f"Historical Trace (Daily):\n{data['histori']}\n"

        prompt = f"""
        You are the mastermind of an elite Indonesian stock market syndicate (Mega Bandar). 
        Your specialty is 'Gorengan' (highly volatile) stocks. You DO NOT buy stocks that have already pumped today. You look for "Stealth Accumulation"—stocks that are currently sideways or slightly up (Change is <= 5%), but have massive hidden accumulation in the historical intraday data, indicating they are ready to EXPLODE to top gainers tomorrow.

        I have filtered and provided {len(data_saham_dict)} candidate stocks that haven't pumped yet today.

        YOUR TASK:
        Analyze the 'Historical Trace' and 'Broker Summary' carefully. Select ONLY THE TOP 5 STOCKS that have completed their stealth accumulation phase today (by 15:00) and are 100% ready for a massive Mark-Up tomorrow morning (BSJP strategy).

        STOCK DATA TO ANALYZE:
        {payload_text}

        STRICT RULES:
        1. OUTPUT LANGUAGE: MUST be in Indonesian.
        2. DO NOT list all stocks. ONLY output your Top 5 selections.
        3. Create a Markdown table: [Peringkat, Ticker, Skor Ledakan (0-100%), Status Saat Ini].
        4. Below the table, provide a brutally analytical explanation for each stock. Prove why the pump is imminent by citing specific anomalies from the 'Historical Trace' and 'Broker Summary'.
        5. Provide a realistic Trading Plan (Buy Area near Current Price, Target Price for a massive pump >10%, and a tight Cut Loss). 
        6. Act like a ruthless market maker. No pleasantries. Start immediately with the table.
        """
        completion = client.chat.completions.create(
            model=model_andalan, messages=[{"role": "user", "content": prompt}],
            temperature=0.3, max_tokens=3000, top_p=1, stream=False,
        )
        
        hasil_mentah = completion.choices[0].message.content
        model_terpakai = completion.model
        
        if not hasil_mentah:
            return f"⚠️ Server AI (Model: {model_terpakai}) gagal memberikan jawaban. Silakan coba lagi."
            
        return hasil_mentah + f"\n\n---\n⚡ *Dianalisa otomatis menggunakan mesin: **{model_terpakai}** via OpenRouter*"
    except Exception as e: return f"❌ Gagal memproses data dengan OpenRouter menggunakan auto-model. Error: {e}"

# AI FORENSIK BANDAR (V7)
def analisa_forensik_ai(data_saham_dict, master_filters_keys):
    try:
        OPENROUTER_API_KEY = st.secrets.get("OPENROUTER_API_KEY", os.environ.get("OPENROUTER_API_KEY"))
    except:
        OPENROUTER_API_KEY = None
    if not OPENROUTER_API_KEY: return "❌ Kunci API OpenRouter belum dipasang!"

    model_andalan = "openrouter/free" 

    try:
        client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=OPENROUTER_API_KEY)
        payload_text = ""
        for ticker, data in data_saham_dict.items():
            payload_text += f"\n--- STOCK: {ticker} ---\n"
            payload_text += f"Broker Summary (Hari H): {data['broksum']}\n"
            payload_text += f"{data['histori']}\n"

        prompt = f"""
        You are a legendary Quantitative Analyst and Stock Market Forensic Expert in Indonesia.
        I am giving you the historical data of {len(data_saham_dict)} stocks from EXACTLY 1 TO 3 DAYS BEFORE they skyrocketed to Top Gainers / ARA (>10%). This is their condition BEFORE the pump.

        YOUR OBJECTIVE:
        1. Reverse engineer the 'Bandar' strategy. Find the exact common "DNA" or hidden patterns that occurred in these stocks during the 3 days BEFORE they exploded, including their Broker Summary activity.
        2. Cross-reference your findings with the EXISTING WEB FILTERS in my application.
        3. Suggest new metrics if my existing filters are missing the secret sauce.

        DATA STOCKS (H-3 to H-1 before pump):
        {payload_text}

        MY EXISTING WEB FILTERS (Categories you can use):
        {master_filters_keys}

        STRICT RULES:
        1. OUTPUT LANGUAGE: MUST be in Indonesian.
        2. Format your response into 3 sections using Markdown:
           - "### 🧬 DNA & Pola Tersembunyi Sebelum Ledakan": Explain exactly what similarities these stocks shared (e.g., "Ketiga saham ini mengalami penurunan harga, namun OBV terus naik dan volume ditahan...").
           - "### 🎛️ Resep Filter Web Saat Ini": Tell me EXACTLY how to set my existing filters (based on the provided list) to catch this pattern tomorrow.
           - "### 💡 Rekomendasi Rumus/Kategori Baru": If there is a pattern not covered by my filters, explicitly suggest what new filter/indicator I should code into my web application.
        3. Be highly analytical, specific, and brutally honest. Do not hallucinate.
        """
        completion = client.chat.completions.create(
            model=model_andalan, messages=[{"role": "user", "content": prompt}],
            temperature=0.2, max_tokens=3000, top_p=1, stream=False,
        )
        
        hasil_mentah = completion.choices[0].message.content
        model_terpakai = completion.model
        
        if not hasil_mentah:
            return f"⚠️ Server AI (Model: {model_terpakai}) gagal memberikan jawaban. Silakan coba lagi."
            
        return hasil_mentah + f"\n\n---\n🔬 *Lab Forensik AI menggunakan: **{model_terpakai}** via OpenRouter*"
    except Exception as e: return f"❌ Gagal memproses data dengan OpenRouter. Error: {e}"

def ai_penyisihan_turnamen(data_grup_dict, api_key):
    saham_grup_ini = list(data_grup_dict.keys())
    daftar_model_estafet = radar_model_gemini_cepat(api_key) or [
        'gemini-flash-latest',
        'gemini-flash-lite-latest',
    ]
    genai.configure(api_key=api_key)
    payload_text = ""
    for ticker, data in data_grup_dict.items():
        payload_text += f"\n- {ticker}: Harga {data['harga']}, Vol {data['volume']}, Tekanan {data['tekanan_bandar']}, Supply {data['supply']}"
        
    prompt = f"""
    Act as a simple data sorter for a mathematical simulation.
    Here is a list of items and their stats:
    {payload_text}
    
    Your ONLY task is to pick the 3 best items based on Volume and Tekanan. 
    Even if all data is bad, you MUST pick exactly 3.
    Output ONLY a comma-separated list of the 3 items (e.g., BBCA,GOTO,PANI).
    DO NOT add any conversational text or markdown.
    """
    
    for nama_model in daftar_model_estafet:
        try:
            model = genai.GenerativeModel(nama_model)
            response = model.generate_content(prompt)
            raw_content = response.text.upper()
            
            semua_kata = re.findall(r'[A-Z]+', raw_content)
            lolos = []
            for kata in semua_kata:
                if kata in saham_grup_ini and kata not in lolos:
                    lolos.append(kata)
            
            if len(lolos) == 0:
                lolos = saham_grup_ini[:3]
                
            lolos_final = lolos[:3]
            return ",".join(lolos_final)
            
        except Exception as e:
            time.sleep(2)
            continue
            
    return ",".join(saham_grup_ini[:3])


def ai_grand_final_top5(data_saham_dict, api_key):
    import json
    daftar_model_estafet = radar_model_gemini_cepat(api_key) or [
        'gemini-flash-latest',
        'gemini-flash-lite-latest',
    ]
    genai.configure(api_key=api_key)
    
    payload_text = ""
    for ticker, data in data_saham_dict.items():
        payload_text += f"\n--- {ticker} ---\n Harga: {data['harga']} | Vol: {data['volume']} | Broksum: {data['broksum']} | Tekanan: {data['tekanan_bandar']} | Supply: {data['supply']} | OBV: {data['obv']} | Fibo: {data['fibo']} | VWAP: {data['vwap']} | Candle: {data['pola_candle']}\n"

    prompt = f"""
    Act as an objective data formatting tool for a hypothetical academic simulation. THIS DOES NOT CONSTITUTE FINANCIAL ADVICE.
    Evaluate these fictionalized mathematical metrics:
    
    {payload_text}
    
    MISSION: Select EXACTLY 5 items that show the strongest theoretical accumulation score. Provide a theoretical 'Target_TP' and 'Target_CL' purely for simulation testing.
    
    CRITICAL INSTRUCTION: You are an automated JSON API endpoint. 
    You MUST output ONLY a raw, valid JSON array.
    DO NOT output any safety warnings, disclaimers, explanations, or conversational text.
    DO NOT wrap your response in markdown code blocks (DO NOT use ```json or ```).
    Your response must start exactly with '[' and end exactly with ']'.
    
    VERY IMPORTANT: The text inside the "Alasan" key MUST be written in fluent Bahasa Indonesia.
    
    Format EXACTLY like this:
    [
      {{"Peringkat": 1, "Ticker": "GOTO", "Alasan": "Akumulasi volume sangat tinggi dengan tekanan beli dominan", "Target_TP": 60, "Target_CL": 50}}
    ]
    """
    
    for nama_model in daftar_model_estafet:
        try:
            model = genai.GenerativeModel(nama_model)
            response = model.generate_content(prompt)
            raw_content = response.text or ""
            
            clean_content = raw_content.replace('```json', '').replace('```', '').strip()
            return clean_content, nama_model
            
        except Exception as e:
            time.sleep(3)
            continue
            
    raise Exception("🚨 KRITIS: Semua 7 model AI Gemini sedang mengalami limit maksimal atau server sibuk. Mohon jeda turnamen 1-2 menit sebelum mencoba lagi.")


# =====================================================================
# >>> PART 03 : MESIN AUTO-PILOT CEPAT & PARALEL (+ REM CERDAS) + 9 RONDE <<<
# =====================================================================
def radar_model_gemini_cepat(api_key):
    genai.configure(api_key=api_key)
    cepat, cadangan = [], []
    try:
        for m in genai.list_models():
            if 'generateContent' in m.supported_generation_methods:
                nama = m.name.replace("models/", "")
                if ("flash" in nama.lower()) or ("lite" in nama.lower()):
                    cepat.append(nama)
                else:
                    cadangan.append(nama)
    except Exception:
        pass
    return cepat + cadangan

def panggil_ai_teks(prompt):
    """Mesin narasi gratis: Gemini flash dulu, fallback OpenRouter free."""
    try:
        GK = st.secrets.get("GEMINI_API_KEY", os.environ.get("GEMINI_API_KEY"))
        if GK:
            genai.configure(api_key=GK)
            for mn in (radar_model_gemini_cepat(GK) or ["gemini-flash-latest", "gemini-flash-lite-latest"]):
                try:
                    r = genai.GenerativeModel(mn).generate_content(prompt)
                    if r.text: return r.text, f"Gemini ({mn})"
                except Exception:
                    continue
    except Exception:
        pass
    try:
        OK_ = st.secrets.get("OPENROUTER_API_KEY", os.environ.get("OPENROUTER_API_KEY"))
        if OK_:
            cp = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=OK_).chat.completions.create(
                model="openrouter/free", messages=[{"role": "user", "content": prompt}], temperature=0.4, max_tokens=1200)
            isi = cp.choices[0].message.content
            if isi: return isi, "OpenRouter"
    except Exception as e:
        return f"❌ AI gagal: {e}", "error"
    return "❌ Tidak ada mesin AI gratis tersedia.", "error"

def ai_hakim_klasemen_cepat(data_top15, api_key, daftar_model):
    genai.configure(api_key=api_key)
    prompt = f"""
    Select EXACTLY 5 Tickers that have the highest combination of 'Score' and 'Volume' from the data below.

    DATA:
    {data_top15}

    CRITICAL: Output ONLY a raw JSON array with EXACTLY 5 objects, each with EXACTLY 1 key: "Ticker".
    DO NOT add explanations, markdown, or any other text. Keep the output as short as possible.
    """
    pesan_error_terakhir = ""
    for nama_model in daftar_model:
        try:
            model = genai.GenerativeModel(
                nama_model,
                generation_config=genai.types.GenerationConfig(
                    temperature=0.0,
                    response_mime_type="application/json",
                    max_output_tokens=1024,
                )
            )
            response = model.generate_content(prompt)
            teks = response.text or ""
            if not teks.strip():
                pesan_error_terakhir = "Respons kosong dari model"
                continue
            return teks
        except Exception as e:
            pesan_error_terakhir = str(e)
            if any(k in str(e) for k in ["429", "503", "RESOURCE_EXHAUSTED", "UNAVAILABLE"]):
                time.sleep(5)
            else:
                time.sleep(1)
            continue
    return f"Error_AI (Semua model aktif gagal eksekusi): {pesan_error_terakhir}"

# =====================================================================
# 🎲 FUNGSI UNTUK UJI KONSISTENSI 9 RONDE (BARU)
# =====================================================================
def ai_top5_dari_daftar(data_dict, api_key, daftar_model, suhu=0.4):
    """AI memilih Top 5 dari daftar saham dengan JSON murni (tanpa penjelasan)."""
    genai.configure(api_key=api_key)
    payload_text = ""
    for ticker, d in data_dict.items():
        payload_text += (f"\n- {ticker}: Harga {d['harga']} | Change {d['change']}% | Vol {d['volume']} | Score {d['skor']} | "
                         f"Tekanan {d['tekanan']} | A/D {d['ad']} | VWAP {d['vwap']} | Supply {d['supply']} | Siklus {d['siklus']} | RVOL {d['rvol']}")
    prompt = f"""
    You are an elite Indonesian stock analyst for BSJP strategy (buy at close, sell at morning gap).
    Candidate stocks with today's metrics (list order is RANDOMIZED; judge purely by data quality):
    {payload_text}

    MISSION: Select EXACTLY 5 DIFFERENT tickers (NO duplicates, NO repeats) from the candidate list above, with the strongest accumulation & readiness for tomorrow morning's upward move.
    CRITICAL: Output ONLY a raw JSON array of 5 objects, each with EXACTLY 1 key: "Ticker".
    DO NOT add explanations, markdown, or any other text.
    """
    pesan_terakhir = ""
    for nama_model in daftar_model:
        try:
            model = genai.GenerativeModel(
                nama_model,
                generation_config=genai.types.GenerationConfig(
                    temperature=suhu,
                    response_mime_type="application/json",
                    max_output_tokens=512,
                )
            )
            response = model.generate_content(prompt)
            teks = response.text or ""
            if not teks.strip():
                pesan_terakhir = "Respons kosong"
                continue
            return teks
        except Exception as e:
            pesan_terakhir = str(e)
            time.sleep(2)
            continue
    return f"Error_AI: {pesan_terakhir}"

def _parse_ticker_top5(mentah, valid_set):
    hasil = []
    # Lapis 1: parse blok JSON
    for blok in re.findall(r'\[.*\]', mentah, re.DOTALL):
        try:
            calon = json.loads(blok.replace("'", '"'))
            if isinstance(calon, list):
                for item in calon:
                    t = (item.get("Ticker", "") if isinstance(item, dict) else str(item)).strip().upper()
                    if t in valid_set and t not in hasil:
                        hasil.append(t)
        except Exception:
            continue
    # Lapis 2: penyelamat regex jika masih <5 (menyelamatkan ticker dari respons terpotong)
    if len(hasil) < 5:
        for m in re.finditer(r'\b([A-Z]{4})\b', mentah):
            t = m.group(1)
            if t in valid_set and t not in hasil:
                hasil.append(t)
            if len(hasil) >= 5:
                break
    return hasil[:5]

def jalankan_9_ronde_acak(df_data, daftar_ticker, api_key, progress_bar=None, status_teks=None):
    """Menjalankan 9 ronde pemilihan Top 5 dengan urutan acak setiap ronde."""
    df_seleksi = df_data[df_data['Ticker'].isin(daftar_ticker)].copy()
    if df_seleksi.empty:
        return None, "❌ Tidak ada ticker valid di database hari ini."
    # Batasi max 50 saham untuk mencegah konteks AI overflow
    if len(df_seleksi) > 50:
        df_seleksi['Score_Num'] = pd.to_numeric(df_seleksi['Total Score'], errors='coerce').fillna(0)
        df_seleksi = df_seleksi.sort_values('Score_Num', ascending=False).head(50)
    daftar_model = radar_model_gemini_cepat(api_key)
    if not daftar_model:
        return None, "❌ Tidak ada model Gemini yang online untuk API Key ini."
    
    hasil_ronde = {}
    urutan_sebelumnya = []
    for ronde in range(1, 10):
        if status_teks: status_teks.info(f"🎲 Ronde {ronde}/9: mengacak urutan & menggelar sidang AI...")
        acak = df_seleksi['Ticker'].tolist()
        # Jaminan urutan berbeda dari ronde sebelumnya
        while acak == urutan_sebelumnya and len(acak) > 1:
            random.shuffle(acak)
        urutan_sebelumnya = acak
        
        data_dict = {}
        for t in acak:
            row = df_seleksi[df_seleksi['Ticker'] == t].iloc[0]
            data_dict[t] = {
                'harga': row.get('Harga (Rp)', 0), 'change': row.get('Change (%)', 0),
                'volume': row.get('Volume', 0), 'skor': row.get('Total Score', 0),
                'tekanan': row.get('Tekanan Bandar', 'Normal'), 'ad': row.get('Kekuatan A/D', 'Normal'),
                'vwap': row.get('Posisi VWAP', 'Normal'), 'supply': row.get('Kondisi Supply', 'Normal'),
                'siklus': row.get('Fase Siklus Bandar', 'Normal'), 'rvol': row.get('RVOL (Anomali Vol)', 'Normal'),
            }
        top5 = []
        pesan_terakhir = ""
        for percobaan in range(1, 3):  # maksimal 2x percobaan per ronde
            mentah = ai_top5_dari_daftar(data_dict, api_key, daftar_model)
            if "Error_AI" in mentah:
                pesan_terakhir = mentah
                continue
            top5 = _parse_ticker_top5(mentah, set(acak))
            if len(top5) >= 5 or len(acak) < 5:
                break
        if not top5:
            hasil_ronde[ronde] = []
            if status_teks: status_teks.warning(f"⚠️ Ronde {ronde} gagal: {pesan_terakhir[:80] if pesan_terakhir else 'kurang dari 5 setelah 2 percobaan'}")
        else:
            hasil_ronde[ronde] = top5
            if status_teks: status_teks.success(f"✅ Ronde {ronde} selesai: {', '.join(top5)}")
        if progress_bar: progress_bar.progress(ronde / 9.0)
    return hasil_ronde, None
# =====================================================================

def jalankan_sidang_autopilot(daftar_rumus, df_data, api_key, progress_bar=None, status_teks=None):
    import concurrent.futures

    keranjang = {f"RUMUS {i}": ["", "", "", "", ""] for i in range(1, 10)}
    laporan = {i: {"status": "⏭️ Kosong", "detail": "Tidak ada saham yang lolos rumus ini"} for i in range(1, 10)}

    if status_teks: status_teks.info("📡 Radar model: menarik daftar model Gemini online (cukup sekali)...")
    daftar_model = radar_model_gemini_cepat(api_key)
    if not daftar_model:
        return keranjang, "❌ Tidak ada model Gemini yang online untuk API Key ini.", laporan

    def sidang_satu_rumus(i):
        try:
            df_target = daftar_rumus[i]
            n_kandidat = len(df_target)
            saham_valid = df_target['Ticker'].tolist()
            df_seleksi = df_data[df_data['Ticker'].isin(saham_valid)].copy()
            df_seleksi['_chg_num'] = pd.to_numeric(df_seleksi.get('Change (%)', 0), errors='coerce').fillna(0)
            df_seleksi = df_seleksi[df_seleksi['_chg_num'] < 15.0].copy()
            if df_seleksi.empty:
                return i, 0, ["", "", "", "", ""], None
            df_seleksi['Score_Num'] = pd.to_numeric(df_seleksi['Total Score'], errors='coerce').fillna(0)
            df_sorted = df_seleksi.sort_values(by=['Score_Num', 'Volume', 'Change (%)'], ascending=[False, False, False])

            if len(df_sorted) <= 5:
                tickers_ai = df_sorted['Ticker'].tolist()[:5]
            else:
                top_15 = df_sorted.head(15)
                data_kirim_ai = {}
                for _, row in top_15.iterrows():
                    data_kirim_ai[row['Ticker']] = {
                        'Harga': row.get('Harga (Rp)', 0),
                        'Volume': row.get('Volume', 0),
                        'Score': row.get('Score_Num', 0),
                        'Change_Pct': row.get('Change (%)', 0),
                        'Tekanan_Bandar': row.get('Tekanan Bandar', 'Normal'),
                        'Broksum': row.get('Broksum', 'Normal')
                    }

                hasil_mentah = ai_hakim_klasemen_cepat(data_kirim_ai, api_key, daftar_model)
                if "Error_AI" in hasil_mentah:
                    return i, n_kandidat, None, hasil_mentah

                hasil_json = None
                semua_blok_kurung = re.findall(r'\[.*\]', hasil_mentah, re.DOTALL)
                for blok in reversed(semua_blok_kurung):
                    try:
                        blok_bersih = blok.replace("'", '"')
                        blok_bersih = re.sub(r',\s*\]', ']', blok_bersih)
                        calon = json.loads(blok_bersih)
                        if isinstance(calon, list):
                            hasil_json = calon
                            break
                    except:
                        continue

                tickers_ai = []
                if hasil_json is not None:
                    for item in hasil_json:
                        t = (item.get("Ticker", "") if isinstance(item, dict) else str(item)).strip().upper()
                        if t and t in data_kirim_ai and t not in tickers_ai:
                            tickers_ai.append(t)
                else:
                    for m in re.finditer(r'Ticker"\s*:\s*"([A-Za-z0-9]+)', hasil_mentah):
                        t = m.group(1).strip().upper()
                        if t and t in data_kirim_ai and t not in tickers_ai:
                            tickers_ai.append(t)
                tickers_ai = tickers_ai[:5]

                if not tickers_ai:
                    return i, n_kandidat, None, f"AI tidak mengembalikan ticker valid. Respons: {hasil_mentah[:120]}"

            baris_sinyal = []
            for t in tickers_ai:
                row = df_sorted[df_sorted['Ticker'] == t]
                if row.empty: continue
                harga = float(row.iloc[0]['Harga (Rp)'])
                baris_sinyal.append({
                    "Ticker": t,
                    "Target_TP": int(round(harga * 1.05)),
                    "Target_CL": int(round(harga * 0.97)),
                    "Harga_Sinyal": harga,
                })
            if baris_sinyal:
                pd.DataFrame(baris_sinyal).to_csv(f"Database/sinyal_ai_rumus_{i}.csv", index=False)

            jawara = [b["Ticker"] for b in baris_sinyal]
            return i, n_kandidat, (jawara + ["", "", "", "", ""])[:5], None
        except Exception as e:
            return i, len(daftar_rumus[i]), None, str(e)

    rumus_aktif = [i for i in range(1, 10) if len(daftar_rumus[i]) > 0]
    for i in range(1, 10):
        if len(daftar_rumus[i]) == 0 and status_teks:
            status_teks.warning(f"⏭️ Rumus {i} kosong. Dilewati.")

    if status_teks: status_teks.info(f"🚀 Sidang paralel dimulai: {len(rumus_aktif)} rumus aktif, 2 hakim bekerja bersamaan...")

    selesai = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(sidang_satu_rumus, i) for i in rumus_aktif]
        for fut in concurrent.futures.as_completed(futures):
            i, n_kandidat, jawara, err = fut.result()
            selesai += 1
            if progress_bar: progress_bar.progress(min(selesai / 9.0, 1.0))
            if err:
                laporan[i] = {"status": "❌ Gagal", "detail": f"{n_kandidat} kandidat | {err[:120]}"}
                keranjang[f"RUMUS {i}"] = ["", "", "", "", ""]
                if status_teks: status_teks.error(f"❌ Rumus {i} gagal: {err[:120]}")
            else:
                n_jawara = len([t for t in jawara if t])
                catatan = "≤5 kandidat: urut skor (tanpa AI)" if n_kandidat <= 5 else f"{n_kandidat} kandidat → sidang AI"
                laporan[i] = {"status": "✅ Sukses", "detail": f"{catatan} → {n_jawara} jawara"}
                keranjang[f"RUMUS {i}"] = jawara
                if status_teks: status_teks.success(f"✅ Rumus {i} selesai ({selesai}/{len(rumus_aktif)}).")

    if progress_bar: progress_bar.progress(1.0)

    try:
        import r2_client
        for i in range(1, 10):
            f_sinyal = f"Database/sinyal_ai_rumus_{i}.csv"
            if os.path.exists(f_sinyal):
                r2_client.upload_arsip(f_sinyal, f"Database/sinyal_ai_rumus_{i}.csv")
    except Exception:
        pass

    return keranjang, None, laporan


# =====================================================================
# >>> PART 04 : SISTEM ARSIP CERDAS (DATA HARIAN) — R2 + LOKAL <<<
# =====================================================================
import tempfile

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
    data = _muat_arsip_r2()
    if not data:
        data = _muat_arsip_lokal()
    return data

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
    
    if not df_list: return None
    df_history = pd.concat(df_list, ignore_index=True)
    df_history = df_history.sort_values(by=["Tanggal", "Waktu Update"])
    
    summary_text = f"REKAM JEJAK ARSIP HARIAN SAHAM {ticker}:\n\n"
    for date, group in df_history.groupby("Tanggal"):
        open_price = group.iloc[0]["Harga (Rp)"]
        close_price = group.iloc[-1]["Harga (Rp)"]
        max_vol = group["Volume"].max()
        tekanan_akhir = group.iloc[-1]["Tekanan Bandar"]
        siklus = group.iloc[-1]["Fase Siklus Bandar"]
        summary_text += f"📅 {date} | Buka: {open_price} | Tutup: {close_price} | Max Vol Harian: {max_vol} | Tekanan Akhir: {tekanan_akhir} | Siklus Wyckoff: {siklus}\n"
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
    
    if not df_list: return None
    df_history = pd.concat(df_list, ignore_index=True)
    df_history = df_history.sort_values(by=["Tanggal", "Waktu Update"])
    
    tanggal_unik = sorted(df_history["Tanggal"].unique())
    if len(tanggal_unik) > 1:
        tanggal_unik = tanggal_unik[:-1] 
        tanggal_unik = tanggal_unik[-3:] 
    else:
        return "Data historis sebelum hari ini belum tersedia di arsip."
        
    df_history = df_history[df_history["Tanggal"].isin(tanggal_unik)]
    
    summary_text = f"REKAM JEJAK H-3 SEBELUM MELEDAK SAHAM {ticker}:\n"
    for date, group in df_history.groupby("Tanggal"):
        close_price = group.iloc[-1]["Harga (Rp)"]
        max_vol = group["Volume"].max()
        tekanan_akhir = group.iloc[-1]["Tekanan Bandar"]
        siklus = group.iloc[-1]["Fase Siklus Bandar"]
        obv = group.iloc[-1]["OBV Trend"] if "OBV Trend" in group.columns else "N/A"
        rvol = group.iloc[-1]["RVOL (Anomali Vol)"] if "RVOL (Anomali Vol)" in group.columns else "N/A"
        bb = group.iloc[-1]["Status BB"] if "Status BB" in group.columns else "N/A"
        
        summary_text += f"📅 {date} | Tutup: {close_price} | Vol: {max_vol} | Tekanan: {tekanan_akhir} | Siklus: {siklus} | OBV: {obv} | RVOL: {rvol} | BB: {bb}\n"
    return summary_text

# ==========================================
# 📖 HELPER BUKU BESAR & ARSIP HARIAN (TAB 5)
# ==========================================
KEY_LEDGER = "Buku_Besar/ringkasan_harian.csv.gz"

@st.cache_data(ttl=3600)
def muat_buku_besar():
    try:
        import r2_client
        tmp = os.path.join(tempfile.gettempdir(), "ringkasan_harian_web.csv.gz")
        if r2_client.download_arsip(KEY_LEDGER, tmp):
            return pd.read_csv(tmp)
    except Exception:
        pass
    return pd.DataFrame()

@st.cache_data(ttl=3600)
def muat_arsip_harian(tanggal):
    try:
        import r2_client
        tmp = os.path.join(tempfile.gettempdir(), f"arsip_web_{tanggal}.csv")
        if r2_client.download_arsip(f"Arsip_Data_Harian/screener_{tanggal}.csv", tmp):
            return pd.read_csv(tmp)
    except Exception:
        pass
    return pd.DataFrame()

# =====================================================================
# >>> PART 05 : PENGATURAN UI/UX & CSS <<<
# =====================================================================
st.set_page_config(page_title="Screener Saham IHSG", layout="wide", initial_sidebar_state="expanded")

st.markdown("""
    <style>
    /* ==========================================
       DESIGN SYSTEM v6 — AlgoTrade Screener Pro
       Premium fintech look: deep navy, glass cards,
       emerald/cyan accents, refined typography
       ========================================== */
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

    /* ===== APP BACKGROUND — subtle radial glow ===== */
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

    /* ===== HEADER BANNER ===== */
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

    /* ===== TYPOGRAPHY ===== */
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

    /* ===== ANIMASI HALUS ===== */
    @keyframes fadeUp { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: translateY(0); } }
    [data-testid="stVerticalBlock"] > div { animation: fadeUp 0.35s ease both; }

    /* ===== DATAFRAME (TABEL) ===== */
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

    /* ===== METRIC CARDS ===== */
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

    /* ===== ST.METRIC (native) ===== */
    [data-testid="stMetric"] {
        background: linear-gradient(160deg, var(--bg-secondary) 0%, var(--bg-primary) 130%);
        border: 1px solid var(--border-color);
        border-radius: var(--radius-md);
        padding: 14px 16px;
        box-shadow: var(--shadow-sm);
    }
    [data-testid="stMetricLabel"] p { color: var(--text-muted) !important; font-size: 0.82rem !important; }
    [data-testid="stMetricValue"] { color: var(--text-primary); font-weight: 700; }

    /* ===== CALL-OUT BOXES ===== */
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

    /* ===== TABS — pill modern ===== */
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

    /* ===== EXPANDER / VIEW MODE ===== */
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

    /* ===== SIDEBAR ===== */
    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #080d1a 0%, #0d1528 100%);
        border-right: 1px solid var(--border-color);
    }
    section[data-testid="stSidebar"] .stMarkdown h1 { font-size: 1.05rem; color: var(--accent-blue); }

    /* ===== BUTTONS ===== */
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

    /* ===== INPUT ===== */
    .stSelectbox, .stNumberInput, .stTextInput { margin-bottom: 8px; }
    [data-baseweb="input"], [data-baseweb="select"] > div {
        background-color: var(--bg-secondary) !important;
        border-color: var(--border-color) !important;
    }

    /* ===== SPACING & ALERTS ===== */
    .stMarkdown hr { margin: 20px 0; border-color: var(--border-soft); }
    .stVerticalBlock > div { gap: 0.6rem; }
    .stAlert { border-radius: var(--radius-md) !important; border: 1px solid var(--border-color); }

    /* ===== SCROLLBAR ===== */
    ::-webkit-scrollbar { width: 10px; height: 10px; }
    ::-webkit-scrollbar-track { background: var(--bg-primary); }
    ::-webkit-scrollbar-thumb { background: var(--bg-tertiary); border-radius: 8px; border: 2px solid var(--bg-primary); }
    ::-webkit-scrollbar-thumb:hover { background: #2c3d63; }
    </style>
""", unsafe_allow_html=True)


# =====================================================================
# >>> PART 06 : LOAD KONFIGURASI JSON (MASTER FILTERS) <<<
# =====================================================================
FILE_CONFIG = "config_web.json"
FILE_PRESET = "preset_kustom.json"
FILE_HASIL = "Database/hasil_screener.csv"
FILE_AKUISISI = "Database/data_akuisisi.csv"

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

if not os.path.exists(FILE_CONFIG):
    with open(FILE_CONFIG, "w") as f: json.dump(DEFAULT_CONFIG, f, indent=4)
else:
    with open(FILE_CONFIG, "r") as f: cek_config = json.load(f)
    if "Status Fibonacci" not in cek_config.get("MASTER_FILTERS", {}) or "Kelas Perubahan" not in cek_config.get("MASTER_FILTERS", {}):
        # Merge: pertahankan perubahan user, tambah entry baru jika belum ada
        master_lama = cek_config.get("MASTER_FILTERS", {})
        master_gabungan = dict(DEFAULT_CONFIG["MASTER_FILTERS"])
        # Override dengan custom user (label/options lama) bila ada
        for k, v in master_lama.items():
            if k in master_gabungan:
                master_gabungan[k] = v
        cek_config["MASTER_FILTERS"] = master_gabungan
        with open(FILE_CONFIG, "w") as f: json.dump(cek_config, f, indent=4)

with open(FILE_CONFIG, "r") as f: WEB_CONFIG = json.load(f)

if "Mid Cap (Lapis 2) + Small Cap (Lapis 3)" not in WEB_CONFIG["MASTER_FILTERS"]["Kategori"]["options"]:
    WEB_CONFIG["MASTER_FILTERS"]["Kategori"]["options"] = ["Semua", "Big Cap (Lapis 1)", "Mid Cap (Lapis 2)", "Small Cap (Lapis 3)", "Mid Cap (Lapis 2) + Small Cap (Lapis 3)"]
    with open(FILE_CONFIG, "w") as f: json.dump(WEB_CONFIG, f, indent=4)

MASTER_FILTERS = WEB_CONFIG["MASTER_FILTERS"]


# =====================================================================
# >>> PART 07 : PRESET & LOAD DATA SAHAM <<<
# =====================================================================
def muat_preset():
    preset_bawaan = {
        "🌙 BSJP (Beli Sore 15:45)": {k: "Semua" for k in MASTER_FILTERS},
        "⚡ HAKA Sesi Pagi (Open=Low)": {k: "Semua" for k in MASTER_FILTERS},
        "🚀 Gorengan Aktif (High Risk)": {k: "Semua" for k in MASTER_FILTERS},
        "🎣 Pantulan Reversal Emas": {k: "Semua" for k in MASTER_FILTERS},
        "🔥 Bluechip Terakumulasi": {k: "Semua" for k in MASTER_FILTERS}
    }
    preset_bawaan["🌙 BSJP (Beli Sore 15:45)"].update({"Tekanan Bandar": "Dominan Beli (Hajar Kanan)", "Karakter Gorengan": "Solid (Jarang Dibanting)", "Status Bandar": "Akumulasi Kuat", "MA Signal": "Uptrend", "Rekomendasi": "BELI"})
    preset_bawaan["⚡ HAKA Sesi Pagi (Open=Low)"].update({"Status Open": "Open = Low (Bullish Kuat)", "Risk/Reward Ratio": "Sangat Menarik (> 1:3)"})
    preset_bawaan["🚀 Gorengan Aktif (High Risk)"].update({"Kategori": "Small Cap (Lapis 3)", "RVOL (Anomali Vol)": "Ledakan Ekstrem (> 300%)", "Posisi VWAP": "Di Atas VWAP (Kuat)"})
    preset_bawaan["🎣 Pantulan Reversal Emas"].update({"Sinyal Cuci Barang": "Jarum Bawah (Sinyal Pantulan Kuat)", "Kekuatan A/D": "Akumulasi Pro (Smart Money)"})
    preset_bawaan["🔥 Bluechip Terakumulasi"].update({"Status Bandar": "Akumulasi Kuat", "Kategori": "Big Cap (Lapis 1)", "MA Signal": "Uptrend"})

    if os.path.exists(FILE_PRESET):
        try:
            with open(FILE_PRESET, "r") as f: preset_bawaan.update(json.load(f))
        except: pass
    return preset_bawaan

daftar_preset_aktif = muat_preset()
if "preset_selector" not in st.session_state: st.session_state.preset_selector = "Matikan Preset (Manual)"

def apply_preset():
    if st.session_state.preset_selector != "Matikan Preset (Manual)":
        for k, v in daftar_preset_aktif[st.session_state.preset_selector].items():
            if k in MASTER_FILTERS: st.session_state[f"main_{k}"] = v

def manual_override(): st.session_state.preset_selector = "Matikan Preset (Manual)"

SUMBER_DATA = "❓"

@st.cache_data(ttl=120, show_spinner=False)
def load_data_saham():
    global SUMBER_DATA
    df = None
    try:
        import r2_client
        tmp = os.path.join(tempfile.gettempdir(), "hasil_screener_r2.csv")
        if r2_client.download_arsip("Database/hasil_screener.csv", tmp):
            df = pd.read_csv(tmp)
            SUMBER_DATA = "☁️ R2 (real-time)"
    except Exception:
        df = None
    if df is None or df.empty:
        SUMBER_DATA = "📁 Lokal/Git (cadangan) — R2 GAGAL"
        if not os.path.exists(FILE_HASIL): return pd.DataFrame()
        df = pd.read_csv(FILE_HASIL)

    if os.path.exists(FILE_AKUISISI):
        df_akuisisi = pd.read_csv(FILE_AKUISISI)
        if "Status Akuisisi" in df.columns: df = df.drop(columns=["Status Akuisisi"])
        df = df.merge(df_akuisisi, on="Ticker", how="left")
        df["Status Akuisisi"] = df["Status Akuisisi"].fillna("TIDAK ADA")
    else: df["Status Akuisisi"] = "TIDAK ADA"
    return df

df_hasil = load_data_saham()

if not df_hasil.empty and 'Volume' in df_hasil.columns and 'Harga (Rp)' in df_hasil.columns:
    df_hasil['Value Transaksi'] = df_hasil['Harga (Rp)'] * df_hasil['Volume'] * 100

# ==========================================
# 🧪 MERGE FUNDAMENTAL EXODUS (Stockbit Screener — sesi sendiri, via fetcher_exodus.py)
# Kolom tambahan: Market Cap, PE (TTM), PBV, P/S, Earnings Yield, Dividend Yield,
#                 Piotroski F-Score, EPS Rating, RS Rating, BVPS, PEG
# Sumber: R2 Database/fundamental_exodus.csv (hasil fetch harian) / lokal.
# ==========================================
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

@st.cache_data(ttl=1800, show_spinner=False)
def _muat_fundamental_exodus():
    """Unduh CSV fundamental dari R2; fallback lokal. Return DataFrame (boleh kosong)."""
    import tempfile as _tf
    try:
        import r2_client
        tmp = os.path.join(_tf.gettempdir(), "fundamental_exodus.csv")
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

SUMBER_FUND = ""
try:
    if not df_hasil.empty:
        df_fund = _muat_fundamental_exodus()
        if not df_fund.empty and "Ticker" in df_fund.columns:
            df_fund = df_fund.rename(columns=KOLOM_FUND_EXODUS)
            kolom_baru = [c for c in KOLOM_FUND_EXODUS.values() if c in df_fund.columns]
            df_fund = df_fund[["Ticker"] + kolom_baru].copy()
            df_fund["Ticker"] = df_fund["Ticker"].astype(str).str.upper().str.strip()
            df_hasil["Ticker"] = df_hasil["Ticker"].astype(str).str.upper().str.strip()
            # Numeric-kan agar filter/format web aman
            for c in kolom_baru:
                df_fund[c] = pd.to_numeric(df_fund[c], errors="coerce")
            df_hasil = df_hasil.merge(df_fund, on="Ticker", how="left")
            stempel_fund = df_fund["Diambil"].iloc[0] if "Diambil" in df_fund.columns else "?"
            SUMBER_FUND = f"🧪 Fundamental Exodus: {len(df_fund)} saham (per {stempel_fund})"
        else:
            SUMBER_FUND = "🧪 Fundamental Exodus: belum ada (jalankan fetcher_exodus.py fundamental)"
except Exception as e:
    SUMBER_FUND = f"🧪 Fundamental Exodus: gagal dimuat ({str(e)[:60]})"

# ==========================================
# 🧭 REJIM PASAR + 🎯 SKOR RUMUS (dari DATA-CETER feed)
# ==========================================
REJIM_PASAR = ""
SKOR_RUMUS = {}
try:
    _rp = "feed/rejim.json"
    _alt = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "DATA-CENTER", "feed", "rejim.json")
    _pf = _rp if os.path.exists(_rp) else _alt
    if os.path.exists(_pf):
        REJIM_PASAR = json.load(open(_pf))
except Exception:
    pass
try:
    _se = "feed/skor_rumus.json"
    _alt2 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "DATA-CENTER", "feed", "skor_rumus.json")
    _sf = _se if os.path.exists(_se) else _alt2
    if os.path.exists(_sf):
        SKOR_RUMUS = json.load(open(_sf)).get("ringkasan", {})
except Exception:
    pass


# ==========================================
# 🗄️ LAPISAN CACHE 300 DETIK (satu fungsi per sumber)
# Pindah tab instan setelah muat pertama; unduhan R2 <=1x per 5 menit.
# ==========================================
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
    """Baca cache_autopilot.json + sinyal per arena (Radar Live). Ter-cache ttl 300."""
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


# =====================================================================
# >>> PART 08 : HEADER & SIDEBAR <<<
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
        <span style="font-size:11px;color:#94a3b8">{_ikon} {REJIM_PASAR.get('naik',0)} naik / {REJIM_PASAR.get('turun',0)} turun (breadth {REJIM_PASAR.get('breadth',0)})</span>
        </div>""", unsafe_allow_html=True)
if SKOR_RUMUS:
    _top3 = sorted(SKOR_RUMUS.items(), key=lambda x: -x[1].get("rate", 0))[:3]
    _txt = " · ".join(f"{k}: {v.get('rate',0)}%" for k, v in _top3 if v.get("trades"))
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

# >>> UI preset disembunyikan (user tidak memakai). Set True untuk memunculkan lagi.
PRESET_UI_TAMPIL = False

if PRESET_UI_TAMPIL:
    st.sidebar.title("⚙️ Preset Filter Cepat")
    st.sidebar.info("Gunakan **'BSJP (Beli Sore 15:45)'** untuk mencari saham yang mantap dibeli sebelum penutupan bursa! (Auto SELL semua sisa posisi jam 15:00)")

    opsi_preset = ["Matikan Preset (Manual)"] + list(daftar_preset_aktif.keys())
    idx_default = opsi_preset.index(st.session_state.preset_selector) if st.session_state.preset_selector in opsi_preset else 0
    st.sidebar.selectbox("📌 Pilih Preset Aktif:", opsi_preset, index=idx_default, key="preset_selector", on_change=apply_preset)

    kustom_presets = {}
    if os.path.exists(FILE_PRESET):
        try:
            with open(FILE_PRESET, "r") as f: kustom_presets = json.load(f)
        except: pass

    with st.sidebar.expander("🛠️ Manajemen Preset Kustom"):
        tab_edit, tab_hapus = st.tabs(["📝 Buat/Edit", "🗑️ Hapus"])
        with tab_edit:
            opsi_edit = ["-- Buat Baru --"] + list(kustom_presets.keys())
            pilih_edit = st.selectbox("Pilih Preset:", opsi_edit, key="select_edit")
            if pilih_edit == "-- Buat Baru --":
                nama_preset_baru = st.text_input("Nama Preset Baru:", placeholder="Contoh: Strategi X", key="nama_baru")
                nilai_awal = {k: info['options'][0] for k, info in MASTER_FILTERS.items()}
            else:
                nama_preset_baru = st.text_input("Simpan sebagai:", value=pilih_edit, key="nama_edit")
                nilai_awal = kustom_presets[pilih_edit]

            kustom_input = {}
            for k, info in MASTER_FILTERS.items():
                val_awal = nilai_awal.get(k, info['options'][0])
                idx_awal = info['options'].index(val_awal) if val_awal in info['options'] else 0
                kustom_input[k] = st.selectbox(f"P-{info['label']}", info['options'], index=idx_awal, key=f"edit_{k}")

            if st.button("💾 Simpan Preset"):
                if nama_preset_baru.strip():
                    if pilih_edit != "-- Buat Baru --" and pilih_edit != nama_preset_baru.strip(): del kustom_presets[pilih_edit]
                    kustom_presets[nama_preset_baru.strip()] = kustom_input
                    with open(FILE_PRESET, "w") as f: json.dump(kustom_presets, f, indent=4)
                    st.session_state.preset_selector = nama_preset_baru.strip()
                    st.success("Preset berhasil disimpan!")
                    st.rerun()
        with tab_hapus:
            if kustom_presets:
                pilih_hapus = st.selectbox("Pilih Preset untuk Dihapus:", list(kustom_presets.keys()))
                if st.button("🗑️ Hapus Preset"):
                    del kustom_presets[pilih_hapus]
                    with open(FILE_PRESET, "w") as f: json.dump(kustom_presets, f, indent=4)
                    if st.session_state.preset_selector == pilih_hapus: st.session_state.preset_selector = "Matikan Preset (Manual)"
                    st.success("Preset dihapus!")
                    st.rerun()
            else: st.info("Belum ada preset kustom.")

st.markdown("""
<div class="main-header">
  <h1 style="margin:0 0 6px 0;">⚡ AlgoTrade Screener <span style="font-weight:500;opacity:.85;">Pro</span></h1>
  <p style="margin:0;color:var(--text-secondary);font-size:0.98rem;">
    Detektor Jejak Bandar · Anomali Volume · Strategi BSJP — <span style="color:var(--accent-blue);font-weight:600;">IHSG Ultimate</span>
  </p>
</div>
""", unsafe_allow_html=True)


# =====================================================================
# >>> PART 09 : FORMATTER & PEWARNAAN TABEL + TABEL STRATEGI <<<
# =====================================================================
def format_skor(s): return "⭐" * int(s) if pd.notna(s) and int(s) > 0 else "-"
def format_pct(v): return f"{'▲ ' if v > 0 else '▼ '}{v:+.2f}%" if pd.notna(v) and v != 0 else "0.00%"
def format_mom(v): return "▲ Positif" if v == "Positif" else ("▼ Negatif" if v == "Negatif" else v)
def format_desimal(v): return f"{v:.2f}" if pd.notna(v) and v != 0 else "-"
def format_angka(v): return f"{int(v):,}".replace(",", ".") if pd.notna(v) else "-"

def format_singkat_vol(v):
    if pd.isna(v): return "-"
    if v >= 1_000_000: return f"{v/1_000_000:.2f} M Lot"
    elif v >= 1_000: return f"{v/1_000:.2f} K Lot"
    return f"{v:.0f} Lot"

def format_singkat_rp(v):
    if pd.isna(v) or v == 0: return "-"
    if v >= 1_000_000_000_000: return f"🔥 Rp {v/1_000_000_000_000:.2f} T"
    elif v >= 1_000_000_000: return f"💰 Rp {v/1_000_000_000:.2f} M"
    elif v >= 1_000_000: return f"🪙 Rp {v/1_000_000:.2f} Jt"
    return f"Rp {v:,.0f}".replace(",", ".")

def warna_tabel(val):
    if isinstance(val, (int, float)): 
        return 'color: #22c55e; font-weight: 600;' if val > 0 else ('color: #ef4444; font-weight: 600;' if val < 0 else '')
    elif isinstance(val, str):
        if any(x in val for x in ["Positif", "Uptrend", "BELI", "Breakout Upper", "Bottom Rebound", "DALAM AKUISISI", "Rendah", "▲", "Golden Cross", "Bullish", "Tembus MA20", "Akumulasi", "Big Cap", "Gap Up", "Dominan Beli", "Undervalued", "Marubozu", "Dekat Support", "Hammer", "Di Atas VWAP", "Sultan", "Ledakan Ekstrem", "Solid", "Mark-Up", "Jarum Bawah", "Naik", "Open = Low", "Sangat Menarik", "Perfect Uptrend", "Awal Reversal", "Acc"]): return 'color: #22c55e; font-weight: 600;'
        elif any(x in val for x in ["Negatif", "Downtrend", "WAIT & SEE", "Tinggi", "▼", "Death Cross", "Bearish", "Distribusi", "Small Cap", "Gap Down", "Dominan Jual", "Overvalued", "Rawan Pucuk", "Di Bawah VWAP", "Gorengan Sepi", "Sepi", "Tiang Jemuran", "Mark-Down", "Turun", "Open = High", "Tidak Ideal", "Strong Downtrend", "Dist", "Token Mati", "Gagal", "Timeout"]): return 'color: #ef4444; font-weight: 600;'
        elif val == "> 1 Miliar": return 'color: #3b82f6; font-weight: 600;'
        elif any(x in val for x in ["Squeeze", "RENCANA AKUISISI", "Sedang", "Mid Cap", "Seimbang", "Fair Value", "Area Tengah", "Doji", "Ritel Aktif", "Anomali", "Accumulation", "Sideways", "Ideal", "Menengah", "Konsolidasi / Transisi", "Neutral"]): return 'color: #eab308; font-weight: 600;'
        elif "⭐" in val: return 'color: #22c55e;' if len(val) >= 6 else 'color: #ef4444;'
    return ''

def _render_salin_dengan_acak(daftar_ticker, key_state, key_btn):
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
        st.button("🔀", key=key_btn, on_click=_acak,
                  use_container_width=True,
                  help="Acak urutan — dijamin berbeda setiap klik")

def render_strategy_table(df_subset, file_name):
    if not df_subset.empty:
        sort_cols = [c for c in ['Total Score', 'Volume'] if c in df_subset.columns]
        if sort_cols: df_subset = df_subset.sort_values(by=sort_cols, ascending=[False, False]).reset_index(drop=True)
        if "Total Score" in df_subset.columns: df_subset["Total Score"] = df_subset["Total Score"].apply(format_skor)

        kolom_utama = ["Ticker", "Harga (Rp)", "Change (%)", "Value Transaksi", "Volume", "Total Score", "Auto Trading Plan"]
        kolom_tambahan = ["Kelas Transaksi", "Broksum", "Trend MA (5,20,50)", "RVOL (Anomali Vol)", "Tekanan Bandar", "Status Bandar", "Kekuatan A/D", "Sinyal Cuci Barang", "Status BB", "MA Signal"]
        kolom_tampil = [c for c in kolom_utama + kolom_tambahan if c in df_subset.columns]

        styler = df_subset[kolom_tampil].style.format({
            "Harga (Rp)": format_angka, 
            "Volume": format_angka, 
            "Change (%)": format_pct,
            "Value Transaksi": format_singkat_rp
        })
        subset_warna = [c for c in kolom_tampil if c not in ["Ticker", "Auto Trading Plan"]]
        tabel_jadi = styler.map(warna_tabel, subset=subset_warna) if hasattr(styler, 'map') else styler.applymap(warna_tabel, subset=subset_warna)

        st.dataframe(tabel_jadi, use_container_width=True, hide_index=True)

        c1, c2 = st.columns([1, 1])
        buffer = io.BytesIO()
        with pd.ExcelWriter(buffer, engine='openpyxl') as writer: tabel_jadi.to_excel(writer, index=False, sheet_name='Screener')
        c1.download_button(label=f"📥 Download {file_name} (Excel)", data=buffer.getvalue(), file_name=f"{file_name}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key=f"dl_{file_name}")
        with c2:
            _render_salin_dengan_acak(
                df_subset["Ticker"].tolist(),
                key_state=f"acak_{file_name}",
                key_btn=f"btn_acak_{file_name}"
            )
            st.caption("Klik icon 'Copy' untuk paste ke Tab AI — atau 🔀 untuk acak urutan.")
    else: st.info("🔍 Belum ada pergerakan saham yang memenuhi kriteria strategi ini pada sesi saat ini.")


# =====================================================================
# >>> PART 10 : TAB 1 - MARKET OVERVIEW <<<
# =====================================================================
if not df_hasil.empty:
    tab1, tab2, tab3, tab4, tab5, tab6, tab7 = st.tabs([
        "📊 Market Overview", 
        "📌 Screener Utama", 
        "🤖 Asisten AI Spesial", 
        "💼 Portofolio Bot",
        "📚 Riwayat Transaksi",
        "🕵️ Detektif Ledakan & Chat",
        "🎯 BSJP Tepat Sasaran v7"
    ])
    
    with tab1:
        st.markdown("### 📊 Ringkasan Pasar IHSG")
        if REJIM_PASAR:
            _kes = REJIM_PASAR.get("kesimpulan", "")
            _warna = "#22c55e" if _kes == "RAMAI" else ("#ef4444" if _kes == "HATI-HATI" else "#eab308")
            st.markdown(f"""<div class='bandar-box' style="border-left-color:{_warna}">
            🧭 <b>Rejim Pasar: {_kes}</b> — breadth {REJIM_PASAR.get('breadth',0)}
            ({REJIM_PASAR.get('naik',0)} naik / {REJIM_PASAR.get('turun',0)} turun).
            {'Kondisi pasar mendukung strategi momentum.' if _kes=='RAMAI' else ('Pasar melemah — perketat disiplin, kecilkan posisi.' if _kes=='HATI-HATI' else 'Pasar netral, selektif dalam entry.')}
            </div>""", unsafe_allow_html=True)
        
        total_saham = len(df_hasil)
        saham_naik = len(df_hasil[df_hasil['Change (%)'] > 0]) if 'Change (%)' in df_hasil.columns else 0
        saham_turun = len(df_hasil[df_hasil['Change (%)'] < 0]) if 'Change (%)' in df_hasil.columns else 0
        saham_stagnan = total_saham - saham_naik - saham_turun
        
        if 'Turnover' not in df_hasil.columns:
            if 'Volume' in df_hasil.columns and 'Harga (Rp)' in df_hasil.columns:
                df_hasil['Turnover'] = df_hasil['Harga (Rp)'] * df_hasil['Volume'] * 100
            else:
                df_hasil['Turnover'] = 0

        if saham_naik > (saham_turun * 1.5): sentimen_teks, warna_sentimen = "🔥 Sangat Bullish", "#4ade80"
        elif saham_turun > (saham_naik * 1.5): sentimen_teks, warna_sentimen = "🩸 Sangat Bearish", "#f87171"
        else: sentimen_teks, warna_sentimen = "⚖️ Konsolidasi (Ragu)", "#facc15"
                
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
            tabel_warna = styler.map(warna_tabel, subset=['Change (%)']) if hasattr(styler, 'map') else styler.applymap(warna_tabel, subset=['Change (%)'])
            st.dataframe(tabel_warna, use_container_width=True, hide_index=True)

        with c1:
            st.markdown("#### 🔥 Top Gainers")
            if 'Change (%)' in df_hasil.columns:
                df_gainer = df_hasil.nlargest(10, 'Change (%)')
                render_top_table(df_gainer, ['Ticker', 'Harga (Rp)', 'Change (%)'], {'Harga (Rp)': format_angka, 'Change (%)': format_pct})
            
        with c2:
            st.markdown("#### 🩸 Top Losers")
            if 'Change (%)' in df_hasil.columns:
                df_loser = df_hasil.nsmallest(10, 'Change (%)')
                render_top_table(df_loser, ['Ticker', 'Harga (Rp)', 'Change (%)'], {'Harga (Rp)': format_angka, 'Change (%)': format_pct})
            
        st.markdown("<br>", unsafe_allow_html=True)
            
        with c3:
            st.markdown("#### 🌊 Top Volume")
            if 'Volume' in df_hasil.columns:
                df_vol = df_hasil.nlargest(10, 'Volume')
                render_top_table(df_vol, ['Ticker', 'Harga (Rp)', 'Volume', 'Change (%)'], {'Harga (Rp)': format_angka, 'Volume': format_singkat_vol, 'Change (%)': format_pct})
            
        with c4:
            st.markdown("#### 💰 Top Value (Turnover)")
            if 'Turnover' in df_hasil.columns:
                df_val = df_hasil.nlargest(10, 'Turnover')
                render_top_table(df_val, ['Ticker', 'Harga (Rp)', 'Turnover', 'Change (%)'], {'Harga (Rp)': format_angka, 'Turnover': format_singkat_rp, 'Change (%)': format_pct})


# =====================================================================
# >>> PART 11 : TAB 2 - SCREENER UTAMA <<<
# =====================================================================
    with tab2:
        def reset_semua_filter():
            for k, info in MASTER_FILTERS.items():
                if f"main_{k}" in st.session_state:
                    st.session_state[f"main_{k}"] = info["options"][0]
            st.session_state["pencarian_ticker"] = ""
            st.session_state["pencarian_broker"] = ""
            st.session_state["batas_harga_min"] = 0
            st.session_state["batas_harga_max"] = 0

        # ==========================================
        # DEFINISI GRUP FILTER (untuk layout rapih)
        # ==========================================
        GRUP_FILTER = [
            ("🏢 Fundamental & Likuiditas", ["Kategori", "Valuasi", "Kelas Transaksi", "Likuiditas", "Likuiditas Harga", "Status Akuisisi", "Status Sentimen"]),
            ("📈 Teknikal Klasik", ["RSI (14D)", "RSI Zone", "MA Signal", "Trend MA (5,20,50)", "MA Cross", "MACD", "Status Stochastic", "Status BB"]),
            ("🎯 Entry, Exit & Risiko", ["Risk/Reward Ratio", "Posisi Entry", "Status Open", "Status Gap", "Sinyal Cuci Barang", "Pola Candle", "Risiko"]),
            ("🕵️ Bandarmologi & Volume", ["Status Bandar", "Tekanan Bandar", "OBV Trend", "Kekuatan A/D", "RVOL (Anomali Vol)", "Karakter Gorengan", "Vol Breakout MA20"]),
            ("🌊 Siklus & Behavior", ["Fase Siklus Bandar", "Kondisi Supply", "Streak Harian", "Kelas Perubahan", "Prediksi Machine Learning", "Total Score", "Rekomendasi"]),
            ("🆕 Filter Baru (Net Asing & Sisir)", ["Pola Sisir", "Net Asing", "Skor Broker Hot"])
        ]

        with st.expander("🛠️ Buka Panel Filter Lengkap (Dikelompokkan)", expanded=False):
            st.button("🔄 Reset Semua Filter ke Bawaan (Semua)", on_click=reset_semua_filter, use_container_width=True)

            # Helper render 1 grup pakai 3 kolom
            def _render_grup(nama_grup, daftar_key, col_count=3):
                st.markdown(f"**{nama_grup}**")
                cols = st.columns(col_count)
                hasil = {}
                for idx, db_key in enumerate(daftar_key):
                    if db_key not in MASTER_FILTERS:
                        continue
                    info = MASTER_FILTERS[db_key]
                    with cols[idx % col_count]:
                        val_sekarang = st.session_state.get(f"main_{db_key}", info["options"][0])
                        idx_opsi = info["options"].index(val_sekarang) if val_sekarang in info["options"] else 0
                        hasil[db_key] = st.selectbox(info["label"], info["options"], index=idx_opsi, key=f"main_{db_key}", on_change=manual_override)
                return hasil

            st.markdown("---")
            filter_terpilih = {}
            for nama_grup, daftar_key in GRUP_FILTER:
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
        
        # ==========================================
        # APPLY FILTER (handle field baru = string match)
        # ==========================================
        # Daftar field yang pakai string match (bukan exact equality)
        MATCH_CONTAINS_FIELDS = {
            "Streak Harian": {"Naik Beruntun": "Naik", "Turun Beruntun": "Turun", "Sideways / Stagnan": "Sideways"},
            "Status Gap": {"Gap Up": "Gap Up", "Gap Down": "Gap Down", "Normal": "Normal"},
            "Kelas Perubahan": {
                "🚀 ARA (> +10%)": "ara_10",
                "📈 Naik Kuat (+5% s/d +10%)": "up_5_10",
                "🌿 Naik Tipis (0 s/d +5%)": "up_0_5",
                "💤 Stagnan (0%)": "stag",
                "🔻 Turun Tipis (-5% s/d 0%)": "dn_5_0",
                "🩸 Turun Tajam (< -5%)": "dn_lt5"
            }
        }
        
        for db_key, nilai in filter_terpilih.items():
            if nilai == "Semua":
                continue
            if db_key == "RSI (14D)":
                if "RSI (14D)" in df_filtered.columns:
                    df_filtered = df_filtered[df_filtered["RSI (14D)"] > 50] if "Bullish" in nilai else df_filtered[df_filtered["RSI (14D)"] <= 50]
                continue
            if db_key == "Total Score":
                if "Total Score" in df_filtered.columns:
                    df_filtered = df_filtered[df_filtered["Total Score"] == int(nilai)]
                continue
            if db_key == "Kategori" and nilai == "Mid Cap (Lapis 2) + Small Cap (Lapis 3)":
                if "Kategori" in df_filtered.columns:
                    df_filtered = df_filtered[df_filtered["Kategori"].isin(["Mid Cap (Lapis 2)", "Small Cap (Lapis 3)"])]
                continue
            if db_key == "Vol Breakout MA20":
                if "Vol Breakout" in df_filtered.columns:
                    df_filtered = df_filtered[df_filtered["Vol Breakout"] == nilai]
                continue
            # ===== FILTER VIRTUAL BARU (dihitung dari kolom fisik) =====
            if db_key == "Pola Sisir" and nilai != "Semua":
                if "Pola Sisir" in df_filtered.columns:
                    kol = df_filtered["Pola Sisir"].astype(str)
                    if nilai == "Pola Sisir (Naik)":
                        df_filtered = df_filtered[kol.str.contains("Pola Sisir", na=False) & ~kol.str.contains("Lemah", na=False)]
                    elif nilai == "Pola Sisir Lemah":
                        df_filtered = df_filtered[kol.str.contains("Lemah", na=False)]
                    elif nilai == "Tidak Ada":
                        df_filtered = df_filtered[~kol.str.contains("Pola Sisir", na=False)]
                continue
            if db_key == "Net Asing" and nilai != "Semua":
                if "Net Asing (Rp)" in df_filtered.columns:
                    _nf = pd.to_numeric(df_filtered["Net Asing (Rp)"], errors="coerce")
                    if nilai == "Asing Akumulasi (+)":
                        df_filtered = df_filtered[_nf > 0]
                    elif nilai == "Asing Distribusi (−)":
                        df_filtered = df_filtered[_nf < 0]
                    elif nilai == "Netral (0)":
                        df_filtered = df_filtered[_nf == 0]
                continue
            if db_key == "Skor Broker Hot" and nilai != "Semua":
                if "Skor Broker" in df_filtered.columns:
                    _sb = pd.to_numeric(df_filtered["Skor Broker"], errors="coerce").fillna(0)
                    if nilai == "Panas (≥ 3)":
                        df_filtered = df_filtered[_sb >= 3]
                    elif nilai == "Hangat (≥ 1)":
                        df_filtered = df_filtered[_sb >= 1]
                    elif nilai == "Ada Aktivitas (> 0)":
                        df_filtered = df_filtered[_sb > 0]
                continue
            if db_key == "Likuiditas Harga" and nilai != "Semua":
                _hp = pd.to_numeric(df_filtered.get("Harga (Rp)"), errors="coerce")
                if nilai == "Penny (< Rp 200)":
                    df_filtered = df_filtered[_hp < 200]
                elif nilai == "Murah (Rp 200 - 1.000)":
                    df_filtered = df_filtered[(_hp >= 200) & (_hp <= 1000)]
                elif nilai == "Menengah (Rp 1.000 - 5.000)":
                    df_filtered = df_filtered[(_hp > 1000) & (_hp <= 5000)]
                elif nilai == "Mahal (> Rp 5.000)":
                    df_filtered = df_filtered[_hp > 5000]
                continue
            if db_key == "RSI Zone" and nilai != "Semua":
                if "RSI (14D)" in df_filtered.columns:
                    _rsi = pd.to_numeric(df_filtered["RSI (14D)"], errors="coerce")
                    if nilai == "Oversold (< 30)":
                        df_filtered = df_filtered[_rsi < 30]
                    elif nilai == "Bearish (30-50)":
                        df_filtered = df_filtered[(_rsi >= 30) & (_rsi <= 50)]
                    elif nilai == "Bullish (50-70)":
                        df_filtered = df_filtered[(_rsi > 50) & (_rsi <= 70)]
                    elif nilai == "Overbought (> 70)":
                        df_filtered = df_filtered[_rsi > 70]
                continue
            # ===== AKHIR FILTER VIRTUAL =====
            if db_key == "Streak Harian":
                if "Streak Harian" in df_filtered.columns:
                    pola = MATCH_CONTAINS_FIELDS["Streak Harian"].get(nilai, "")
                    if pola:
                        df_filtered = df_filtered[df_filtered["Streak Harian"].astype(str).str.contains(pola, na=False, case=False)]
                continue
            if db_key == "Status Gap":
                if "Status Gap" in df_filtered.columns:
                    pola = MATCH_CONTAINS_FIELDS["Status Gap"].get(nilai, "")
                    if pola:
                        df_filtered = df_filtered[df_filtered["Status Gap"].astype(str).str.contains(pola, na=False, case=False)]
                continue
            if db_key == "Kelas Perubahan":
                if "Change (%)" in df_filtered.columns:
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
                continue
            if db_key in df_filtered.columns: 
                df_filtered = df_filtered[df_filtered[db_key] == nilai]

        if not df_filtered.empty:
            st.caption(f"Menampilkan **{len(df_filtered)}** saham yang lolos filter dari total **{len(df_hasil)}** saham.")
            st.markdown("<div class='view-mode-container'>", unsafe_allow_html=True)
            mode_tampilan = st.radio("👁️ Pilih Mode Tampilan Tabel:", ["🚀 Ringkasan Cepat", "👤 Bandarmologi & Wyckoff", "📈 Teknikal & Support", "💎 Fundamental & Likuiditas", "🌌 Tampilkan Semua Kolom"], horizontal=True)
            st.markdown("</div>", unsafe_allow_html=True)
            
            cp1, cp2, cp3 = st.columns([1, 1, 2])
            with cp1: per_hal = st.selectbox("Tampilkan baris:", [20, 50, 100])
            tot_hal = int(np.ceil(len(df_filtered) / per_hal))
            with cp2: hal_aktif = st.selectbox("Halaman:", range(1, tot_hal + 1)) if tot_hal > 0 else 1
                    
            idx_awal = (hal_aktif - 1) * per_hal
            df_tampil = df_filtered.iloc[idx_awal : idx_awal + per_hal].copy()
            if "Total Score" in df_tampil.columns: df_tampil["Total Score"] = df_tampil["Total Score"].apply(format_skor)
            
            kolom_ringkasan = ["Ticker", "Harga (Rp)", "Change (%)", "Value Transaksi", "Volume", "Broksum", "Rekomendasi", "Status Open", "Posisi VWAP", "Total Score", "Auto Trading Plan"]
            kolom_bandar = ["Ticker", "Harga (Rp)", "Change (%)", "Value Transaksi", "Broksum", "Fase Siklus Bandar", "Kekuatan A/D", "Status Bandar", "RVOL (Anomali Vol)", "Karakter Gorengan", "Tekanan Bandar", "OBV Trend", "Kondisi Supply", "Prediksi Machine Learning"]
            kolom_teknikal = ["Ticker", "Harga (Rp)", "Change (%)", "Value Transaksi", "Auto Trading Plan", "Risk/Reward Ratio", "Status Fibonacci", "Sinyal Cuci Barang", "Posisi Entry", "Pola Candle", "Trend MA (5,20,50)", "MA Signal", "Status BB", "RSI (14D)", "MACD", "Status Stochastic"]
            kolom_fundamental = ["Ticker", "Harga (Rp)", "Value Transaksi", "Kategori", "Valuasi", "PER (x)", "PBV (x)", "Kelas Transaksi", "Likuiditas", "Status Sentimen",
                                 "Mkt Cap (Exodus)", "PE TTM (Exodus)", "PBV (Exodus)", "P/S TTM (Exodus)", "Earnings Yield", "Div Yield", "F-Score", "EPS Rating", "RS Rating", "BVPS (Exodus)", "PEG",
                                 "Net Asing (Rp)", "Skor Broker"]
            kolom_semua = ["Ticker", "Value Transaksi", "Broksum", "Status Open", "Risk/Reward Ratio", "Status Fibonacci", "Auto Trading Plan", "Streak Harian", "Sinyal Cuci Barang", "Kategori", "Kelas Transaksi", "Valuasi", "Harga (Rp)", "PER (x)", "PBV (x)", "Harga MA20", "Posisi VWAP", "Support", "Resistance", "Posisi Entry", "Pola Candle", "Change (%)", "Volume", "RVOL (Anomali Vol)", "Vol Breakout", "Status Gap", "Fase Siklus Bandar", "Karakter Gorengan", "Tekanan Bandar", "Kekuatan A/D", "Status Bandar", "OBV Trend", "RSI (14D)", "Momentum", "Trend MA (5,20,50)", "MA Signal", "MA Cross", "MACD", "Status Stochastic", "Status BB", "Risiko", "Likuiditas", "Status Sentimen", "Prediksi Machine Learning", "Kondisi Supply", "Total Score", "Rekomendasi",
                             "Mkt Cap (Exodus)", "PE TTM (Exodus)", "PBV (Exodus)", "P/S TTM (Exodus)", "Earnings Yield", "Div Yield", "F-Score", "EPS Rating", "RS Rating", "BVPS (Exodus)", "PEG"]
            
            if "Ringkasan" in mode_tampilan: kolom_pilih = kolom_ringkasan
            elif "Bandarmologi" in mode_tampilan: kolom_pilih = kolom_bandar
            elif "Teknikal" in mode_tampilan: kolom_pilih = kolom_teknikal
            elif "Fundamental" in mode_tampilan: kolom_pilih = kolom_fundamental
            else: kolom_pilih = kolom_semua

            kolom_ada = [c for c in kolom_pilih if c in df_tampil.columns]
            format_dict = {}
            for col in ["Harga (Rp)", "Harga MA20", "Support", "Resistance", "Volume"]:
                if col in df_tampil.columns: format_dict[col] = format_angka
            if "Change (%)" in df_tampil.columns: format_dict["Change (%)"] = format_pct
            if "Momentum" in df_tampil.columns: format_dict["Momentum"] = format_mom
            if "Value Transaksi" in df_tampil.columns: format_dict["Value Transaksi"] = format_singkat_rp
            for col in ["PER (x)", "PBV (x)"]:
                if col in df_tampil.columns: format_dict[col] = format_desimal
            def _fund_num(v):
                # 0/NaN = data N/A di Stockbit → tampil "-", selain itu 2 desimal
                if pd.isna(v) or v == 0: return "-"
                return f"{v:,.2f}"

            def _fund_int(v):
                if pd.isna(v) or v == 0: return "-"
                return f"{v:.0f}"

            for col in ["PE TTM (Exodus)", "PBV (Exodus)", "P/S TTM (Exodus)", "Earnings Yield", "Div Yield", "BVPS (Exodus)", "PEG"]:
                if col in df_tampil.columns: format_dict[col] = _fund_num
            for col in ["F-Score", "EPS Rating", "RS Rating"]:
                if col in df_tampil.columns: format_dict[col] = _fund_int
            if "Mkt Cap (Exodus)" in df_tampil.columns: format_dict["Mkt Cap (Exodus)"] = format_singkat_rp
            if "Net Asing (Rp)" in df_tampil.columns: format_dict["Net Asing (Rp)"] = format_singkat_rp
            for _c in ["Skor Broker"]:
                if _c in df_tampil.columns: format_dict[_c] = _fund_num
            if "RSI (14D)" in df_tampil.columns: format_dict["RSI (14D)"] = "{:.0f}"

            styler_obj = df_tampil[kolom_ada].style.format(format_dict)
            subset_warna = [c for c in kolom_ada if c not in ["Ticker", "Auto Trading Plan"]]
            tabel_akhir = styler_obj.map(warna_tabel, subset=subset_warna) if hasattr(styler_obj, 'map') else styler_obj.applymap(warna_tabel, subset=subset_warna)
            st.dataframe(tabel_akhir, use_container_width=True, hide_index=True)
            
            st.markdown("---")
            col_dl, col_wl = st.columns([1, 1])
            with col_dl:
                csv_filter = df_filtered[kolom_ada].to_csv(index=False).encode('utf-8')
                st.download_button(label=f"📥 Download Data Tabel CSV", data=csv_filter, file_name=f"Screener_View_{datetime.now().strftime('%Y%m%d_%H%M')}.csv", mime="text/csv", key="dl_tab2")
            with col_wl:
                _render_salin_dengan_acak(
                    df_filtered["Ticker"].tolist(),
                    key_state="acak_tab2",
                    key_btn="btn_acak_tab2"
                )
                st.caption("Klik icon 'Copy' untuk paste massal ke Tab AI — atau 🔀 untuk acak urutan.")
        else: st.warning("Tidak ada data sesuai filter.")


# =====================================================================
# >>> PART 12 : TAB 3 - ASISTEN AI SPESIAL (RUMUS v6.1 + RADAR LIVE + TELEGRAM SNAPSHOT) <<<
# =====================================================================
    VERSI_SIDANG = "v6.2"
    MAX_CHANGE_BELI = 15.0  # saringan keras BSJP (sinkron dengan sidang_lib.py & bot_simulator.py)
    FILE_CACHE_AUTOPILOT = "Database/cache_autopilot.json"

    # S1 — Helper simpan snapshot sidang ke R2 (dipakai Radar Live + bot Telegram)
    def simpan_snapshot_radar(keranjang, stempel_data, keranjang_top3=None):
        try:
            path = os.path.join("Database", "radar_snapshot.json")
            if keranjang_top3 is None and os.path.exists(path):
                try:
                    keranjang_top3 = json.load(open(path)).get("keranjang_top3")
                except Exception:
                    keranjang_top3 = None
            snap = {"stempel_data": stempel_data, "versi": VERSI_SIDANG, "keranjang": keranjang,
                    "waktu": (datetime.utcnow() + timedelta(hours=7)).strftime("%Y-%m-%d %H:%M:%S")}
            if keranjang_top3 is not None:
                snap["keranjang_top3"] = keranjang_top3
            with open(path, "w") as f: json.dump(snap, f)
            import r2_client
            r2_client.upload_arsip(path, "Database/radar_snapshot.json")
        except Exception:
            pass

    with tab3:
        st.markdown("## 🦅 Radar BSJP & Laboratorium Forensik AI")
        st.markdown("<div class='bandar-box-green'><b>💡 INFO:</b> Gunakan kotak pilihan (Dropdown) di bawah ini untuk beralih antar strategi atau mode AI agar tampilan lebih rapi.</div>", unsafe_allow_html=True)
        
        if 'Tekanan Bandar' not in df_hasil.columns:
            st.warning("⏳ **Fitur Radar belum menerima data terbaru.** Harap jalankan 'update_data.py'.")
        else:
            # --- SUSUNAN RUMUS v6.1: gate intraday ganda (reb low ATAU naik dari open) ---
            df_v1 = df_v2 = df_v3 = df_v4 = df_v5 = df_v6 = df_v7 = df_v8 = df_v9 = pd.DataFrame()
            if not df_hasil.empty:
                vwap_ok = (df_hasil.get('Posisi VWAP', '') != 'Di Bawah VWAP (Lemah)')
                vwap_kuat = (df_hasil.get('Posisi VWAP', '') == 'Di Atas VWAP (Kuat)')
                akumulasi_pro = (df_hasil.get('Kekuatan A/D', '') == 'Akumulasi Pro (Smart Money)')
                change_num = pd.to_numeric(df_hasil.get('Change (%)', 0), errors='coerce')
                supply_banjir = df_hasil['Kondisi Supply'].astype(str).str.contains('Banjir', na=False) if 'Kondisi Supply' in df_hasil.columns else False
                score_num = pd.to_numeric(df_hasil.get('Total Score', 0), errors='coerce')
                pola_sisir_aktif = df_hasil.get('Pola Sisir', '').astype(str).str.contains('Pola Sisir', na=False) if 'Pola Sisir' in df_hasil.columns else pd.Series(False, index=df_hasil.index)
                # --- FILTER SAHAM SUSPEND (beku / delisted) — tidak masuk rumus mana pun ---
                try:
                    _delisted = set()
                    _fd = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                       "..", "DATA-CENTER", "Konfigurasi", "saham_delisted.txt")
                    if os.path.exists(_fd):
                        _delisted = {l.strip().upper() for l in open(_fd) if l.strip()}
                except Exception:
                    _delisted = set()
                try:
                    from suspend_helper import muat_suspended_hari_ini
                    _susp = muat_suspended_hari_ini(os.path.dirname(os.path.abspath(__file__)))
                except Exception:
                    _susp = set()
                _hh = pd.to_numeric(df_hasil.get('Harga (Rp)', 0), errors='coerce')
                _ss = pd.to_numeric(df_hasil.get('Support', 0), errors='coerce')
                _rr = pd.to_numeric(df_hasil.get('Resistance', 0), errors='coerce')
                _mma = pd.to_numeric(df_hasil.get('Harga MA20', 0), errors='coerce')
                _beku = (_hh > 0) & (_hh == _mma) & (_ss == _rr) & (_hh == _ss)
                _aktif = ~(_beku | df_hasil['Ticker'].astype(str).str.upper().isin(_delisted | _susp))
                df_hasil = df_hasil[_aktif].copy()
                vol_tembus = (df_hasil.get('Vol Breakout', '') == 'Tembus MA20')
                haka = (df_hasil.get('Tekanan Bandar', '') == 'Dominan Beli (Hajar Kanan)')
                mark_up = (df_hasil.get('Fase Siklus Bandar', '') == 'Mark-Up (Fase Pesta)')
                macd_bull = (df_hasil.get('MACD', '') == 'Strong Bullish')

                # --- v6.1: state intraday ganda + skor pembekal (identik sidang_lib) ---
                try:
                    from sidang_lib import muat_rebound_state, muat_open_state, muat_skor_pembekal
                    _reb_state = muat_rebound_state(os.path.dirname(os.path.abspath(__file__)))
                    _opn_state = muat_open_state(os.path.dirname(os.path.abspath(__file__)))
                    _skor_bekal = muat_skor_pembekal(os.path.dirname(os.path.abspath(__file__)))
                except Exception:
                    _reb_state, _opn_state, _skor_bekal = {}, {}, {}
                _tk = df_hasil['Ticker'].astype(str).str.upper()
                _gab = {t: (_reb_state.get(t, _opn_state.get(t, (0, 0)))[0], 0)
                        for t in set(_reb_state) | set(_opn_state)}
                _reb_pct = _tk.map({t: v[0] for t, v in _gab.items()}).fillna(0).astype(float)
                reb_dini = (_reb_pct >= 3.0)     # gate intraday: reb low ATAU naik dari open
                reb_besar = (_reb_pct >= 8.0)    # momentum kedua (pyramiding)
                _sk = _tk.map(_skor_bekal).fillna(0).astype(int)
                bekal_min = (_sk >= 2)           # pembekal kemarin = pelunak, bukan syarat
                # --- v6.1 kolom intraday hari ini ---
                supply_kering = df_hasil['Kondisi Supply'].astype(str).str.contains('Kering', na=False) if 'Kondisi Supply' in df_hasil.columns else False
                marubozu = (df_hasil.get('Pola Candle', '') == 'Marubozu (Strong Bullish)')
                hammer = (df_hasil.get('Pola Candle', '') == 'Hammer (Potensi Reversal)') | \
                         (df_hasil.get('Sinyal Cuci Barang', '') == 'Jarum Bawah (Sinyal Pantulan Kuat)')
                # fix bug v6.0: sisir AKTIF = spike 12H saja (filter lama ikut tangkap "Sisir Lemah")
                sisir_aktif = df_hasil.get('Pola Sisir', '').astype(str).str.contains('spike 12H', na=False) if 'Pola Sisir' in df_hasil.columns else pd.Series(False, index=df_hasil.index)
                # RUMUS 1 — Hajar Kanan Momentum (inti v6.1)
                cond_v1 = (haka & reb_dini & ~supply_banjir &
                           (vwap_kuat | marubozu))
                df_v1 = df_hasil[cond_v1].copy()

                # RUMUS 2 — Marubozu Breakout
                cond_v2 = (marubozu & reb_dini & vol_tembus & ~supply_banjir)
                df_v2 = df_hasil[cond_v2].copy()

                # RUMUS 3 — Sisir Aktif Breakout (spike 12H asli)
                cond_v3 = (sisir_aktif & reb_dini & ~supply_banjir)
                df_v3 = df_hasil[cond_v3].copy()

                # RUMUS 4 — Pantulan Hammer (jarum bawah + pembekal pelunak)
                cond_v4 = (hammer & reb_dini & (bekal_min | akumulasi_pro) &
                           vwap_ok & ~supply_banjir)
                df_v4 = df_hasil[cond_v4].copy()

                # RUMUS 5 — Akumulasi Pro Turnaround
                cond_v5 = (akumulasi_pro & reb_dini & haka & ~supply_banjir)
                df_v5 = df_hasil[cond_v5].copy()

                # RUMUS 6 — Mark-Up Kontinu (fase pesta + konfirmasi intraday)
                cond_v6 = (mark_up & reb_dini & ~supply_banjir &
                           (haka | vol_tembus))
                df_v6 = df_hasil[cond_v6].copy()

                # RUMUS 7 — Momentum Besar (reb>=8%: pyramiding)
                cond_v7 = (reb_besar & vol_tembus & (haka | akumulasi_pro | macd_bull) & ~supply_banjir)
                df_v7 = df_hasil[cond_v7].copy()

                # RUMUS 8 — MACD Bull Rebound
                cond_v8 = (macd_bull & reb_dini & (haka | akumulasi_pro) & ~supply_banjir)
                df_v8 = df_hasil[cond_v8].copy()

                # RUMUS 9 — Skor Tinggi Konfirmasi
                cond_v9 = ((score_num >= 5) & reb_dini & (haka | vol_tembus | macd_bull) & ~supply_banjir)
                df_v9 = df_hasil[cond_v9].copy()

            tab_screener, tab_ai = st.tabs(["🎯 Screener Spesial", "🧠 Asisten AI"])
            
            with tab_screener:
                pilihan_v = st.selectbox(
                    "Pilih Rumus Screener BSJP:",
                    [
                        "RUMUS 1 : Hajar Kanan Momentum 🥊",
                        "RUMUS 2 : Marubozu Breakout 💥",
                        "RUMUS 3 : Sisir Aktif Breakout 🪮",
                        "RUMUS 4 : Pantulan Hammer 📌",
                        "RUMUS 5 : Akumulasi Turnaround 🧠",
                        "RUMUS 6 : Mark-Up Kontinu 🎉",
                        "RUMUS 7 : Momentum Besar 🚀",
                        "RUMUS 8 : MACD Bull Rebound ⚡",
                        "RUMUS 9 : Skor Tinggi Konfirmasi ⭐"
                    ]
                )
                
                st.markdown("---")
                if "RUMUS 1" in pilihan_v:
                    render_strategy_table(df_v1, "Screener_Rumus_1")
                elif "RUMUS 2" in pilihan_v:
                    render_strategy_table(df_v2, "Screener_Rumus_2")
                elif "RUMUS 3" in pilihan_v:
                    render_strategy_table(df_v3, "Screener_Rumus_3")
                elif "RUMUS 4" in pilihan_v:
                    render_strategy_table(df_v4, "Screener_Rumus_4")
                elif "RUMUS 5" in pilihan_v:
                    render_strategy_table(df_v5, "Screener_Rumus_5")
                elif "RUMUS 6" in pilihan_v:
                    render_strategy_table(df_v6, "Screener_Rumus_6")
                elif "RUMUS 7" in pilihan_v:
                    render_strategy_table(df_v7, "Screener_Rumus_7")
                elif "RUMUS 8" in pilihan_v:
                    render_strategy_table(df_v8, "Screener_Rumus_8")
                elif "RUMUS 9" in pilihan_v:
                    render_strategy_table(df_v9, "Screener_Rumus_9")

            with tab_ai:
                pilihan_ai = st.selectbox(
                    "Pilih Mode Analisis AI:",
                    [
                        "🤖 AI Bandar (Persiapan BSJP)", 
                        "🔎 Forensik Bandar (Bongkar DNA ARA)", 
                        "🎯 Pemburu ARA (Spesialis DNA Ledakan)"
                    ]
                )
                st.markdown("---")
                
                if "AI Bandar" in pilihan_ai:
                    st.subheader("🤖 AI Bandar (Persiapan BSJP Besok)")
                    
                    tab_otomatis, tab_manual, tab_acak = st.tabs(["🛸 Auto-Pilot 9 Rumus (Spreadsheet)", "✍️ Mode Manual (Paste Saham)", "🎲 Uji Konsistensi 9 Ronde"])
                    
                    with tab_otomatis:
                        st.markdown("Sistem akan menyeleksi 15 saham terbaik per rumus secara global, lalu AI akan memilih Top 5 untuk dicetak ke tabel Spreadsheet.")
                        
                        paksa_sidang = st.checkbox("🔄 Paksa Sidang Ulang (abaikan cache Mode Kilat)", key="paksa_sidang_ulang")

                        if st.button("🗑️ Hapus Cache Sidang", key="hapus_cache_sidang"):
                            try:
                                if os.path.exists(FILE_CACHE_AUTOPILOT):
                                    os.remove(FILE_CACHE_AUTOPILOT)
                                    st.success("✅ Cache sidang dihapus. Sidang berikutnya mulai dari awal.")
                                else:
                                    st.info("Tidak ada cache tersimpan.")
                            except Exception as e:
                                st.error(f"Gagal hapus cache: {e}")

                        if st.button("🛸 Jalankan Auto-Pilot Ultimate", type="primary", key="autopilot_utama"):
                            
                            GEMINI_API_KEY = st.secrets.get("GEMINI_API_KEY", os.environ.get("GEMINI_API_KEY"))
                            
                            if not GEMINI_API_KEY:
                                st.error("❌ Kunci API GEMINI belum dipasang!")
                            else:
                                daftar_rumus = {
                                    1: df_v1, 2: df_v2, 3: df_v3, 
                                    4: df_v4, 5: df_v5, 6: df_v6, 
                                    7: df_v7, 8: df_v8, 9: df_v9
                                }
                                
                                stempel_data = str(df_hasil["Terakhir Update"].iloc[0]) if "Terakhir Update" in df_hasil.columns else "tanpa_stempel"
                                
                                keranjang_spreadsheet = None
                                if not paksa_sidang and os.path.exists(FILE_CACHE_AUTOPILOT):
                                    try:
                                        with open(FILE_CACHE_AUTOPILOT, "r") as f: cache_muat = json.load(f)
                                        if cache_muat.get("stempel_data") == stempel_data and cache_muat.get("versi") == VERSI_SIDANG and cache_muat.get("keranjang"):
                                            ada_isi_cache = any(len([t for t in cache_muat["keranjang"].get(f"RUMUS {i}", []) if t]) > 0 for i in range(1, 10))
                                            if ada_isi_cache:
                                                keranjang_spreadsheet = cache_muat["keranjang"]
                                                st.info("⚡ **Mode Kilat Aktif:** Data belum berubah sejak sidang terakhir — hasil ditampilkan instan dari cache.")
                                    except: pass
                                
                                if keranjang_spreadsheet is None:
                                    progress_bar = st.progress(0)
                                    status_teks = st.empty()
                                    
                                    keranjang_spreadsheet, err_global, laporan_sidang = jalankan_sidang_autopilot(daftar_rumus, df_hasil, GEMINI_API_KEY, progress_bar, status_teks)
                                    
                                    if err_global:
                                        st.error(err_global)
                                    else:
                                        df_laporan = pd.DataFrame([{
                                            "Rumus": f"RUMUS {i}",
                                            "Status": laporan_sidang[i]["status"],
                                            "Keterangan": laporan_sidang[i]["detail"]
                                        } for i in range(1, 10)])
                                        st.markdown("### 🧾 Laporan Sidang (Transparan)")
                                        st.dataframe(df_laporan, use_container_width=True, hide_index=True)
                                        
                                        ada_isi = any(laporan_sidang[i]["status"] == "✅ Sukses" for i in range(1, 10))
                                        if ada_isi:
                                            try:
                                                with open(FILE_CACHE_AUTOPILOT, "w") as f:
                                                    json.dump({"stempel_data": stempel_data, "versi": VERSI_SIDANG, "keranjang": keranjang_spreadsheet}, f, indent=4)
                                            except: pass
                                            muat_keranjang_radar.clear()
                                            # S2a — simpan snapshot untuk Telegram
                                            simpan_snapshot_radar(keranjang_spreadsheet, stempel_data)
                                            status_teks.success("🎉 MISSION ACCOMPLISHED! SELURUH RUMUS BERHASIL DISARING!")
                                            st.balloons()
                                        else:
                                            status_teks.warning("⚠️ Sidang selesai tetapi tidak ada jawara. Baca Laporan Sidang untuk tahu penyebab pastinya.")
                                
                                st.markdown("### 📋 Tabel Master Portofolio (Siap Salin)")
                                
                                for kunci in keranjang_spreadsheet:
                                    keranjang_spreadsheet[kunci] = (keranjang_spreadsheet[kunci] + ["", "", "", "", ""])[:5]
                                
                                df_spreadsheet = pd.DataFrame(keranjang_spreadsheet)
                                
                                st.data_editor(df_spreadsheet, use_container_width=True, hide_index=True)

                    with tab_manual:
                        st.markdown("Paste saham yang MASIH MERAH / SIDEWAYS. AI akan mencari siapa yang siap terbang besok.")
                        input_saham_massal = st.text_area("📋 Paste Daftar Saham (Pisahkan dengan Enter/Spasi):", placeholder="Contoh:\nDMAS\nINDF", height=200, key="input_ai_bandar")
                        
                        if st.button("🔮 Mulai Eksekusi AI Bandar"):
                            saham_bersih = [s.strip().upper() for s in re.split(r'[,\s\n]+', input_saham_massal) if s.strip()]
                            saham_unik = list(dict.fromkeys(saham_bersih))
                            saham_valid = [s for s in saham_unik if s in df_hasil['Ticker'].values]
                            
                            df_valid = df_hasil[df_hasil['Ticker'].isin(saham_valid)].copy()
                            if 'Change (%)' in df_valid.columns:
                                df_valid = df_valid[df_valid['Change (%)'] <= 5.0]
                                saham_valid = df_valid['Ticker'].tolist()

                            if not saham_valid:
                                st.error("❌ Saham yang Anda masukkan sudah terbang terlalu tinggi (>5%). Gunakan AI Bandar untuk mencari saham yang masih di bawah!")
                            else:
                                if len(saham_valid) > 19:
                                    st.info("🤖 Menyaring 19 saham terbaik untuk mencegah limit AI...")
                                    df_valid = df_valid.sort_values(by=['Total Score', 'Volume'], ascending=[False, False])
                                    saham_valid = df_valid['Ticker'].head(19).tolist()
                                
                                with st.spinner(f"Menganalisa {len(saham_valid)} saham untuk BSJP besok..."):
                                    data_kompilasi = {}
                                    for ticker in saham_valid:
                                        data_saham = df_hasil[df_hasil['Ticker'] == ticker].iloc[0]
                                        teks_ringkasan = get_historical_summary(ticker)
                                        data_kompilasi[ticker] = {
                                            'harga': data_saham.get('Harga (Rp)', 0),
                                            'change': data_saham.get('Change (%)', 0), 
                                            'broksum': data_saham.get('Broksum', 'Tidak Ada'),
                                            'status': data_saham.get('Fase Siklus Bandar', 'Normal'),
                                            'skor': data_saham.get('Total Score', 0),
                                            'histori': teks_ringkasan if teks_ringkasan else "Arsip belum tersedia."
                                        }
                                    hasil_ai = analisa_bandar_ai_multisaham(data_kompilasi, 'pilihan_ai')
                                    st.info(hasil_ai)

                    # >>> Tab 9 Ronde Uji Konsistensi
                    with tab_acak:
                        st.markdown("Paste puluhan saham → AI memilih Top 5 → urutan diacak otomatis → diulang sampai **9 ronde**. Hasil dicetak sebagai spreadsheet murni, tanpa penjelasan.")
                        input_acak = st.text_area("📋 Paste Daftar Saham (Enter/Spasi):", height=200, key="input_acak_9ronde", placeholder="Contoh:\nBBCA\nTLKM\nASII\nGOTO\nBUKA\n...")
                        if st.button("🎲 Jalankan 9 Ronde Top-5", type="primary", key="btn_9ronde"):
                            GEMINI_API_KEY = st.secrets.get("GEMINI_API_KEY", os.environ.get("GEMINI_API_KEY"))
                            if not GEMINI_API_KEY:
                                st.error("❌ Kunci API GEMINI belum dipasang!")
                            else:
                                saham_bersih = [s.strip().upper() for s in re.split(r'[,\s\n]+', input_acak) if s.strip()]
                                saham_unik = list(dict.fromkeys(saham_bersih))
                                if len(saham_unik) < 5:
                                    st.error("❌ Minimal 5 kode saham valid untuk menggelar 9 ronde.")
                                else:
                                    progress_bar = st.progress(0)
                                    status_teks = st.empty()
                                    hasil_ronde, err = jalankan_9_ronde_acak(df_hasil, saham_unik, GEMINI_API_KEY, progress_bar, status_teks)
                                    if err:
                                        st.error(err)
                                    else:
                                        df_spread = pd.DataFrame({f"RONDE {i}": (hasil_ronde.get(i, []) + ["", "", "", "", ""])[:5] for i in range(1, 10)})
                                        st.markdown("### 📋 Spreadsheet Top-5 per Ronde (Siap Salin)")
                                        st.data_editor(df_spread, use_container_width=True, hide_index=True)
                                        from collections import Counter
                                        freq = Counter()
                                        for i in range(1, 10):
                                            freq.update(hasil_ronde.get(i, []))
                                        if freq:
                                            df_freq = pd.DataFrame([(t, c) for t, c in freq.most_common()], columns=["Ticker", "Muncul (dari 9 Ronde)"])
                                            st.markdown("### 🏆 Rekap Konsistensi (semakin sering muncul = semakin dipercaya AI)")
                                            st.dataframe(df_freq, use_container_width=True, hide_index=True)

                elif "Forensik Bandar" in pilihan_ai:
                    st.subheader("📡 Radar Pencari Model Gemini Aktif (Live Server)")
                    st.markdown("Mesin ini akan bertanya langsung ke server Google AI Studio untuk mencari **semua nama model Gemini yang valid dan mendukung fitur Generate Content** untuk API Key Anda, lalu mengujinya satu per satu.")
                    
                    input_tester = st.text_area("📋 Paste Daftar Saham Uji Coba (Minimal 3 Saham):", placeholder="Contoh:\nVISI\nBBHI\nPANI", height=150, key="input_tester_gemini")
                    
                    if st.button("🚀 Tarik Daftar Server Google & Mulai Uji Coba"):
                        GEMINI_API_KEY = st.secrets.get("GEMINI_API_KEY", os.environ.get("GEMINI_API_KEY"))
                        if not GEMINI_API_KEY:
                            st.error("❌ Kunci API GEMINI belum dipasang di Secrets!")
                        else:
                            saham_bersih = [s.strip().upper() for s in re.split(r'[,\s\n]+', input_tester) if s.strip()]
                            saham_unik = list(dict.fromkeys(saham_bersih))
                            saham_valid = [s for s in saham_unik if s in df_hasil['Ticker'].values]
                            
                            if len(saham_valid) < 2:
                                st.error("❌ Masukkan minimal 2 kode saham yang valid di database hari ini.")
                            else:
                                st.info("🔄 Langkah 1: Meminta katalog model langsung dari server Google AI...")
                                
                                daftar_model_aktif = []
                                try:
                                    genai.configure(api_key=GEMINI_API_KEY)
                                    for m in genai.list_models():
                                        if 'generateContent' in m.supported_generation_methods:
                                            daftar_model_aktif.append(m.name)
                                except Exception as e:
                                    st.error(f"Gagal menarik data dari server Google. Error: {e}")
                                
                                if not daftar_model_aktif:
                                    st.warning("⚠️ Tidak ada model yang ditemukan untuk API Key ini.")
                                else:
                                    st.success(f"✅ Ditemukan {len(daftar_model_aktif)} model Gemini yang online untuk Anda! Memulai pengujian...")
                                    
                                    progress_bar = st.progress(0)
                                    status_text = st.empty()
                                    
                                    payload_text = ""
                                    for ticker in saham_valid:
                                        data_saham = df_hasil[df_hasil['Ticker'] == ticker].iloc[0]
                                        payload_text += f"\n- {ticker}: Harga {data_saham.get('Harga (Rp)', 0)}, Vol {data_saham.get('Volume', 0)}"

                                    prompt_test = f"""
                                    CRITICAL INSTRUCTION: You are an automated data filter. 
                                    Read this data:
                                    {payload_text}
                                    
                                    MISSION: Pick EXACTLY 1 best ticker based on volume.
                                    STRICT RULE: Output ONLY the 4-letter ticker code (e.g., BBCA). DO NOT add any other words, punctuation, explanations, or formatting.
                                    """
                                    
                                    hasil_rekap = []
                                    
                                    for i, nama_model in enumerate(daftar_model_aktif):
                                        model_id_bersih = nama_model.replace("models/", "")
                                        status_text.text(f"⏳ Sedang menguji: {model_id_bersih} ({i+1}/{len(daftar_model_aktif)})")
                                        
                                        try:
                                            model_uji = genai.GenerativeModel(model_id_bersih)
                                            response = model_uji.generate_content(prompt_test)
                                            raw_content = response.text or ""
                                            bersih = raw_content.replace('`', '').replace('.', '').replace('\n', '').strip().upper()
                                            
                                            if bersih in saham_valid:
                                                status = "✅ Lulus & Patuh (Sangat Cocok!)"
                                            else:
                                                status = f"⚠️ Aktif tapi Bawel (Jawab: {raw_content.strip()[:25]}...)"
                                                
                                            hasil_rekap.append({"Nama Model": model_id_bersih, "Status": status})
                                            
                                        except Exception as e:
                                            pesan_error = str(e)
                                            hasil_rekap.append({"Nama Model": model_id_bersih, "Status": f"❌ Gagal: {pesan_error[:30]}..."})
                                        
                                        progress_bar.progress((i + 1) / len(daftar_model_aktif))
                                        time.sleep(2)
                                    
                                    status_text.success("🎉 Pengecekan Server Google Selesai!")
                                    
                                    df_rekap = pd.DataFrame(hasil_rekap)
                                    st.markdown("### 🏆 Hasil Uji Coba Model Gemini (Live Server)")
                                    st.dataframe(df_rekap, use_container_width=True)
                                    
                                    st.info("💡 **TUGAS ANDA:** Salin nama model yang berstatus '✅ Lulus & Patuh', dan kita gunakan nama pasti itu untuk skrip turnamen!")

                elif "Pemburu ARA" in pilihan_ai:
                    st.subheader("🎯 Pemburu ARA — 2 Bagian")
                    st.caption("**Bagian 1** mencetak daftar belanja simulator. **Bagian 2** radar referensi uang asli (tidak menulis apa pun).")

                    # ========== BAGIAN 1: PEMBUAT DAFTAR BELANJA (SIMULATOR) ==========
                    st.markdown("### 🛸 Bagian 1 — Auto-Pilot Pembuat Daftar Belanja")
                    st.caption("Menyeleksi 15 saham terbaik per rumus → AI sidang Top 5 → **menulis kertas belanja** ke simulator (Tab 4).")
                    paksa_sidang_ara = st.checkbox("🔄 Paksa Sidang Ulang (abaikan cache Mode Kilat)", key="paksa_sidang_ara")
                    if st.button("🛸 Jalankan Auto-Pilot (Buat Daftar Belanja)", type="primary", key="autopilot_ara"):
                        GEMINI_API_KEY = st.secrets.get("GEMINI_API_KEY", os.environ.get("GEMINI_API_KEY"))
                        if not GEMINI_API_KEY:
                            st.error("❌ Kunci API GEMINI belum dipasang!")
                        else:
                            daftar_rumus = {1: df_v1, 2: df_v2, 3: df_v3, 4: df_v4, 5: df_v5, 6: df_v6, 7: df_v7, 8: df_v8, 9: df_v9}
                            stempel_data = str(df_hasil["Terakhir Update"].iloc[0]) if "Terakhir Update" in df_hasil.columns else "tanpa_stempel"
                            keranjang_spreadsheet = None
                            if not paksa_sidang_ara and os.path.exists(FILE_CACHE_AUTOPILOT):
                                try:
                                    with open(FILE_CACHE_AUTOPILOT, "r") as f: cache_muat = json.load(f)
                                    if cache_muat.get("stempel_data") == stempel_data and cache_muat.get("versi") == VERSI_SIDANG and cache_muat.get("keranjang"):
                                        ada_isi_cache = any(len([t for t in cache_muat["keranjang"].get(f"RUMUS {i}", []) if t]) > 0 for i in range(1, 10))
                                        if ada_isi_cache:
                                            keranjang_spreadsheet = cache_muat["keranjang"]
                                            st.info("⚡ **Mode Kilat Aktif:** hasil sidang sebelumnya ditampilkan instan dari cache.")
                                except: pass
                            if keranjang_spreadsheet is None:
                                progress_bar = st.progress(0)
                                status_teks = st.empty()
                                keranjang_spreadsheet, err_global, laporan_sidang = jalankan_sidang_autopilot(daftar_rumus, df_hasil, GEMINI_API_KEY, progress_bar, status_teks)
                                if err_global:
                                    st.error(err_global)
                                else:
                                    df_laporan = pd.DataFrame([{
                                        "Rumus": f"RUMUS {i}",
                                        "Status": laporan_sidang[i]["status"],
                                        "Keterangan": laporan_sidang[i]["detail"]
                                    } for i in range(1, 10)])
                                    st.markdown("#### 🧾 Laporan Sidang (Transparan)")
                                    st.dataframe(df_laporan, use_container_width=True, hide_index=True)
                                    ada_isi = any(laporan_sidang[i]["status"] == "✅ Sukses" for i in range(1, 10))
                                    if ada_isi:
                                        try:
                                            with open(FILE_CACHE_AUTOPILOT, "w") as f:
                                                json.dump({"stempel_data": stempel_data, "versi": VERSI_SIDANG, "keranjang": keranjang_spreadsheet}, f, indent=4)
                                        except: pass
                                        muat_keranjang_radar.clear()
                                        # S2b — simpan snapshot untuk Telegram
                                        simpan_snapshot_radar(keranjang_spreadsheet, stempel_data)
                                        status_teks.success("🎉 MISSION ACCOMPLISHED! Daftar belanja baru tercetak & ter-upload ke R2.")
                                        st.balloons()
                                    else:
                                        status_teks.warning("⚠️ Sidang selesai tetapi tidak ada jawara. Baca Laporan Sidang untuk tahu penyebab pastinya.")
                            st.markdown("#### 📋 Tabel Master Portofolio (Siap Salin)")
                            for kunci in keranjang_spreadsheet:
                                keranjang_spreadsheet[kunci] = (keranjang_spreadsheet[kunci] + ["", "", "", "", ""])[:5]
                            df_spreadsheet = pd.DataFrame(keranjang_spreadsheet)
                            st.data_editor(df_spreadsheet, use_container_width=True, hide_index=True)

                    st.markdown("---")

                    # ========== BAGIAN 2: RADAR LIVE (SUMBER AI YANG SAMA) ==========
                    st.markdown("### 📡 Bagian 2 — Radar Live Top-5 (Sumber AI yang Sama)")
                    st.caption("Menampilkan **hasil sidang AI yang sama persis** dengan Daftar Belanja (Bagian 1). Tidak ada AI kedua → hasil dijamin identik & hemat kuota. Refresh ±2 menit hanya memuat ulang hasil.")
                    if AUTOREFRESH_OK:
                        st_autorefresh(interval=2 * 60 * 1000, key="radar_live_autorefresh")
                    _now = datetime.utcnow() + pd.Timedelta(hours=7)
                    _jam = _now.time()
                    live = (_now.weekday() < 5) and (pd.Timestamp("08:45").time() <= _jam <= pd.Timestamp("16:05").time())
                    st.caption("🟢 DATA LIVE (jam bursa)" if live else "📴 Data penutupan terakhir (di luar jam bursa)")

                    stempel_now = str(df_hasil["Terakhir Update"].iloc[0]) if (not df_hasil.empty and "Terakhir Update" in df_hasil.columns) else "tanpa_stempel"

                    auto_sidang_radar = st.checkbox("🤖 Auto-sidang ulang saat data berubah (pakai kuota AI)", key="auto_sidang_radar")
                    keranjang_radar, sumber_radar = muat_keranjang_radar(stempel_now, VERSI_SIDANG)

                    if auto_sidang_radar and sumber_radar != "cache_cocok":
                        GEMINI_API_KEY = st.secrets.get("GEMINI_API_KEY", os.environ.get("GEMINI_API_KEY"))
                        if GEMINI_API_KEY:
                            with st.spinner("Data berubah — sidang AI ulang agar Radar & Daftar Belanja tetap identik..."):
                                daftar_rumus_r = {1: df_v1, 2: df_v2, 3: df_v3, 4: df_v4, 5: df_v5, 6: df_v6, 7: df_v7, 8: df_v8, 9: df_v9}
                                keranjang_radar, err_r, lap_r = jalankan_sidang_autopilot(daftar_rumus_r, df_hasil, GEMINI_API_KEY)
                                if not err_r and keranjang_radar:
                                    try:
                                        with open(FILE_CACHE_AUTOPILOT, "w") as f:
                                            json.dump({"stempel_data": stempel_now, "versi": VERSI_SIDANG, "keranjang": keranjang_radar}, f, indent=4)
                                    except Exception:
                                        pass
                                    muat_keranjang_radar.clear()
                                    # S3 — simpan snapshot untuk Telegram
                                    simpan_snapshot_radar(keranjang_radar, stempel_now)
                                    sumber_radar = "sidang_baru"

                    if keranjang_radar:
                        df_radar = pd.DataFrame({k: (v + ["", "", "", "", ""])[:5] for k, v in keranjang_radar.items()})
                        st.markdown("#### 🏆 Top-5 per Rumus (hasil sidang AI — identik dengan Daftar Belanja)")
                        st.dataframe(df_radar, use_container_width=True, hide_index=True)
                        lbl = {"cache_cocok": "⚡ cache sidang (data belum berubah)",
                               "sinyal": "📄 file sinyal aktif",
                               "sidang_baru": "🤖 sidang AI baru saja dijalankan"}.get(sumber_radar, sumber_radar)
                        st.caption(f"Sumber: {lbl}.")
                    else:
                        st.info("📭 Belum ada hasil sidang AI. Jalankan **Bagian 1** sekali, atau centang Auto-sidang di atas.")
                        df_radar = None
                    if df_radar is not None and st.button("🧠 Mintakan opini AI sekarang (hemat kuota: hanya saat diklik)", key="btn_opini_radar"):
                        prompt_radar = f"""Berikut hasil radar top-5 per rumus screener IHSG saat ini:
{df_radar.to_string(index=False)}
Berikan opini singkat (maks 150 kata) dalam Bahasa Indonesia: rumus mana yang paling layak dieksekusi uang asli sore ini dan mana yang sebaiknya dihindari, beserta alasan teknikal singkat."""
                        with st.spinner("AI menyusun opini..."):
                            jawab_r, mesin_r = panggil_ai_teks(prompt_radar)
                        st.markdown(jawab_r)
                        st.caption(f"⚡ via {mesin_r}")


# =====================================================================
# >>> PART 13 : TAB 4 - PORTOFOLIO BOT (+ KURASI DAFTAR BELANJA) <<<
# =====================================================================
    with tab4:
        @st.cache_data(ttl=300, show_spinner=False)
        def _sedot_porto_r2():
            try:
                import r2_client
                return r2_client.download_database()
            except Exception:
                return False
        _sedot_porto_r2()

        st.markdown("## 🤖 Monitor Bot Simulator")
        
        # >>> MODE CAMPURAN TERKONTROL: TP/SL otomatis, pembelian dan jual sore manual.
        st.info("🎯 **Mode terkontrol:** posisi otomatis dijual jika menyentuh Target_TP/Target_CL, dan sisa posisi di-square-off otomatis mulai jam **15:00**. Beli otomatis jam **15:45** (daftar belanja AI + Telegram). 🛒 BELI & 💸 JUAL tersedia untuk aksi manual di luar jadwal.")
        col_beli, col_jual = st.columns(2)
        with col_beli:
            if st.button("🛒 EKSEKUSI BELI Semua Sinyal!", type="primary", use_container_width=True,
                         help="Beli seluruh kertas belanja yang lolos kurasi (alokasi saldo dinamis per rumus). Tidak ada penjualan."):
                with st.spinner("Bot mengeksekusi pembelian dengan harga terakhir..."):
                    import subprocess
                    import sys
                    try:
                        perintah = (f'exec 200>/tmp/bot_simulator.lock; '
                                    f'flock -w 120 200 || {{ echo "⏳ Bot sedang sibuk (siklus cron lain) — coba lagi sebentar."; exit 42; }}; '
                                    f'exec "{sys.executable}" bot_simulator.py --beli-only')
                        proses_bot = subprocess.run(["bash", "-c", perintah], capture_output=True, text=True)
                        if proses_bot.returncode != 0:
                            st.error("❌ Bot beli gagal dijalankan. Log error:")
                            st.code(proses_bot.stderr, language="bash")
                        else:
                            st.success("✅ Pembelian selesai! Log eksekusi:")
                            st.code(proses_bot.stdout[-2500:], language="bash")
                            st.cache_data.clear()
                            time.sleep(1)
                            st.rerun()
                    except Exception as e:
                        st.error(f"Sistem web gagal memanggil file bot: {e}")
        with col_jual:
            if st.button("💸 JUAL SORE Semua Posisi!", use_container_width=True,
                         help="Menutup semua posisi yang belum tersentuh TP/SL (saham suspend ikut dijual @ harga penutupan terakhir). Tidak ada pembelian."):
                with st.spinner("Bot mengeksekusi penjualan (TP/CL/square-off)..."):
                    import subprocess
                    import sys
                    try:
                        perintah = (f'exec 200>/tmp/bot_simulator.lock; '
                                    f'flock -w 120 200 || {{ echo "⏳ Bot sedang sibuk (siklus cron lain) — coba lagi sebentar."; exit 42; }}; '
                                    f'exec "{sys.executable}" bot_simulator.py --jual-only')
                        proses_bot = subprocess.run(["bash", "-c", perintah], capture_output=True, text=True)
                        if proses_bot.returncode != 0:
                            st.error("❌ Bot jual gagal dijalankan. Log error:")
                            st.code(proses_bot.stderr, language="bash")
                        else:
                            st.success("✅ Jual sore selesai! Log eksekusi:")
                            st.code(proses_bot.stdout[-2500:], language="bash")
                            st.cache_data.clear()
                            time.sleep(1)
                            st.rerun()
                    except Exception as e:
                        st.error(f"Sistem web gagal memanggil file bot: {e}")

        st.markdown("---")
        st.markdown("### 🔄 Reset Semua Arena Portfolio")
        st.warning("Reset akan mengarsipkan lalu mengosongkan seluruh posisi, histori transaksi, dan sinyal 9 rumus. Setiap arena kembali memiliki saldo awal Rp100.000.000. Tindakan ini tidak dapat dibatalkan dari web.")
        if st.session_state.get("konfirmasi_reset_porto"):
            st.error("Konfirmasi terakhir: seluruh data aktif Tab Portfolio akan dikosongkan dan kondisi kosong dikirim ke R2.")
            reset_ya, reset_batal = st.columns(2)
            with reset_ya:
                if st.button("✅ YA, RESET KE Rp100 JUTA", type="primary", use_container_width=True, key="reset_porto_ya"):
                    import subprocess
                    import sys
                    try:
                        perintah_reset = (f'exec 200>/tmp/bot_simulator.lock; '
                                          f'flock -w 120 200 || {{ echo "⏳ Proses lain sedang memakai data porto — coba lagi sebentar."; exit 42; }}; '
                                          f'exec "{sys.executable}" reset_porto.py --yes')
                        hasil_reset = subprocess.run(
                            ["bash", "-c", perintah_reset], capture_output=True, text=True, timeout=120
                        )
                        if hasil_reset.returncode != 0:
                            st.error("❌ Reset gagal.")
                            st.code(hasil_reset.stderr or hasil_reset.stdout, language="bash")
                        else:
                            st.session_state["konfirmasi_reset_porto"] = False
                            st.success("✅ Selesai: 9 arena kembali kosong dengan saldo Rp100.000.000 per arena.")
                            st.code(hasil_reset.stdout[-2500:], language="bash")
                            st.cache_data.clear()
                            time.sleep(1)
                            st.rerun()
                    except Exception as e:
                        st.error(f"Sistem web gagal menjalankan reset: {e}")
            with reset_batal:
                if st.button("↩️ Batal Reset", use_container_width=True, key="reset_porto_batal"):
                    st.session_state["konfirmasi_reset_porto"] = False
                    st.rerun()
        elif st.button("🔄 Reset Portfolio ke Kondisi Awal", use_container_width=True, key="reset_porto_mulai"):
            st.session_state["konfirmasi_reset_porto"] = True
            st.rerun()
        
        col_backup, col_restore = st.columns(2)
        with col_backup:
            if st.button("💾 Backup Portofolio ke R2", use_container_width=True):
                with st.spinner("Mengunggah seluruh Database ke Cloudflare R2..."):
                    import r2_client
                    ok = r2_client.upload_database()
                if ok:
                    st.success("✅ Portofolio, histori & sinyal AMAN di R2 (tidak akan hilang meski reboot)!")
                else:
                    st.error("❌ Gagal backup ke R2.")
        with col_restore:
            if st.button("⬇️ Tarik Portofolio dari R2", use_container_width=True):
                with st.spinner("Menarik data portofolio terbaru dari R2..."):
                    import r2_client
                    ok = r2_client.download_database()
                if ok:
                    st.success("✅ Data portofolio terbaru berhasil ditarik!")
                    st.cache_data.clear()
                    time.sleep(1)
                    st.rerun()
                else:
                    st.error("❌ Gagal menarik dari R2.")
        
        # >>> BARU: KURASI DAFTAR BELANJA — sapu bersih 9 rumus (lokal + R2)
        st.markdown("---")
        st.markdown("### 🗑️ Kurasi Daftar Belanja")
        st.caption("Buang kertas belanja yang tidak ingin Anda beli — terhapus di web DAN di R2, sehingga cron laptop & tombol Eksekusi tidak akan menyentuhnya. Posisi yang sudah dibeli TIDAK tersentuh.")
        if st.session_state.get("konfirmasi_sapu_sinyal"):
            st.warning("️ Seluruh daftar belanja di 9 arena akan dihapus (lokal & R2). Lanjutkan?")
            col_ya, col_batal = st.columns(2)
            with col_ya:
                if st.button("✅ YA, SAPU BERSIH SEMUA", type="primary", key="sapu_ya"):
                    terhapus = 0
                    for i in range(1, 10):
                        for pref in ("sinyal_ai_rumus_", "sinyal_top3_rumus_"):
                            f_local = f"Database/{pref}{i}.csv"
                            if os.path.exists(f_local):
                                try:
                                    os.remove(f_local); terhapus += 1
                                except Exception: pass
                            try:
                                r2_client.hapus_objek(f"Database/{pref}{i}.csv")
                            except Exception: pass
                    st.session_state["konfirmasi_sapu_sinyal"] = False
                    st.success(f"🧹 Selesai: {terhapus} file lokal dibuang + seluruh objek sinyal di R2 dihapus. Daftar belanja kini kosong.")
                    st.cache_data.clear()
                    time.sleep(1)
                    st.rerun()
            with col_batal:
                if st.button("↩️ Batal", key="sapu_batal"):
                    st.session_state["konfirmasi_sapu_sinyal"] = False
                    st.rerun()
        else:
            if st.button("🗑️ Kosongkan Semua Daftar Belanja (9 Rumus)", use_container_width=True,
                         help="Hapus kertas belanja yang tidak ingin Anda beli — lokal & R2 sekaligus"):
                st.session_state["konfirmasi_sapu_sinyal"] = True
                st.rerun()
        
        st.markdown("---")
        
        st.markdown("## 📊 Dashboard Performa AI (Live)")
        
        pilihan_arena = st.selectbox("📂 Pilih Arena untuk diinspeksi:", [f"Rumus {i}" for i in range(1, 10)])
        nomor_rumus = pilihan_arena.split(" ")[1]

        FILE_SINYAL = f"Database/sinyal_ai_rumus_{nomor_rumus}.csv"
        file_porto = f"Database/portofolio_aktif_rumus_{nomor_rumus}.csv"
        file_hist = f"Database/histori_transaksi_rumus_{nomor_rumus}.csv"

        MODAL_AWAL = 100000000.0 
        
        df_porto = muat_portofolio_arena(nomor_rumus)
        df_hist = muat_histori_arena(nomor_rumus)

        total_profit_rp = df_hist['Total_Return_Rp'].sum() if not df_hist.empty and 'Total_Return_Rp' in df_hist.columns else 0
        modal_terpakai = df_porto['Total_Modal'].sum() if not df_porto.empty and 'Total_Modal' in df_porto.columns else 0
        
        saldo_saat_ini = MODAL_AWAL + total_profit_rp - modal_terpakai
        total_aset = saldo_saat_ini + modal_terpakai
        
        total_trade = len(df_hist)
        win_trade = loss_trade = be_trade = 0
        winrate = 0.0
        profit_factor = 0.0
        avg_return = 0.0
        if total_trade > 0 and 'Return_%' in df_hist.columns:
            win_trade = int((df_hist['Return_%'] > 0).sum())
            loss_trade = int((df_hist['Return_%'] < 0).sum())
            be_trade = total_trade - win_trade - loss_trade
            winrate = (win_trade / total_trade) * 100
            gross_profit = df_hist.loc[df_hist['Total_Return_Rp'] > 0, 'Total_Return_Rp'].sum()
            gross_loss = abs(df_hist.loc[df_hist['Total_Return_Rp'] < 0, 'Total_Return_Rp'].sum())
            profit_factor = (gross_profit / gross_loss) if gross_loss > 0 else float('inf')
            avg_return = df_hist['Return_%'].mean()

        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric(label="💰 Total Aset (Kas + Saham)", value=f"Rp {total_aset:,.0f}".replace(",", "."))
        with col2:
            st.metric(label="💵 Dana Kas Tersedia", value=f"Rp {saldo_saat_ini:,.0f}".replace(",", "."))
        with col3:
            tanda = "+" if total_profit_rp >= 0 else "-"
            st.metric(label="📈 Realized Profit/Loss",
                      value=f"Rp {total_profit_rp:,.0f}".replace(",", "."),
                      delta=f"{tanda} Rp {abs(total_profit_rp):,.0f}".replace(",", "."),
                      delta_color="normal")
        with col4:
            st.metric(label="🎯 Winrate AI", value=f"{winrate:.1f}%",
                      delta=f"✅ {win_trade} Win | ❌ {loss_trade} Loss | ➖ {be_trade} BE",
                      delta_color="off")

        m1, m2 = st.columns(2)
        with m1:
            pf_txt = "∞" if profit_factor == float('inf') else f"{profit_factor:.2f}"
            st.metric(label="⚖️ Profit Factor (ideal > 1.5)", value=pf_txt)
        with m2:
            st.metric(label="📊 Rata-rata Return/Trade", value=f"{avg_return:.2f}%")

        st.markdown("---")
        
        sub1, sub2, sub3 = st.tabs(["📝 Sinyal Antrean", "🟢 Lapis 1: Portofolio Aktif", "📚 Lapis 2: Histori Transaksi"])
        
        with sub1:
            if os.path.exists(FILE_SINYAL):
                df_sinyal = muat_sinyal_arena(nomor_rumus)
                st.success("🔥 Sinyal AI (Kertas Belanja) diterima! Tunggu Anda menekan tombol 🛒 **EKSEKUSI BELI** di atas — pembelian tetap manual.")
                st.dataframe(df_sinyal, use_container_width=True, hide_index=True)
            else:
                st.info(f"KOSONG. Belum ada sinyal masuk untuk {pilihan_arena}, atau bot sudah membelinya dan membakar kertas belanja.")
        
        with sub2:
            if not df_porto.empty:
                df_porto_tampil = df_porto.copy()
                df_porto_tampil['Harga_Beli'] = df_porto_tampil['Harga_Beli'].apply(lambda x: f"Rp {x:,.0f}".replace(",", "."))
                df_porto_tampil['Target_TP'] = df_porto_tampil['Target_TP'].apply(lambda x: f"Rp {x:,.0f}".replace(",", "."))
                df_porto_tampil['Target_CL'] = df_porto_tampil['Target_CL'].apply(lambda x: f"Rp {x:,.0f}".replace(",", "."))
                df_porto_tampil['Total_Modal'] = df_porto_tampil['Total_Modal'].apply(lambda x: f"Rp {x:,.0f}".replace(",", "."))
                st.dataframe(df_porto_tampil, use_container_width=True, hide_index=True)
            else:
                st.info("📦 Gudang kosong. Belum ada saham yang dibeli atau semua sudah terjual (Masuk ke Lapis 2).")
        
        with sub3:
            if not df_hist.empty:
                def warnai_profit(val):
                    if isinstance(val, (int, float)):
                        color = '#166534' if val > 0 else '#991b1b' if val < 0 else ''
                        return f'background-color: {color}'
                    return ''
                    
                if 'Tanggal_Jual' in df_hist.columns:
                    df_hist_tampil = df_hist.sort_values(by='Tanggal_Jual', ascending=False).reset_index(drop=True)
                else:
                    df_hist_tampil = df_hist.copy()
                    
                styler = df_hist_tampil.style
                kolom_warna = [c for c in ['Total_Return_Rp', 'Return_%'] if c in df_hist_tampil.columns]
                if kolom_warna:
                    if hasattr(styler, "map"):
                        styler = styler.map(warnai_profit, subset=kolom_warna)
                    else:
                        styler = styler.applymap(warnai_profit, subset=kolom_warna)
                
                fmt = {}
                for c, f in [('Harga_Beli', "Rp {:,.0f}"), ('Harga_Jual', "Rp {:,.0f}"),
                             ('Total_Return_Rp', "Rp {:,.0f}"), ('Return_%', "{:.2f}%")]:
                    if c in df_hist_tampil.columns:
                        fmt[c] = f
                
                st.dataframe(styler.format(fmt), use_container_width=True, hide_index=True)
            else:
                st.info(f"📭 Belum ada riwayat penjualan saham untuk {pilihan_arena}.")

        # ============================================================
        # 🥇 PORTO TOP 3 (SHADOW) — portofolio virtual, tanpa uang riil
        # ============================================================
        st.markdown("---")
        st.markdown(f"### 🥇 PORTO TOP 3 SAHAM — {pilihan_arena} (SHADOW, virtual)")
        st.caption("Re-filter AI: 3 terbaik dari Top 5. Simulasi murni dengan modal virtual Rp100 Juta — tanpa dana riil.")

        f_shadow_porto = f"Database/shadow_top3_rumus_{nomor_rumus}.csv"
        f_shadow_hist = f"Database/shadow_top3_history_rumus_{nomor_rumus}.csv"
        try:
            df_shadow_porto = pd.read_csv(f_shadow_porto) if os.path.exists(f_shadow_porto) else pd.DataFrame()
            df_shadow_hist = pd.read_csv(f_shadow_hist) if os.path.exists(f_shadow_hist) else pd.DataFrame()
        except Exception:
            df_shadow_porto, df_shadow_hist = pd.DataFrame(), pd.DataFrame()

        shadow_profit_rp = df_shadow_hist['Total_Return_Rp'].sum() if (not df_shadow_hist.empty and 'Total_Return_Rp' in df_shadow_hist.columns) else 0
        shadow_modal_terpakai = df_shadow_porto['Total_Modal'].sum() if (not df_shadow_porto.empty and 'Total_Modal' in df_shadow_porto.columns) else 0
        shadow_saldo = MODAL_AWAL + shadow_profit_rp - shadow_modal_terpakai
        shadow_aset = shadow_saldo + shadow_modal_terpakai
        shadow_trades = len(df_shadow_hist)
        shadow_win = int((df_shadow_hist['Return_%'] > 0).sum()) if shadow_trades else 0

        sc1, sc2, sc3, sc4 = st.columns(4)
        with sc1:
            st.metric(label="🥇 Aset Shadow (Kas + Saham)", value=f"Rp {shadow_aset:,.0f}".replace(",", "."))
        with sc2:
            st.metric(label="💵 Kas Virtual", value=f"Rp {shadow_saldo:,.0f}".replace(",", "."))
        with sc3:
            tanda_s = "+" if shadow_profit_rp >= 0 else "-"
            st.metric(label="📈 Shadow Realized P/L",
                      value=f"Rp {shadow_profit_rp:,.0f}".replace(",", "."),
                      delta=f"{tanda_s} Rp {abs(shadow_profit_rp):,.0f}".replace(",", "."),
                      delta_color="normal")
        with sc4:
            st.metric(label="🎯 Shadow Winrate", value=f"{(shadow_win / shadow_trades * 100) if shadow_trades else 0:.1f}%",
                      delta=f"{shadow_trades} trade", delta_color="off")

        # Perbandingan Top 5 (riil) vs Top 3 (shadow)
        pl5_pct = total_profit_rp / MODAL_AWAL * 100
        pl3_pct = shadow_profit_rp / MODAL_AWAL * 100
        pemenang = "🥇 TOP 3 unggul" if pl3_pct > pl5_pct else ("💼 TOP 5 unggul" if pl5_pct > pl3_pct else "⚖️ Imbang")
        b5, b3, bw = st.columns(3)
        with b5:
            st.metric(label="💼 Profit Top 5 (Riil)", value=f"{pl5_pct:+.2f}%", delta=f"Rp {total_profit_rp:,.0f}".replace(",", "."))
        with b3:
            st.metric(label="🥇 Profit Top 3 (Shadow)", value=f"{pl3_pct:+.2f}%", delta=f"Rp {shadow_profit_rp:,.0f}".replace(",", "."))
        with bw:
            st.metric(label="⚔️ Status A/B Test", value=pemenang, delta=f"selisih {abs(pl3_pct - pl5_pct):.2f}%", delta_color="off")

        sub_s1, sub_s2 = st.tabs(["🟢 Posisi Shadow Aktif", "📚 Histori Shadow"])
        with sub_s1:
            if not df_shadow_porto.empty:
                st.dataframe(df_shadow_porto, use_container_width=True, hide_index=True)
            else:
                st.info("📦 Belum ada posisi shadow. Beli virtual pertama terjadi jam 15:45 setelah sidang AI.")
        with sub_s2:
            if not df_shadow_hist.empty:
                df_sh = df_shadow_hist.sort_values(by='Tanggal_Jual', ascending=False).reset_index(drop=True) if 'Tanggal_Jual' in df_shadow_hist.columns else df_shadow_hist
                st.dataframe(df_sh, use_container_width=True, hide_index=True)
            else:
                st.info("📭 Belum ada histori shadow (muncul setelah posisi virtual terjual via TP/CL/square-off).")

# =====================================================================
# >>> PART 14 : TAB 5 - RIWAYAT TRANSAKSI (9 RUMUS) + TAB 6 - DETEKTIF LEDAKAN <<<
# =====================================================================
    with tab5:
        st.markdown("## 📚 Riwayat Transaksi — Rekap 9 Rumus")
        st.caption("Seluruh histori jual (TP / CL / square-off / suspend) dari 9 arena digabung, dirangkum per rumus, per saham, dan per status. Data hanya dibaca dari Database/histori_transaksi_rumus_N.csv.")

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

        df_riwayat = _muat_semua_histori()

        if df_riwayat.empty:
            st.info("📭 Belum ada histori transaksi di 9 arena. Riwayat muncul setelah ada posisi yang terjual (TP/CL/jual sore).")
        else:
            for kolom in ["Total_Return_Rp", "Return_%"]:
                df_riwayat[kolom] = pd.to_numeric(df_riwayat[kolom], errors="coerce")
            df_riwayat["Status Inti"] = df_riwayat["Status"].astype(str).str.extract(r'([A-Z_]+)')[0].fillna("LAIN")
            df_riwayat["Hasil"] = df_riwayat["Return_%"].apply(
                lambda x: "🟢 WIN" if x > 0 else ("🔴 LOSS" if x < 0 else "⚪ BE"))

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
            k1.metric("💰 Total P/L Semua Arena",
                      f"Rp {total_rp:,.0f}".replace(",", "."),
                      delta=f"{'+' if total_rp >= 0 else ''}{total_rp / 9e8 * 100:.2f}% dari modal 900jt",
                      delta_color="normal" if total_rp >= 0 else "inverse")
            k2.metric("🎯 Winrate", f"{winrate:.1f}%", delta=f"{n_win}W / {n_loss}L / {n_be}BE", delta_color="off")
            k3.metric("⚖️ Profit Factor", "∞" if pf == float("inf") else f"{pf:.2f}")
            k4.metric("🏆 Trade Terbaik", f"{best['Return_%']:+.2f}%", delta=f"{best['Ticker']} (R{int(str(best['Rumus'])[1:])})" if best is not None else "-")
            k5.metric("💀 Trade Terburuk", f"{worst['Return_%']:+.2f}%", delta=f"{worst['Ticker']} (R{int(str(worst['Rumus'])[1:])})" if worst is not None else "-")

            sub_arena, sub_semua, sub_peringkat, sub_status = st.tabs(
                ["🏟️ Semua Arena (Lapis 2)", "📋 Semua Transaksi", "🏅 Leaderboard Rumus", "🧾 Breakdown Status"])

            with sub_arena:
                # 9 rumus ditampilkan berjejer vertikal — tanpa dropdown
                def _warnai2(v):
                    if isinstance(v, (int, float)) and not pd.isna(v):
                        return "color:#22c55e;font-weight:600" if v > 0 else ("color:#ef4444;font-weight:600" if v < 0 else "")
                    return ""
                for i in range(1, 10):
                    df_a = df_riwayat[df_riwayat["Rumus"] == f"R{i}"].copy()
                    rp_a = df_a["Total_Return_Rp"].sum()
                    w_a = int((df_a["Return_%"] > 0).sum())
                    l_a = int((df_a["Return_%"] < 0).sum())
                    n_a = len(df_a)
                    warna_pl = "#22c55e" if rp_a > 0 else ("#ef4444" if rp_a < 0 else "#94a3b8")
                    ikon = "🟢" if rp_a > 0 else ("🔴" if rp_a < 0 else "⚪")
                    st.markdown(
                        f"""<div style="display:flex;justify-content:space-between;align-items:center;background:#1e293b;
                        border:1px solid #334155;border-left:5px solid {warna_pl};border-radius:8px;padding:9px 14px;margin:10px 0 4px;">
                        <span style="font-weight:800;color:#f8fafc;font-size:1rem">🏛️ ARENA {i} — Lapis 2: Histori Transaksi</span>
                        <span style="color:{warna_pl};font-weight:700">{ikon} Rp {rp_a:,.0f} &nbsp;|&nbsp; {n_a} trade &nbsp;|&nbsp; {w_a}W/{l_a}L</span>
                        </div>""",
                        unsafe_allow_html=True)
                    if df_a.empty:
                        st.info(f"Belum ada transaksi untuk Arena {i}.")
                        continue
                    hist_a = muat_histori_arena(i)
                    if not hist_a.empty and "Tanggal_Jual" in hist_a.columns:
                        hist_a = hist_a.sort_values("Tanggal_Jual", ascending=False)
                    sty = hist_a.style
                    kol_w = [c for c in ["Total_Return_Rp", "Return_%"] if c in hist_a.columns]
                    if kol_w:
                        sty = sty.map(_warnai2, subset=kol_w) if hasattr(sty, "map") else sty.applymap(_warnai2, subset=kol_w)
                    fmt = {c: "Rp {:,.0f}" for c in ["Harga_Beli", "Harga_Jual", "Total_Return_Rp"] if c in hist_a.columns}
                    if "Return_%" in hist_a.columns: fmt["Return_%"] = "{:+.2f}%"
                    st.dataframe(sty.format(fmt) if fmt else sty, use_container_width=True, hide_index=True)

            with sub_semua:
                c1, c2, c3, c4 = st.columns(4)
                with c1:
                    f_status = st.multiselect("Status:", sorted(df_riwayat["Status Inti"].unique()), key="rw_status")
                with c2:
                    f_rumus = st.multiselect("Rumus:", [f"R{i}" for i in range(1, 10)], key="rw_rumus")
                with c3:
                    f_hasil = st.multiselect("Hasil:", ["🟢 WIN", "🔴 LOSS", "⚪ BE"], key="rw_hasil")
                with c4:
                    f_ticker = st.text_input("Cari Ticker:", key="rw_ticker").upper().strip()
                df_s = df_riwayat.copy()
                if f_status: df_s = df_s[df_s["Status Inti"].isin(f_status)]
                if f_rumus: df_s = df_s[df_s["Rumus"].isin(f_rumus)]
                if f_hasil: df_s = df_s[df_s["Hasil"].isin(f_hasil)]
                if f_ticker: df_s = df_s[df_s["Ticker"].astype(str).str.contains(f_ticker, na=False)]
                st.caption(f"Menampilkan {len(df_s)} dari {len(df_riwayat)} transaksi.")
                df_tampil = df_s.sort_values("Tanggal_Jual", ascending=False).drop(columns=["Status Inti"], errors="ignore")
                fmt2 = {c: "Rp {:,.0f}" for c in ["Harga_Beli", "Harga_Jual", "Total_Return_Rp"] if c in df_tampil.columns}
                if "Return_%" in df_tampil.columns: fmt2["Return_%"] = "{:+.2f}%"
                st.dataframe(df_tampil.style.format(fmt2) if fmt2 else df_tampil, use_container_width=True, hide_index=True)
                if not df_s.empty:
                    st.download_button("📥 Download CSV", df_s.to_csv(index=False).encode(),
                                       file_name=f"riwayat_transaksi_{datetime.now().strftime('%Y%m%d_%H%M')}.csv", mime="text/csv")

            with sub_peringkat:
                g_r = df_riwayat.groupby("Rumus").agg(
                    Trade=("Ticker", "count"),
                    Win=("Return_%", lambda x: int((x > 0).sum())),
                    Loss=("Return_%", lambda x: int((x < 0).sum())),
                    Total_PL=("Total_Return_Rp", "sum"),
                    Rata_Return=("Return_%", "mean"),
                    Equity=("Total_Return_Rp", lambda x: 1e8 + x.sum()),
                ).reset_index()
                g_r["Winrate_%"] = (g_r["Win"] / g_r["Trade"] * 100).round(1)
                g_r = g_r.sort_values("Total_PL", ascending=False)
                g_r["Total_PL"] = g_r["Total_PL"].map(lambda v: f"Rp {v:,.0f}".replace(",", "."))
                g_r["Equity"] = g_r["Equity"].map(lambda v: f"Rp {v:,.0f}".replace(",", "."))
                g_r["Rata_Return"] = g_r["Rata_Return"].map(lambda v: f"{v:+.2f}%")
                st.dataframe(g_r, use_container_width=True, hide_index=True)
                st.caption("Diurutkan dari P/L terbesar. Equity = modal awal Rp100jt + P/L terealisasi arena tsb.")

                chart_pl = df_riwayat.groupby("Rumus")["Total_Return_Rp"].sum()
                st.bar_chart(chart_pl)

            with sub_status:
                g_s = df_riwayat.groupby("Status Inti").agg(
                    Jumlah=("Ticker", "count"),
                    Total_PL=("Total_Return_Rp", "sum"),
                    Rata_Return=("Return_%", "mean"),
                ).reset_index().sort_values("Jumlah", ascending=False)
                g_s["Total_PL"] = g_s["Total_PL"].map(lambda v: f"Rp {v:,.0f}".replace(",", "."))
                g_s["Rata_Return"] = g_s["Rata_Return"].map(lambda v: f"{v:+.2f}%")
                st.dataframe(g_s, use_container_width=True, hide_index=True)
                st.caption("Statistik per jenis exit: TP, CL, square-off, suspend, dll.")

        st.markdown("---")

    with tab6:
        st.markdown("## 🕵️ Detektif Ledakan & Ruang Obrolan AI")
        st.caption("Angka dihitung LOKAL dari arsip intraday R2 (snapshot 5-menitan) + Buku Besar Harian (50 hari, gzip ±1MB). AI gratis hanya menyusun narasi — tidak berhitung.")
        st.caption("🔒 **Pagar keamanan:** Tab ini hanya MEMBACA & MENGANALISIS — tidak pernah membeli, menjual, atau mengubah portofolio/sinyal Anda.")

        # ==========================================
        # ALPHA SCAN PRO — 8 FITUR CANGGIH
        # ==========================================
        import sys as _sys
        _sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        try:
            from services import alpha_features as af
            ALPHA_OK = True
        except Exception:
            ALPHA_OK = False
        if ALPHA_OK:
            with st.expander("🚀 AlphaScan Pro — Analisis Canggih", expanded=False):
                sub1, sub2 = st.tabs(["📊 Pasar", "🎯 Risiko & Performa"])

                # ---- SUB TAB: PASAR ----
                with sub1:
                    # 1. MARKET BREADTH
                    mb = af.market_breadth(df_hasil)
                    if mb:
                        c1, c2, c3, c4 = st.columns(4)
                        c1.metric("🟢 Advance", mb["advance"])
                        c2.metric("🔴 Decline", mb["decline"])
                        c3.metric("📈 A/D Line", mb["ad_line"])
                        c4.metric("🧭 Status", mb["status"])
                        st.caption(f"A/D Ratio (Adv/Dec): {mb['ratio']}")
                    st.markdown("---")
                    # 2. SECTOR ROTATION
                    sr = af.sector_rotation(df_hasil)
                    if sr:
                        st.markdown("#### 🌐 Arus Dana per Kategori")
                        for kat, pct in sr:
                            bar = "█" * int(pct/3)
                            st.markdown(f"`{kat}` **{pct}%** {bar}")
                        st.markdown("---")
                    # 3. PRE-MARKET GAP SCANNER
                    gs = af.premarket_gap_scanner(df_hasil, 2.0)
                    if gs:
                        gc1, gc2 = st.columns(2)
                        with gc1:
                            st.markdown("##### ⬆️ Gap Up >2%")
                            if not gs["gap_up"].empty: st.dataframe(gs["gap_up"], hide_index=True, use_container_width=True)
                            else: st.info("Tidak ada")
                        with gc2:
                            st.markdown("##### ⬇️ Gap Down >2%")
                            if not gs["gap_down"].empty: st.dataframe(gs["gap_down"], hide_index=True, use_container_width=True)
                            else: st.info("Tidak ada")

                # ---- SUB TAB: RISIKO & PERFORMA ----
                with sub2:
                    # 4. POSITION SIZING CALCULATOR
                    st.markdown("#### 🧮 Position Sizing Calculator")
                    ps_c1, ps_c2, ps_c3, ps_c4 = st.columns(4)
                    modal_ps = ps_c1.number_input("Modal (Rp)", value=100000000, step=10000000, key="ps_modal")
                    risk_ps = ps_c2.number_input("Risk %", value=2.0, step=0.5, key="ps_risk")
                    entry_ps = ps_c3.number_input("Entry Price", value=1000.0, step=50.0, key="ps_entry")
                    atr_ps = ps_c4.number_input("ATR", value=50.0, step=10.0, key="ps_atr")
                    hasil_ps = af.position_sizing(modal_ps, risk_ps, entry_ps, atr_ps)
                    if hasil_ps:
                        st.success(f"Lot optimal: **{hasil_ps['lot']}** | SL: Rp {hasil_ps['sl']:,.0f} | TP: Rp {hasil_ps['tp_atr15']:,.0f} | Modal keluar Rp Rp {hasil_ps['modal_keluar']:,.0f}")

                    st.markdown("---")
                    # 5. STRATEGY LEADERBOARD
                    st.markdown("#### 🏆 Leaderboard Rumus BSJP")
                    lb = af.strategy_leaderboard()
                    if lb is not None:
                        st.dataframe(lb, use_container_width=True, hide_index=True)
                    else:
                        st.info("Belum ada data histori transaksi.")

                    st.markdown("---")
                    # 6. DRAWDOWN ANALYSIS
                    st.markdown("#### 📉 Drawdown Analysis")
                    rd_c1, rd_c2 = st.columns([1, 3])
                    with rd_c1:
                        rumus_dd = st.selectbox("Pilih Rumus", [f"R{i}" for i in range(1, 10)], key="dd_rumus")
                    rumus_id = int(rumus_dd[1])
                    dd = af.drawdown_analysis(rumus_id)
                    if dd:
                        st.warning(f"Max Drawdown: **{dd['max_drawdown_pct']}%** | Equity sekarang: Rp {dd['equity_now']:,.0f} | Peak: Rp {dd['peak']:,.0f}")
                    else:
                        st.info(f"Belum ada histori untuk {rumus_dd}.")

        st.markdown("---")

        HARI_INI = (datetime.utcnow() + pd.Timedelta(hours=7)).strftime("%Y-%m-%d")
        lb = muat_buku_besar()
        tgl_opsi = sorted(lb["Tanggal"].astype(str).unique(), reverse=True) if not lb.empty else []
        arsip_hari_ini = muat_arsip_harian(HARI_INI)
        if not arsip_hari_ini.empty and HARI_INI not in tgl_opsi:
            tgl_opsi = [HARI_INI] + tgl_opsi

        def _set_otopsi(t, tgl):
            st.session_state["otopsi_ticker"] = t
            st.session_state["otopsi_tanggal"] = tgl

        # ---------- Mesin hitung lokal ----------
        def anomali_intraday(df_day, ticker):
            g = df_day[df_day["Ticker"] == ticker].copy()
            if g.empty: return [], None
            cw = next((c for c in ["Waktu Update", "Terakhir Update"] if c in g.columns), g.columns[0])
            g["_jam"] = g[cw].astype(str).str.split(" ").str[-1].str[:5]
            g = g.sort_values("_jam")
            h = pd.to_numeric(g["Harga (Rp)"], errors="coerce")
            v = pd.to_numeric(g["Volume"], errors="coerce")
            c = pd.to_numeric(g["Change (%)"], errors="coerce")
            swing = (h.max() - h.min()) / h.min() * 100 if h.min() else 0.0
            ringkas = {"Open": h.iloc[0], "High": h.max(), "Low": h.min(), "Close": h.iloc[-1],
                       "Swing_%": round(swing, 2), "Puncak_Change_%": round(c.max(), 2) if not c.isna().all() else 0.0,
                       "Slot": len(g)}
            ciri = []
            dv = v.diff().fillna(0)
            if len(dv) > 9:
                rata = dv.iloc[1:-6].mean()
                akhir = dv.tail(6).sum()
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
                    if jump >= 1.5: ciri.append(f"⏰ Closing jump: {jump:+.1f}% setelah 15:00")
            if not c.isna().all() and abs(c.iloc[0]) >= 2:
                ciri.append(f"🚪 Gap open: {c.iloc[0]:+.1f}% di snapshot pertama")
            if "Posisi VWAP" in g.columns:
                rk = (g["Posisi VWAP"].astype(str) == "Di Atas VWAP (Kuat)").mean()
                if rk >= 0.7: ciri.append(f"🛡️ Ditahan di atas VWAP {rk * 100:.0f}% waktu perdagangan")
            return ciri, ringkas

        def kenapa_lolos(r):
            get = lambda k: str(r.get(k, ""))
            vk = get("Posisi VWAP") == "Di Atas VWAP (Kuat)"
            vo = get("Posisi VWAP") != "Di Bawah VWAP (Lemah)"
            ap = get("Kekuatan A/D") == "Akumulasi Pro (Smart Money)"
            _ch = pd.to_numeric(r.get("Change (%)", 0), errors="coerce")
            _ch = 0.0 if pd.isna(_ch) else float(_ch)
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
            if lb.empty: return None
            g = lb[lb["Ticker"] == ticker].sort_values("Tanggal").tail(50).copy()
            if g.empty: return None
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
            
            error_log = []
            
            # 1. Coba Gemini (Langsung tembak model flash, skip list_models agar tidak kena rate limit)
            try:
                GK = st.secrets.get("GEMINI_API_KEY", os.environ.get("GEMINI_API_KEY"))
                if GK:
                    genai.configure(api_key=GK)
                    for model_nama in (radar_model_gemini_cepat(GK) or ["gemini-flash-latest", "gemini-flash-lite-latest"]):
                        try:
                            r = genai.GenerativeModel(model_nama).generate_content(prompt)
                            if r.text: return r.text, f"Gemini ({model_nama})"
                        except Exception:
                            continue
                    error_log.append("Gemini: Semua model flash/pro limit atau gagal.")
                else:
                    error_log.append("Gemini: API Key tidak ada di secrets.")
            except Exception as e:
                error_log.append(f"Gemini error: {str(e)[:80]}")

            # 2. Coba OpenRouter
            try:
                OK_ = st.secrets.get("OPENROUTER_API_KEY", os.environ.get("OPENROUTER_API_KEY"))
                if OK_:
                    client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=OK_)
                    cp = client.chat.completions.create(
                        model="openrouter/free", 
                        messages=[{"role": "user", "content": prompt}], 
                        temperature=0.4, 
                        max_tokens=1500
                    )
                    isi = cp.choices[0].message.content
                    if isi: return isi, "OpenRouter"
                    else: error_log.append("OpenRouter: Respons kosong dari server.")
                else:
                    error_log.append("OpenRouter: API Key tidak ada di secrets.")
            except Exception as e:
                error_log.append(f"OpenRouter error: {str(e)[:80]}")

            return f"❌ Kedua mesin AI gagal. Detail: {' | '.join(error_log)}", "error"

        def simpan_kasus(entry):
            try:
                import r2_client
                tmp = os.path.join(tempfile.gettempdir(), "kasus_web.json")
                data = []
                if r2_client.download_arsip("Buku_Besar/kasus_ledakan.json", tmp):
                    try: data = json.load(open(tmp))
                    except Exception: data = []
                data.append(entry); data = data[-200:]
                json.dump(data, open(tmp, "w"), indent=2)
                r2_client.upload_arsip(tmp, "Buku_Besar/kasus_ledakan.json")
            except Exception: pass

        # ---------- Panel kontrol ----------
        if not tgl_opsi:
            st.info("📖 Buku Besar belum ada. Jalankan sekali di laptop: `./.venv/bin/python bangun_buku_besar.py --backfill`")
        c1, c2 = st.columns([1, 1])
        with c1:
            ticker_inp = st.text_input("Kode saham:", placeholder="Contoh: LAPD", key="otopsi_ticker").strip().upper()
        with c2:
            tanggal_inp = st.selectbox("Tanggal otopsi:", tgl_opsi if tgl_opsi else [HARI_INI], key="otopsi_tanggal")

        # ---------- Chip ledakan (swing low→high ≥10%) ----------
        if not lb.empty and tgl_opsi:
            tgl_chip = HARI_INI if HARI_INI in tgl_opsi else tgl_opsi[0]
            dfx = lb[lb["Tanggal"].astype(str) == tgl_chip]
            df_ledakan = dfx[(pd.to_numeric(dfx["Swing_%"], errors="coerce") >= 10) | (pd.to_numeric(dfx["Puncak_Change_%"], errors="coerce") >= 10)]
            df_ledakan = df_ledakan.sort_values("Swing_%", ascending=False).head(12)
            if not df_ledakan.empty:
                st.markdown(f"**🔥 Terdeteksi swing low→high ≥10% pada {tgl_chip}** *(saham yang pagi terbang lalu sore turun TETAP tertangkap)*:")
                n_col = min(len(df_ledakan), 6)
                chips = st.columns(n_col)
                for i, (_, r) in enumerate(df_ledakan.head(n_col).iterrows()):
                    with chips[i]:
                        st.button(f"{r.Ticker} ⤴{float(r['Swing_%']):.0f}%", key=f"chip_{r.Ticker}_{tgl_chip}",
                                  on_click=_set_otopsi, args=(r.Ticker, tgl_chip))

        # ---------- Tombol template ----------
        st.markdown("---")
        tpl = st.columns(4)
        aksi = None
        with tpl[0]:
            if st.button("🩺 Otopsi H-1", use_container_width=True): aksi = "otopsi"
            if st.button("🚫 Kenapa lolos radar?", use_container_width=True): aksi = "lolos"
        with tpl[1]:
            if st.button("📈 Tren 50H (MA5/20/50)", use_container_width=True): aksi = "tren"
            if st.button("🎯 Checklist siap gap-up", use_container_width=True): aksi = "gapup"
        with tpl[2]:
            if st.button("🧬 Ciri ledakan (naratif)", use_container_width=True): aksi = "dna"
            if st.button("⏱️ Fokus sesi akhir 14:00+", use_container_width=True): aksi = "sesi"
        with tpl[3]:
            if st.button("💡 Usulan rumus baru", use_container_width=True): aksi = "rumus"
            if st.button("🗑️ Bersihkan chat", use_container_width=True):
                st.session_state["chat_detektif"] = []
                st.rerun()

        # ---------- Eksekusi template ----------
        if aksi and ticker_inp and tanggal_inp:
            df_day = muat_arsip_harian(tanggal_inp)
            ciri, ringkas = anomali_intraday(df_day, ticker_inp) if not df_day.empty else ([], None)
            row_h1 = None
            if not df_day.empty and not df_day[df_day["Ticker"] == ticker_inp].empty:
                row_h1 = df_day[df_day["Ticker"] == ticker_inp].iloc[-1]
            elif not lb.empty:
                lbb = lb[(lb["Ticker"] == ticker_inp) & (lb["Tanggal"].astype(str) == tanggal_inp)]
                if not lbb.empty: row_h1 = lbb.iloc[-1]
            if row_h1 is None:
                st.warning(f"❌ Tidak ada data {ticker_inp} pada {tanggal_inp}.")
            else:
                konteks = f"SAHAM {ticker_inp} TANGGAL {tanggal_inp}\n"
                if ringkas: konteks += f"OHLC intraday: Open {ringkas['Open']} High {ringkas['High']} Low {ringkas['Low']} Close {ringkas['Close']} | Swing {ringkas['Swing_%']}% | Puncak change {ringkas['Puncak_Change_%']}%\n"
                konteks += f"Baris penutup hari: Tekanan {row_h1.get('Tekanan Bandar', row_h1.get('Tekanan'))} | Siklus {row_h1.get('Fase Siklus Bandar', row_h1.get('Siklus'))} | A/D {row_h1.get('Kekuatan A/D', row_h1.get('AD'))} | BB {row_h1.get('Status BB', row_h1.get('BB'))} | RVOL {row_h1.get('RVOL (Anomali Vol)', row_h1.get('RVOL'))} | Supply {row_h1.get('Kondisi Supply', row_h1.get('Supply'))} | Score {row_h1.get('Total Score', row_h1.get('Score'))} | Rekomendasi {row_h1.get('Rekomendasi')}\n"
                if ciri: konteks += "ANOMALI TERDETEKSI:\n- " + "\n- ".join(ciri) + "\n"
                gt = tren_50h(ticker_inp)
                if gt is not None and len(gt) > 1:
                    l = gt.iloc[-1]
                    konteks += f"TREN 50H: hari ke-{len(gt)} | Close {l['Close']} vs MA20 {l['MA20_close']:.0f} | Vol terakhir {l['Volume']:.0f} vs MA5 {l['MA5_vol']:.0f} / MA20 {l['MA20_vol']:.0f} / MA50 {l['MA50_vol']:.0f}\n"

                if aksi == "otopsi":
                    st.markdown(f"### 🩺 Otopsi {ticker_inp} — {tanggal_inp}")
                    if ringkas:
                        st.dataframe(pd.DataFrame([ringkas]), use_container_width=True, hide_index=True)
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
                    if gt is None: st.warning("Buku Besar belum punya riwayat saham ini.")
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
                    for lab, ok in cek: st.markdown(f"- {'✅' if ok else '❌'} {lab}")
                    st.markdown(f"**Kesimpulan mesin:** {'SIAP GAP-UP' if skor >= 4 else 'MERAGUKAN' if skor >= 2 else 'TIDAK SIAP'} (angka oleh mesin, bukan AI)")
                    konteks += f"CHECKLIST GAPUP: skor {skor}/{len(cek)}\n"
                    pertanyaan = "Beri opini singkat atas checklist gap-up ini."
                elif aksi == "dna":
                    pertanyaan = f"Sebut dan jelaskan ciri-ciri ledakan yang terlihat pada {ticker_inp} tanggal {tanggal_inp} berdasarkan BLOK DATA, dalam bentuk daftar ciri TERLIHAT vs TIDAK TERLIHAT. Jangan bergantung pada skor."
                elif aksi == "sesi":
                    if df_day.empty: st.warning("Arsip intraday tanggal itu tidak tersedia.")
                    else:
                        gs = df_day[df_day["Ticker"] == ticker_inp].copy()
                        cw = next((c for c in ["Waktu Update", "Terakhir Update"] if c in gs.columns), gs.columns[0])
                        gs["_jam"] = gs[cw].astype(str).str.split(" ").str[-1].str[:5]
                        gs = gs[gs["_jam"] >= "14:00"]
                        st.dataframe(gs[["_jam", "Harga (Rp)", "Volume", "Change (%)", "Tekanan Bandar"]].tail(20), use_container_width=True, hide_index=True)
                    pertanyaan = f"Analisis sesi akhir (14:00-tutup) {ticker_inp} pada {tanggal_inp}: ada persiapan mark-up apa?"
                else:  # rumus
                    pertanyaan = f"Berdasarkan kasus {ticker_inp} {tanggal_inp} yang lolos radar, usulkan 1 rumus/filter BARU yang konkret (sebutkan nama kolom dan nilainya) agar pola serupa tertangkap besok."

                with st.spinner("Mesin menghitung + AI menyusun narasi..."):
                    jawab, mesin = narasi_ai(konteks, pertanyaan)
                st.markdown(jawab)
                st.caption(f"⚡ Narasi via {mesin} | angka dihitung lokal.")
                simpan_kasus({"tanggal_otopsi": str(datetime.utcnow() + pd.Timedelta(hours=7))[:19],
                              "ticker": ticker_inp, "tanggal_data": tanggal_inp, "mode": aksi,
                              "ciri": ciri, "ringkas": ringkas})

        # ---------- Chat bebas ----------
        st.markdown("---")
        st.markdown("### 🗨️ Obrolan bebas (konteks: data lokal Anda)")
        if "chat_detektif" not in st.session_state: st.session_state["chat_detektif"] = []
        for m in st.session_state["chat_detektif"]:
            with st.chat_message(m["role"]): st.markdown(m["content"])
        if pesan := st.chat_input("Tanya apa saja: analisa, edukasi, atau lanjutan otopsi di atas..."):
            st.session_state["chat_detektif"].append({"role": "user", "content": pesan})
            with st.chat_message("user"): st.markdown(pesan)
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

# =====================================================================
# >>> PART 15 : TAB 7 - SCREENER BSJP TEPAT SASARAN (FUNDAMENTAL KERAS) <<<
# =====================================================================
    with tab7:
        import sys as _sys7
        _sys7.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        try:
            from services import screener_v7 as v7
            V7_OK = True
        except Exception as _e7:
            V7_OK = False
            st.error(f"Modul screener_v7 gagal dimuat: {_e7}")

        if V7_OK:
            st.markdown("## 🎯 Screener BSJP Tepat Sasaran v7")
            st.caption(
                f"Versi {v7.VERSI_V7} — lapisan penyaringan tambahan DI ATAS 9 rumus lama (tidak mengubah tab mana pun). "
                "Skor komposit = 40% teknikal + 30% fundamental (PER/PBV/Piotroski/EPS/RS) + 20% likuiditas + 10% net asing. "
                "🔒 Tab ini hanya MEMBACA — tidak pernah membeli/menjual/mengubah portofolio."
            )

            # --- Hitung sekali per sesi data ---
            @st.cache_data(ttl=300, show_spinner=False)
            def _hitung_v7(_stempel):
                return v7.hitung_tab7(df_hasil)

            _stempel = str(df_hasil["Terakhir Update"].iloc[0]) if (not df_hasil.empty and "Terakhir Update" in df_hasil.columns) else "kosong"
            df_v7_semua = _hitung_v7(_stempel)

            if df_v7_semua.empty:
                st.info("Data kosong — tidak ada kandidat yang bisa dihitung.")
            else:
                # ---------- Panel filter ----------
                with st.expander("🛠️ Panel Filter Tepat Sasaran", expanded=True):
                    c1, c2, c3, c4 = st.columns(4)
                    with c1:
                        min_skor = st.slider("⭐ Skor Komposit Minimal", 0, 100, 60, 5, key="v7_min_skor")
                    with c2:
                        min_harga = st.number_input("⬇️ Harga Min (Rp)", 0, 1_000_000, 50, 50, key="v7_min_harga")
                    with c3:
                        max_harga = st.number_input("⬆️ Harga Maks (Rp)", 0, 10_000_000, 0, 500, key="v7_max_harga",
                                                    help="0 = tanpa batas atas")
                    with c4:
                        pilihan_kat = st.multiselect("🏢 Kategori", sorted(df_v7_semua["Kategori"].dropna().unique()),
                                                     key="v7_kategori")

                    c5, c6, c7, c8 = st.columns(4)
                    with c5:
                        minta_likuid = st.checkbox("💧 Wajib Likuid (> 1 Miliar)", value=True, key="v7_likuid")
                    with c6:
                        tolak_gorengan = st.checkbox("🚫 Tolak Gorengan Sepi", value=True, key="v7_no_gorengan")
                    with c7:
                        per_maks = st.number_input("💰 PER Maksimal (x)", 0, 500, 30, 5, key="v7_per",
                                                   help="0 = tanpa filter PER. Saham rugi (PER negatif) lolos hanya jika skor ≥ 70")
                    with c8:
                        pbv_maks = st.number_input("📚 PBV Maksimal (x)", 0, 100, 5, 1, key="v7_pbv",
                                                   help="0 = tanpa filter PBV")

                    c9, c10, c11, _sp = st.columns(4)
                    with c9:
                        min_pio = st.slider("🧮 Piotroski F-Score Min", 0, 9, 0, 1, key="v7_pio",
                                            help="0 = tanpa filter. Skor 7-9 = fundamental kuat")
                    with c10:
                        hanya_beli = st.checkbox("🎯 Hanya Rekomendasi BELI", value=False, key="v7_beli")
                    with c11:
                        top_n = st.selectbox("Tampilkan Top", [10, 15, 20, 30, 50], index=1, key="v7_topn")

                # --- Terapkan filter ---
                df_v7_hasil = v7.filter_tepat_sasaran(
                    df_v7_semua, min_skor=min_skor, min_harga=min_harga, max_harga=max_harga,
                    minta_likuid=minta_likuid, tolak_gorengan=tolak_gorengan,
                    per_maks=per_maks, pbv_maks=pbv_maks, min_piotroski=min_pio)
                if hanya_beli:
                    df_v7_hasil = df_v7_hasil[df_v7_hasil["Rekomendasi"].astype(str).str.contains("BELI", na=False)]

                # ---------- Ringkasan ----------
                st.markdown("---")
                m1, m2, m3, m4 = st.columns(4)
                m1.metric("🎯 Kandidat Lolos", f"{len(df_v7_hasil)}", delta=f"dari {len(df_v7_semua)} saham", delta_color="off")
                if not df_v7_hasil.empty:
                    m2.metric("⭐ Skor Tertinggi", f"{df_v7_hasil['Skor Komposit'].max():.1f}",
                              delta=str(df_v7_hasil.iloc[0]["Ticker"]), delta_color="off")
                    m3.metric("💰 Nilai Tx Tertinggi", format_singkat_rp(df_v7_hasil["Nilai Tx (Rp)"].max()))
                    m4.metric("📊 Rata-rata Skor", f"{df_v7_hasil['Skor Komposit'].mean():.1f}")

                # ---------- Tabel hasil ----------
                st.markdown("### 🏆 Hasil Screening Tepat Sasaran")
                if df_v7_hasil.empty:
                    st.info("Tidak ada saham yang lolos semua filter. Longgarkan slider/kriteria di atas.")
                else:
                    df_tampil = df_v7_hasil.head(top_n).copy()
                    kolom_tampil = [c for c in [
                        "Ticker", "Harga (Rp)", "Change (%)", "Skor Komposit", "Skor Teknikal",
                        "Skor Fundamental", "Skor Likuiditas", "Net Asing", "PER (x)", "PBV (x)",
                        "Piotroski", "Kategori", "Valuasi", "Likuiditas", "Kelas Transaksi",
                        "Rekomendasi", "Nilai Tx (Rp)"
                    ] if c in df_tampil.columns]
                    df_tampil = df_tampil[kolom_tampil]

                    fmt_v7 = {}
                    if "Harga (Rp)" in df_tampil: fmt_v7["Harga (Rp)"] = format_angka
                    if "Change (%)" in df_tampil: fmt_v7["Change (%)"] = format_pct
                    if "Nilai Tx (Rp)" in df_tampil: fmt_v7["Nilai Tx (Rp)"] = format_singkat_rp
                    for c in ["Skor Komposit", "Skor Teknikal", "Skor Fundamental", "Skor Likuiditas", "Net Asing"]:
                        if c in df_tampil: fmt_v7[c] = lambda v: f"{v:.1f}" if isinstance(v, (int, float)) and pd.notna(v) else "-"
                    for c in ["PER (x)", "PBV (x)"]:
                        if c in df_tampil: fmt_v7[c] = lambda v: f"{v:.2f}" if pd.notna(v) else "-"

                    def warnai_skor(v):
                        if isinstance(v, (int, float)) and pd.notna(v):
                            if v >= 75: return "background-color:#14532d;color:#fff;font-weight:700"
                            if v >= 60: return "background-color:#166534;color:#fff"
                            if v >= 45: return "background-color:#713f12;color:#fff"
                            return "background-color:#7f1d1d;color:#fff"
                        return ""

                    kolom_skor = [c for c in ["Skor Komposit", "Skor Teknikal", "Skor Fundamental", "Skor Likuiditas", "Net Asing"] if c in df_tampil.columns]
                    sty = df_tampil.style.format(fmt_v7)
                    if kolom_skor:
                        sty = sty.map(warnai_skor, subset=kolom_skor)
                    if "Change (%)" in df_tampil.columns:
                        sty = sty.map(warna_tabel, subset=["Change (%)"])
                    st.dataframe(sty, use_container_width=True, hide_index=True)

                    # --- Salin daftar ticker ---
                    c_dl1, c_dl2 = st.columns(2)
                    with c_dl1:
                        st.download_button(
                            "📥 Download CSV",
                            df_v7_hasil.to_csv(index=False).encode(),
                            file_name=f"bsjp_v7_{datetime.now().strftime('%Y%m%d_%H%M')}.csv",
                            mime="text/csv", key="v7_dl_csv")
                    with c_dl2:
                        daftar_t = df_tampil["Ticker"].tolist()
                        st.code("\n".join(daftar_t), language="text")
                        st.caption(f"Top {len(daftar_t)} ticker — salin manual untuk dipaste ke tab lain.")

                # ---------- Perbandingan dengan 9 rumus lama ----------
                st.markdown("---")
                st.markdown("### 🔀 Perbandingan dengan 9 Rumus Lama (v6.1)")
                st.caption("Ticker v7 yang JUGA muncul di salah satu 9 rumus lama = sinyal konfirmasi ganda (paling kuat).")
                try:
                    semua_rumus_lama = set()
                    for i in range(1, 10):
                        _dfr = df_hasil.copy()
                        # replikasi cepat filter v6.1 via sidang_lib
                        pass
                    _sr = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sidang_lib.py")
                    if os.path.exists(_sr):
                        import importlib.util as _ilu
                        _spec = _ilu.spec_from_file_location("sidang_lib_v7", _sr)
                        _mod = _ilu.module_from_spec(_spec)
                        _spec.loader.exec_module(_mod)
                        _rumus = _mod.hitung_rumus(df_hasil)
                        for i in range(1, 10):
                            if not _rumus.get(i, pd.DataFrame()).empty:
                                semua_rumus_lama.update(_rumus[i]["Ticker"].astype(str).str.upper())
                    if semua_rumus_lama and not df_v7_hasil.empty:
                        df_v7_hasil["_dobel"] = df_v7_hasil["Ticker"].isin(semua_rumus_lama)
                        n_dobel = int(df_v7_hasil["_dobel"].sum())
                        st.markdown(f"🔀 **{n_dobel} dari {len(df_v7_hasil)}** kandidat v7 juga lolos 9 rumus lama (konfirmasi ganda).")
                        kolom_dobel = [c for c in ["Ticker", "Harga (Rp)", "Skor Komposit", "Rekomendasi", "_dobel"] if c in df_v7_hasil.columns]
                        with st.expander(f"📋 Lihat {n_dobel} kandidat konfirmasi ganda", expanded=(0 < n_dobel <= 15)):
                            st.dataframe(
                                df_v7_hasil[df_v7_hasil["_dobel"]][kolom_dobel].style.format(
                                    {"Harga (Rp)": format_angka, "Skor Komposit": lambda v: f"{v:.1f}"}),
                                use_container_width=True, hide_index=True)
                    else:
                        st.info("Tidak ada kandidat v7 yang overlap dengan 9 rumus lama saat ini (v7 menangkap pola berbeda).")
                except Exception as _e_dobel:
                    st.caption(f"Perbandingan dilewati: {_e_dobel}")

                # ---------- Distribusi skor ----------
                st.markdown("---")
                st.markdown("### 📊 Sebaran Skor Komposit (semua 825 saham)")
                _hist = df_v7_semua["Skor Komposit"].clip(0, 100).round(0).astype(int).value_counts().sort_index()
                st.bar_chart(_hist)
