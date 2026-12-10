"""Mesin AI web (hakim klasik, OpenRouter, turnamen, Auto-Pilot 9 rumus, & 9 ronde)."""
import concurrent.futures
import json
import os
import random
import re
import time
from datetime import datetime, timedelta
import google.generativeai as genai
import pandas as pd
import streamlit as st
from openai import OpenAI
import r2_client
import sidang_lib

VERSI_SIDANG = sidang_lib.VERSI_SIDANG
MAX_CHANGE_BELI = sidang_lib.MAX_CHANGE_BSJP
FILE_CACHE_AUTOPILOT = "Database/cache_autopilot.json"


def radar_model_gemini_cepat(api_key):
    return sidang_lib.radar_model_gemini_cepat(api_key)


def ai_hakim_klasemen(data_top15, api_key):
    genai.configure(api_key=api_key)
    prompt = f"""
    Select EXACTLY 5 Tickers that have the highest combination of 'Score' and 'Volume' from the data below.
    Calculate 'Target_TP' (+5% from Harga) and 'Target_CL' (-3% from Harga).

    DATA:
    {data_top15}

    Output a JSON array containing objects with EXACTLY 3 keys: "Ticker", "Target_TP", "Target_CL".
    """
    daftar_model_aktif = radar_model_gemini_cepat(api_key)
    if not daftar_model_aktif:
        return "Error_AI: Tidak ada satupun model Gemini yang online untuk API Key ini."

    pesan_error_terakhir = ""
    for nama_model in daftar_model_aktif:
        try:
            model = genai.GenerativeModel(
                nama_model,
                generation_config=genai.types.GenerationConfig(
                    temperature=0.0, response_mime_type="application/json"
                ),
            )
            return model.generate_content(prompt).text
        except Exception as e:
            pesan_error_terakhir = str(e)
            time.sleep(1)
    return f"Error_AI (Semua model aktif gagal eksekusi): {pesan_error_terakhir}"


def analisa_bandar_ai_multisaham(data_saham_dict, pilihan_ai):
    try:
        openrouter_key = st.secrets.get("OPENROUTER_API_KEY", os.environ.get("OPENROUTER_API_KEY"))
    except Exception:
        openrouter_key = None
    if not openrouter_key:
        return "❌ Kunci API OpenRouter belum dipasang!"

    model_andalan = "openrouter/free"
    try:
        client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=openrouter_key)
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
    except Exception as e:
        return f"❌ Gagal memproses data dengan OpenRouter menggunakan auto-model. Error: {e}"


def analisa_forensik_ai(data_saham_dict, master_filters_keys):
    try:
        openrouter_key = st.secrets.get("OPENROUTER_API_KEY", os.environ.get("OPENROUTER_API_KEY"))
    except Exception:
        openrouter_key = None
    if not openrouter_key:
        return "❌ Kunci API OpenRouter belum dipasang!"

    try:
        client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=openrouter_key)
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

        MY EXISTING WEB FILTERS LIST:
        {', '.join(master_filters_keys)}

        HISTORICAL DATA (H-3 TO H-1 BEFORE PUMP):
        {payload_text}

        STRICT RULES:
        1. OUTPUT LANGUAGE: MUST be in fluent, sharp, and actionable Indonesian.
        2. Structure your response cleanly with Markdown headings:
           - "### 🧬 DNA & Pola Tersembunyi Sebelum Ledakan"
           - "### 🎛️ Resep Filter Web Saat Ini"
           - "### 💡 Rekomendasi Rumus/Kategori Baru"
        3. Be highly analytical, specific, and brutally honest. Do not hallucinate.
        """
        completion = client.chat.completions.create(
            model="openrouter/free", messages=[{"role": "user", "content": prompt}],
            temperature=0.2, max_tokens=3000, top_p=1, stream=False,
        )
        hasil_mentah = completion.choices[0].message.content
        model_terpakai = completion.model
        if not hasil_mentah:
            return f"⚠️ Server AI (Model: {model_terpakai}) gagal memberikan jawaban. Silakan coba lagi."
        return hasil_mentah + f"\n\n---\n🔬 *Lab Forensik AI menggunakan: **{model_terpakai}** via OpenRouter*"
    except Exception as e:
        return f"❌ Gagal memproses data dengan OpenRouter. Error: {e}"


def ai_penyisihan_turnamen(data_grup_dict, api_key):
    saham_grup_ini = list(data_grup_dict.keys())
    daftar_model_estafet = radar_model_gemini_cepat(api_key) or [
        "gemini-flash-latest",
        "gemini-flash-lite-latest",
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
            raw_content = genai.GenerativeModel(nama_model).generate_content(prompt).text.upper()
            lolos = []
            for kata in re.findall(r'[A-Z]+', raw_content):
                if kata in saham_grup_ini and kata not in lolos:
                    lolos.append(kata)
            if not lolos:
                lolos = saham_grup_ini[:3]
            return ",".join(lolos[:3])
        except Exception:
            time.sleep(2)
    return ",".join(saham_grup_ini[:3])


def ai_grand_final_top5(data_saham_dict, api_key):
    daftar_model_estafet = radar_model_gemini_cepat(api_key) or [
        "gemini-flash-latest",
        "gemini-flash-lite-latest",
    ]
    genai.configure(api_key=api_key)
    payload_text = ""
    for ticker, data in data_saham_dict.items():
        payload_text += (
            f"\n--- {ticker} ---\n Harga: {data['harga']} | Vol: {data['volume']} | Broksum: {data['broksum']} | "
            f"Tekanan: {data['tekanan_bandar']} | Supply: {data['supply']} | OBV: {data['obv']} | "
            f"Fibo: {data['fibo']} | VWAP: {data['vwap']} | Candle: {data['pola_candle']}\n"
        )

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
            raw_content = genai.GenerativeModel(nama_model).generate_content(prompt).text or ""
            return raw_content.replace("```json", "").replace("```", "").strip(), nama_model
        except Exception:
            time.sleep(3)
    raise Exception("🚨 KRITIS: Semua model AI Gemini sedang limit atau server sibuk. Mohon jeda 1-2 menit.")


def panggil_ai_teks(prompt):
    try:
        gk = st.secrets.get("GEMINI_API_KEY", os.environ.get("GEMINI_API_KEY"))
        if gk:
            genai.configure(api_key=gk)
            for mn in (radar_model_gemini_cepat(gk) or ["gemini-flash-latest", "gemini-flash-lite-latest"]):
                try:
                    r = genai.GenerativeModel(mn).generate_content(prompt)
                    if r.text:
                        return r.text, f"Gemini ({mn})"
                except Exception:
                    continue
    except Exception:
        pass
    try:
        ok = st.secrets.get("OPENROUTER_API_KEY", os.environ.get("OPENROUTER_API_KEY"))
        if ok:
            cp = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=ok).chat.completions.create(
                model="openrouter/free", messages=[{"role": "user", "content": prompt}],
                temperature=0.4, max_tokens=1200,
            )
            isi = cp.choices[0].message.content
            if isi:
                return isi, "OpenRouter"
    except Exception as e:
        return f"❌ AI gagal: {e}", "error"
    return "❌ Tidak ada mesin AI gratis tersedia.", "error"


def ai_hakim_klasemen_cepat(data_top15, api_key, daftar_model):
    return sidang_lib.ai_hakim_klasemen_cepat(data_top15, api_key, daftar_model)


def ai_top5_dari_daftar(data_dict, api_key, daftar_model, suhu=0.4):
    genai.configure(api_key=api_key)
    payload_text = ""
    for ticker, d in data_dict.items():
        payload_text += (
            f"\n- {ticker}: Harga {d['harga']} | Change {d['change']}% | Vol {d['volume']} | Score {d['skor']} | "
            f"Tekanan {d['tekanan']} | A/D {d['ad']} | VWAP {d['vwap']} | Supply {d['supply']} | "
            f"Siklus {d['siklus']} | RVOL {d['rvol']}"
        )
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
                    temperature=suhu, response_mime_type="application/json", max_output_tokens=512
                ),
            )
            teks = model.generate_content(prompt).text or ""
            if not teks.strip():
                pesan_terakhir = "Respons kosong"
                continue
            return teks
        except Exception as e:
            pesan_terakhir = str(e)
            time.sleep(2)
    return f"Error_AI: {pesan_terakhir}"


def _parse_ticker_top5(mentah, valid_set):
    return sidang_lib._parse_top5(mentah, valid_set)


def jalankan_9_ronde_acak(df_data, daftar_ticker, api_key, progress_bar=None, status_teks=None):
    df_seleksi = df_data[df_data['Ticker'].isin(daftar_ticker)].copy()
    if df_seleksi.empty:
        return None, "❌ Tidak ada ticker valid di database hari ini."
    if len(df_seleksi) > 50:
        df_seleksi['Score_Num'] = pd.to_numeric(df_seleksi['Total Score'], errors='coerce').fillna(0)
        df_seleksi = df_seleksi.sort_values('Score_Num', ascending=False).head(50)
    daftar_model = radar_model_gemini_cepat(api_key)
    if not daftar_model:
        return None, "❌ Tidak ada model Gemini yang online untuk API Key ini."

    hasil_ronde = {}
    urutan_sebelumnya = []
    for ronde in range(1, 10):
        if status_teks:
            status_teks.info(f"🎲 Ronde {ronde}/9: mengacak urutan & menggelar sidang AI...")
        acak = df_seleksi['Ticker'].tolist()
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
        top5, pesan_terakhir = [], ""
        for _ in range(2):
            mentah = ai_top5_dari_daftar(data_dict, api_key, daftar_model)
            if "Error_AI" in mentah:
                pesan_terakhir = mentah
                continue
            top5 = _parse_ticker_top5(mentah, set(acak))
            if len(top5) >= 5 or len(acak) < 5:
                break
        if not top5:
            hasil_ronde[ronde] = []
            if status_teks:
                status_teks.warning(f"⚠️ Ronde {ronde} gagal: {pesan_terakhir[:80] if pesan_terakhir else 'kurang dari 5 setelah 2 percobaan'}")
        else:
            hasil_ronde[ronde] = top5
            if status_teks:
                status_teks.success(f"✅ Ronde {ronde} selesai: {', '.join(top5)}")
        if progress_bar:
            progress_bar.progress(ronde / 9.0)
    return hasil_ronde, None


def jalankan_sidang_autopilot(daftar_rumus, df_data, api_key, progress_bar=None, status_teks=None):
    keranjang = {f"RUMUS {i}": ["", "", "", "", ""] for i in range(1, 10)}
    laporan = {i: {"status": "⏭️ Kosong", "detail": "Tidak ada saham yang lolos rumus ini"} for i in range(1, 10)}

    if status_teks:
        status_teks.info("📡 Radar model: menarik daftar model Gemini online (cukup sekali)...")
    daftar_model = radar_model_gemini_cepat(api_key)
    if not daftar_model:
        return keranjang, "❌ Tidak ada model Gemini yang online untuk API Key ini.", laporan

    def sidang_satu_rumus(i):
        try:
            df_target = daftar_rumus[i]
            n_kandidat = len(df_target)
            df_seleksi = df_data[df_data['Ticker'].isin(df_target['Ticker'].tolist())].copy()
            df_seleksi['_chg_num'] = pd.to_numeric(df_seleksi.get('Change (%)', 0), errors='coerce').fillna(0)
            df_seleksi = df_seleksi[df_seleksi['_chg_num'] < MAX_CHANGE_BELI].copy()
            if df_seleksi.empty:
                return i, 0, ["", "", "", "", ""], None
            df_seleksi['Score_Num'] = pd.to_numeric(df_seleksi['Total Score'], errors='coerce').fillna(0)
            df_sorted = df_seleksi.sort_values(by=['Score_Num', 'Volume', 'Change (%)'], ascending=[False, False, False])

            if len(df_sorted) <= 5:
                tickers_ai = df_sorted['Ticker'].tolist()[:5]
            else:
                top_15 = df_sorted.head(15)
                data_kirim_ai = {
                    row['Ticker']: {
                        'Harga': row.get('Harga (Rp)', 0), 'Volume': row.get('Volume', 0),
                        'Score': row.get('Score_Num', 0), 'Change_Pct': row.get('Change (%)', 0),
                        'Tekanan_Bandar': row.get('Tekanan Bandar', 'Normal'), 'Broksum': row.get('Broksum', 'Normal'),
                    }
                    for _, row in top_15.iterrows()
                }
                hasil_mentah = ai_hakim_klasemen_cepat(data_kirim_ai, api_key, daftar_model)
                if "Error_AI" in hasil_mentah:
                    return i, n_kandidat, None, hasil_mentah
                tickers_ai = sidang_lib._parse_top5(hasil_mentah, set(data_kirim_ai.keys()))
                if not tickers_ai:
                    return i, n_kandidat, None, f"AI tidak mengembalikan ticker valid. Respons: {hasil_mentah[:120]}"

            baris_sinyal = []
            for t in tickers_ai:
                row = df_sorted[df_sorted['Ticker'] == t]
                if row.empty:
                    continue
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
            return i, len(df_sorted), (jawara + ["", "", "", "", ""])[:5], None
        except Exception as e:
            return i, len(daftar_rumus[i]), None, str(e)

    rumus_aktif = [i for i in range(1, 10) if len(daftar_rumus[i]) > 0]
    for i in range(1, 10):
        if len(daftar_rumus[i]) == 0 and status_teks:
            status_teks.warning(f"⏭️ Rumus {i} kosong. Dilewati.")

    if status_teks:
        status_teks.info(f"🚀 Sidang paralel dimulai: {len(rumus_aktif)} rumus aktif, 2 hakim bekerja bersamaan...")

    selesai = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(sidang_satu_rumus, i) for i in rumus_aktif]
        for fut in concurrent.futures.as_completed(futures):
            i, n_kandidat, jawara, err = fut.result()
            selesai += 1
            if progress_bar:
                progress_bar.progress(min(selesai / 9.0, 1.0))
            if err:
                laporan[i] = {"status": "❌ Gagal", "detail": f"{n_kandidat} kandidat | {err[:120]}"}
                keranjang[f"RUMUS {i}"] = ["", "", "", "", ""]
                if status_teks:
                    status_teks.error(f"❌ Rumus {i} gagal: {err[:120]}")
            else:
                n_jawara = len([t for t in jawara if t])
                catatan = "≤5 kandidat: urut skor (tanpa AI)" if n_kandidat <= 5 else f"{n_kandidat} kandidat → sidang AI"
                laporan[i] = {"status": "✅ Sukses", "detail": f"{catatan} → {n_jawara} jawara"}
                keranjang[f"RUMUS {i}"] = jawara
                if status_teks:
                    status_teks.success(f"✅ Rumus {i} selesai ({selesai}/{len(rumus_aktif)}).")

    if progress_bar:
        progress_bar.progress(1.0)
    try:
        for i in range(1, 10):
            f_sinyal = f"Database/sinyal_ai_rumus_{i}.csv"
            if os.path.exists(f_sinyal):
                r2_client.upload_arsip(f_sinyal, f"Database/sinyal_ai_rumus_{i}.csv")
    except Exception:
        pass
    return keranjang, None, laporan


def simpan_snapshot_radar(keranjang, stempel_data, keranjang_top3=None):
    try:
        path = os.path.join("Database", "radar_snapshot.json")
        if keranjang_top3 is None and os.path.exists(path):
            try:
                keranjang_top3 = json.load(open(path)).get("keranjang_top3")
            except Exception:
                keranjang_top3 = None
        snap = {
            "stempel_data": stempel_data,
            "versi": VERSI_SIDANG,
            "keranjang": keranjang,
            "waktu": (datetime.utcnow() + timedelta(hours=7)).strftime("%Y-%m-%d %H:%M:%S"),
        }
        if keranjang_top3 is not None:
            snap["keranjang_top3"] = keranjang_top3
        with open(path, "w") as f:
            json.dump(snap, f)
        r2_client.upload_arsip(path, "Database/radar_snapshot.json")
    except Exception:
        pass
