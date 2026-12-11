"""Tab 3 (Asisten AI Spesial: 9 Rumus BSJP via sidang_lib + Auto-Pilot + Radar Live)."""
import json
import os
import re
import time
from collections import Counter
from datetime import datetime
import google.generativeai as genai
import pandas as pd
import streamlit as st
from services import ai_engine as ai
from services import data_loader as dl
from services import ui_theme as ui


def _jalankan_dan_simpan_autopilot(daftar_rumus, df_hasil, api_key, stempel_data, progress_bar=None, status_teks=None, sukses_msg=""):
    keranjang, err_global, laporan = ai.jalankan_sidang_autopilot(daftar_rumus, df_hasil, api_key, progress_bar, status_teks)
    if err_global:
        st.error(err_global)
        return None
    df_laporan = pd.DataFrame([
        {"Rumus": f"RUMUS {i}", "Status": laporan[i]["status"], "Keterangan": laporan[i]["detail"]}
        for i in range(1, 10)
    ])
    st.markdown("#### 🧾 Laporan Sidang (Transparan)")
    st.dataframe(df_laporan, width="stretch", hide_index=True)
    if any(laporan[i]["status"] == "✅ Sukses" for i in range(1, 10)):
        try:
            with open(ai.FILE_CACHE_AUTOPILOT, "w") as f:
                json.dump({"stempel_data": stempel_data, "versi": ai.VERSI_SIDANG, "keranjang": keranjang}, f, indent=4)
        except Exception:
            pass
        dl.muat_keranjang_radar.clear()
        ai.simpan_snapshot_radar(keranjang, stempel_data)
        if status_teks and sukses_msg:
            status_teks.success(sukses_msg)
        st.balloons()
    elif status_teks:
        status_teks.warning("⚠️ Sidang selesai tetapi tidak ada jawara. Baca Laporan Sidang untuk tahu penyebab pastinya.")
    return keranjang


def render_tab_asisten_ai(df_hasil, daftar_rumus_v6, autorefresh_ok, st_autorefresh_fn=None):
    st.markdown("## 🦅 Radar BSJP & Laboratorium Forensik AI")
    st.markdown("<div class='bandar-box-green'><b>💡 INFO:</b> Gunakan kotak pilihan (Dropdown) di bawah ini untuk beralih antar strategi atau mode AI agar tampilan lebih rapi.</div>", unsafe_allow_html=True)

    if 'Tekanan Bandar' not in df_hasil.columns:
        st.warning("⏳ **Fitur Radar belum menerima data terbaru.** Pastikan producer `DATA-CENTER` sudah menghasilkan `hasil_screener.csv`.")
        return

    tab_screener, tab_ai = st.tabs(["🎯 Screener Spesial", "🧠 Asisten AI"])

    with tab_screener:
        # Ringkasan Konsensus Lintas 9 Rumus (histori: >=2 rumus WR lebih tinggi)
        kemunculan = {}
        for r_idx in range(1, 10):
            df_r = daftar_rumus_v6.get(r_idx, pd.DataFrame())
            if df_r.empty or "Ticker" not in df_r.columns:
                continue
            for t in df_r["Ticker"].astype(str).str.upper().unique():
                kemunculan.setdefault(t, []).append(r_idx)
        kons_list = [(t, rs) for t, rs in kemunculan.items() if len(rs) >= 2]
        if kons_list:
            kons_list.sort(key=lambda x: (-len(x[1]), x[0]))
            df_kons = pd.DataFrame([
                {
                    "Ticker": t,
                    "Jml Rumus": len(rs),
                    "Muncul di": ", ".join(f"R{x}" for x in rs),
                }
                for t, rs in kons_list
            ])
            info_cols = [c for c in ["Ticker", "Harga (Rp)", "Change (%)", "Value Transaksi", "Total Score", "Rekomendasi"] if c in df_hasil.columns]
            if info_cols:
                df_kons = df_kons.merge(df_hasil[info_cols].drop_duplicates("Ticker"), on="Ticker", how="left")
            with st.expander(f"⭐ Konsensus Lintas Rumus Hari Ini ({len(df_kons)} saham muncul ≥ 2 rumus)", expanded=True):
                st.caption("Saham yang lolos ≥ 2 rumus sekaligus secara historis memiliki winrate lebih kuat dibanding sinyal tunggal.")
                fmt_k = {}
                if "Harga (Rp)" in df_kons: fmt_k["Harga (Rp)"] = ui.format_angka
                if "Change (%)" in df_kons: fmt_k["Change (%)"] = ui.format_pct
                if "Value Transaksi" in df_kons: fmt_k["Value Transaksi"] = ui.format_singkat_rp
                sty_k = df_kons.style.format(fmt_k) if fmt_k else df_kons.style
                if "Change (%)" in df_kons:
                    sty_k = sty_k.map(ui.warna_tabel, subset=["Change (%)"])
                st.dataframe(sty_k, width="stretch", hide_index=True)
                ui.render_salin_dengan_acak(df_kons["Ticker"].tolist(), key_state="acak_konsensus", key_btn="btn_acak_konsensus")

        opsi_rumus = [
            "RUMUS 1 : Hajar Kanan Momentum 🥊",
            "RUMUS 2 : Marubozu Breakout 💥",
            "RUMUS 3 : Sisir Aktif Breakout 🪮",
            "RUMUS 4 : Pantulan Hammer 📌",
            "RUMUS 5 : Akumulasi Turnaround 🧠",
            "RUMUS 6 : Mark-Up Kontinu 🎉",
            "RUMUS 7 : Momentum Besar 🚀",
            "RUMUS 8 : MACD Bull Rebound ⚡",
            "RUMUS 9 : Skor Tinggi Konfirmasi ⭐",
        ]
        pilihan_v = st.selectbox("Pilih Rumus Screener BSJP:", opsi_rumus)
        st.markdown("---")
        idx_r = int(pilihan_v.split(":")[0].replace("RUMUS", "").strip())
        ui.render_strategy_table(daftar_rumus_v6.get(idx_r, pd.DataFrame()), f"Screener_Rumus_{idx_r}")

    with tab_ai:
        pilihan_ai = st.selectbox(
            "Pilih Mode Analisis AI:",
            ["🤖 AI Bandar (Persiapan BSJP)", "🔎 Forensik Bandar (Bongkar DNA ARA)", "🎯 Pemburu ARA (Spesialis DNA Ledakan)"],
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
                        if os.path.exists(ai.FILE_CACHE_AUTOPILOT):
                            os.remove(ai.FILE_CACHE_AUTOPILOT)
                            st.success("✅ Cache sidang dihapus. Sidang berikutnya mulai dari awal.")
                        else:
                            st.info("Tidak ada cache tersimpan.")
                    except Exception as e:
                        st.error(f"Gagal hapus cache: {e}")

                if st.button("🛸 Jalankan Auto-Pilot Ultimate", type="primary", key="autopilot_utama"):
                    gemini_key = st.secrets.get("GEMINI_API_KEY", os.environ.get("GEMINI_API_KEY"))
                    if not gemini_key:
                        st.error("❌ Kunci API GEMINI belum dipasang!")
                    else:
                        stempel_data = str(df_hasil["Terakhir Update"].iloc[0]) if "Terakhir Update" in df_hasil.columns else "tanpa_stempel"
                        keranjang_ss = None
                        if not paksa_sidang and os.path.exists(ai.FILE_CACHE_AUTOPILOT):
                            try:
                                cache_muat = json.load(open(ai.FILE_CACHE_AUTOPILOT))
                                if cache_muat.get("stempel_data") == stempel_data and cache_muat.get("versi") == ai.VERSI_SIDANG and cache_muat.get("keranjang"):
                                    if any(len([t for t in cache_muat["keranjang"].get(f"RUMUS {i}", []) if t]) > 0 for i in range(1, 10)):
                                        keranjang_ss = cache_muat["keranjang"]
                                        st.info("⚡ **Mode Kilat Aktif:** Data belum berubah sejak sidang terakhir — hasil ditampilkan instan dari cache.")
                            except Exception:
                                pass
                        if keranjang_ss is None:
                            keranjang_ss = _jalankan_dan_simpan_autopilot(
                                daftar_rumus_v6, df_hasil, gemini_key, stempel_data,
                                st.progress(0), st.empty(), "🎉 MISSION ACCOMPLISHED! SELURUH RUMUS BERHASIL DISARING!",
                            )
                        if keranjang_ss is not None:
                            st.markdown("### 📋 Tabel Master Portofolio (Siap Salin)")
                            for kunci in keranjang_ss:
                                keranjang_ss[kunci] = (keranjang_ss[kunci] + ["", "", "", "", ""])[:5]
                            st.data_editor(pd.DataFrame(keranjang_ss), width="stretch", hide_index=True)

            with tab_manual:
                st.markdown("Paste saham yang MASIH MERAH / SIDEWAYS. AI akan mencari siapa yang siap terbang besok.")
                input_saham_massal = st.text_area("📋 Paste Daftar Saham (Pisahkan dengan Enter/Spasi):", placeholder="Contoh:\nDMAS\nINDF", height=200, key="input_ai_bandar")
                if st.button("🔮 Mulai Eksekusi AI Bandar"):
                    saham_unik = list(dict.fromkeys([s.strip().upper() for s in re.split(r'[,\s\n]+', input_saham_massal) if s.strip()]))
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
                            saham_valid = df_valid.sort_values(by=['Total Score', 'Volume'], ascending=[False, False])['Ticker'].head(19).tolist()
                        with st.spinner(f"Menganalisa {len(saham_valid)} saham untuk BSJP besok..."):
                            data_kompilasi = {}
                            for ticker in saham_valid:
                                data_saham = df_hasil[df_hasil['Ticker'] == ticker].iloc[0]
                                teks_ringkasan = dl.get_historical_summary(ticker)
                                data_kompilasi[ticker] = {
                                    'harga': data_saham.get('Harga (Rp)', 0), 'change': data_saham.get('Change (%)', 0),
                                    'broksum': data_saham.get('Broksum', 'Tidak Ada'), 'status': data_saham.get('Fase Siklus Bandar', 'Normal'),
                                    'skor': data_saham.get('Total Score', 0), 'histori': teks_ringkasan or "Arsip belum tersedia.",
                                }
                            st.info(ai.analisa_bandar_ai_multisaham(data_kompilasi, 'pilihan_ai'))

            with tab_acak:
                st.markdown("Paste puluhan saham → AI memilih Top 5 → urutan diacak otomatis → diulang sampai **9 ronde**. Hasil dicetak sebagai spreadsheet murni, tanpa penjelasan.")
                input_acak = st.text_area("📋 Paste Daftar Saham (Enter/Spasi):", height=200, key="input_acak_9ronde", placeholder="Contoh:\nBBCA\nTLKM\nASII\nGOTO\nBUKA\n...")
                if st.button("🎲 Jalankan 9 Ronde Top-5", type="primary", key="btn_9ronde"):
                    gemini_key = st.secrets.get("GEMINI_API_KEY", os.environ.get("GEMINI_API_KEY"))
                    if not gemini_key:
                        st.error("❌ Kunci API GEMINI belum dipasang!")
                    else:
                        saham_unik = list(dict.fromkeys([s.strip().upper() for s in re.split(r'[,\s\n]+', input_acak) if s.strip()]))
                        if len(saham_unik) < 5:
                            st.error("❌ Minimal 5 kode saham valid untuk menggelar 9 ronde.")
                        else:
                            hasil_ronde, err = ai.jalankan_9_ronde_acak(df_hasil, saham_unik, gemini_key, st.progress(0), st.empty())
                            if err:
                                st.error(err)
                            else:
                                df_spread = pd.DataFrame({f"RONDE {i}": (hasil_ronde.get(i, []) + ["", "", "", "", ""])[:5] for i in range(1, 10)})
                                st.markdown("### 📋 Spreadsheet Top-5 per Ronde (Siap Salin)")
                                st.data_editor(df_spread, width="stretch", hide_index=True)
                                freq = Counter()
                                for i in range(1, 10):
                                    freq.update(hasil_ronde.get(i, []))
                                if freq:
                                    st.markdown("### 🏆 Rekap Konsistensi (semakin sering muncul = semakin dipercaya AI)")
                                    st.dataframe(pd.DataFrame(freq.most_common(), columns=["Ticker", "Muncul (dari 9 Ronde)"]), width="stretch", hide_index=True)

        elif "Forensik Bandar" in pilihan_ai:
            st.subheader("📡 Radar Pencari Model Gemini Aktif (Live Server)")
            input_tester = st.text_area("📋 Paste Daftar Saham Uji Coba (Minimal 3 Saham):", placeholder="Contoh:\nVISI\nBBHI\nPANI", height=150, key="input_tester_gemini")
            if st.button("🚀 Tarik Daftar Server Google & Mulai Uji Coba"):
                gemini_key = st.secrets.get("GEMINI_API_KEY", os.environ.get("GEMINI_API_KEY"))
                if not gemini_key:
                    st.error("❌ Kunci API GEMINI belum dipasang di Secrets!")
                else:
                    saham_unik = list(dict.fromkeys([s.strip().upper() for s in re.split(r'[,\s\n]+', input_tester) if s.strip()]))
                    saham_valid = [s for s in saham_unik if s in df_hasil['Ticker'].values]
                    if len(saham_valid) < 2:
                        st.error("❌ Masukkan minimal 2 kode saham yang valid di database hari ini.")
                    else:
                        daftar_model_aktif = []
                        try:
                            genai.configure(api_key=gemini_key)
                            daftar_model_aktif = [m.name for m in genai.list_models() if 'generateContent' in m.supported_generation_methods]
                        except Exception as e:
                            st.error(f"Gagal menarik data dari server Google. Error: {e}")
                        if daftar_model_aktif:
                            st.success(f"✅ Ditemukan {len(daftar_model_aktif)} model Gemini yang online!")
                            progress_bar, status_text = st.progress(0), st.empty()
                            payload_text = "".join(
                                f"\n- {t}: Harga {df_hasil[df_hasil['Ticker'] == t].iloc[0].get('Harga (Rp)', 0)}, Vol {df_hasil[df_hasil['Ticker'] == t].iloc[0].get('Volume', 0)}"
                                for t in saham_valid
                            )
                            prompt_test = f"CRITICAL INSTRUCTION: Pick EXACTLY 1 best ticker based on volume.\n{payload_text}\nOutput ONLY the 4-letter ticker code."
                            hasil_rekap = []
                            for i, nama_model in enumerate(daftar_model_aktif):
                                model_id_bersih = nama_model.replace("models/", "")
                                status_text.text(f"⏳ Menguji: {model_id_bersih} ({i + 1}/{len(daftar_model_aktif)})")
                                try:
                                    raw_content = genai.GenerativeModel(model_id_bersih).generate_content(prompt_test).text or ""
                                    bersih = raw_content.replace('`', '').replace('.', '').replace('\n', '').strip().upper()
                                    status = "✅ Lulus & Patuh" if bersih in saham_valid else f"⚠️ Aktif tapi Bawel ({raw_content.strip()[:25]})"
                                except Exception as e:
                                    status = f"❌ Gagal: {str(e)[:30]}..."
                                hasil_rekap.append({"Nama Model": model_id_bersih, "Status": status})
                                progress_bar.progress((i + 1) / len(daftar_model_aktif))
                                time.sleep(2)
                            status_text.success("🎉 Pengecekan Server Google Selesai!")
                            st.dataframe(pd.DataFrame(hasil_rekap), width="stretch")

        elif "Pemburu ARA" in pilihan_ai:
            st.subheader("🎯 Pemburu ARA — 2 Bagian")
            st.caption("**Bagian 1** mencetak daftar belanja simulator. **Bagian 2** radar referensi uang asli (tidak menulis apa pun).")
            st.markdown("### 🛸 Bagian 1 — Auto-Pilot Pembuat Daftar Belanja")
            paksa_sidang_ara = st.checkbox("🔄 Paksa Sidang Ulang (abaikan cache Mode Kilat)", key="paksa_sidang_ara")
            if st.button("🛸 Jalankan Auto-Pilot (Buat Daftar Belanja)", type="primary", key="autopilot_ara"):
                gemini_key = st.secrets.get("GEMINI_API_KEY", os.environ.get("GEMINI_API_KEY"))
                if not gemini_key:
                    st.error("❌ Kunci API GEMINI belum dipasang!")
                else:
                    stempel_data = str(df_hasil["Terakhir Update"].iloc[0]) if "Terakhir Update" in df_hasil.columns else "tanpa_stempel"
                    keranjang_ss = None
                    if not paksa_sidang_ara and os.path.exists(ai.FILE_CACHE_AUTOPILOT):
                        try:
                            cm = json.load(open(ai.FILE_CACHE_AUTOPILOT))
                            if cm.get("stempel_data") == stempel_data and cm.get("versi") == ai.VERSI_SIDANG and cm.get("keranjang"):
                                if any(len([t for t in cm["keranjang"].get(f"RUMUS {i}", []) if t]) > 0 for i in range(1, 10)):
                                    keranjang_ss = cm["keranjang"]
                                    st.info("⚡ **Mode Kilat Aktif:** hasil sidang sebelumnya ditampilkan instan dari cache.")
                        except Exception:
                            pass
                    if keranjang_ss is None:
                        keranjang_ss = _jalankan_dan_simpan_autopilot(
                            daftar_rumus_v6, df_hasil, gemini_key, stempel_data,
                            st.progress(0), st.empty(), "🎉 MISSION ACCOMPLISHED! Daftar belanja baru tercetak & ter-upload ke R2.",
                        )
                    if keranjang_ss is not None:
                        st.markdown("#### 📋 Tabel Master Portofolio (Siap Salin)")
                        for kunci in keranjang_ss:
                            keranjang_ss[kunci] = (keranjang_ss[kunci] + ["", "", "", "", ""])[:5]
                        st.data_editor(pd.DataFrame(keranjang_ss), width="stretch", hide_index=True)

            st.markdown("---")
            st.markdown("### 📡 Bagian 2 — Radar Live Top-5 (Sumber AI yang Sama)")
            if autorefresh_ok and st_autorefresh_fn:
                st_autorefresh_fn(interval=2 * 60 * 1000, key="radar_live_autorefresh")
            _now = datetime.utcnow() + pd.Timedelta(hours=7)
            live = (_now.weekday() < 5) and (pd.Timestamp("08:45").time() <= _now.time() <= pd.Timestamp("16:05").time())
            st.caption("🟢 DATA LIVE (jam bursa)" if live else "📴 Data penutupan terakhir (di luar jam bursa)")

            stempel_now = str(df_hasil["Terakhir Update"].iloc[0]) if (not df_hasil.empty and "Terakhir Update" in df_hasil.columns) else "tanpa_stempel"
            auto_sidang_radar = st.checkbox("🤖 Auto-sidang ulang saat data berubah (pakai kuota AI)", key="auto_sidang_radar")
            keranjang_radar, sumber_radar = dl.muat_keranjang_radar(stempel_now, ai.VERSI_SIDANG)

            if auto_sidang_radar and sumber_radar != "cache_cocok":
                gemini_key = st.secrets.get("GEMINI_API_KEY", os.environ.get("GEMINI_API_KEY"))
                if gemini_key:
                    with st.spinner("Data berubah — sidang AI ulang agar Radar & Daftar Belanja tetap identik..."):
                        kr, err_r, _ = ai.jalankan_sidang_autopilot(daftar_rumus_v6, df_hasil, gemini_key)
                        if not err_r and kr:
                            keranjang_radar = kr
                            try:
                                with open(ai.FILE_CACHE_AUTOPILOT, "w") as f:
                                    json.dump({"stempel_data": stempel_now, "versi": ai.VERSI_SIDANG, "keranjang": keranjang_radar}, f, indent=4)
                            except Exception:
                                pass
                            dl.muat_keranjang_radar.clear()
                            ai.simpan_snapshot_radar(keranjang_radar, stempel_now)
                            sumber_radar = "sidang_baru"

            if keranjang_radar:
                df_radar = pd.DataFrame({k: (v + ["", "", "", "", ""])[:5] for k, v in keranjang_radar.items()})
                st.markdown("#### 🏆 Top-5 per Rumus (hasil sidang AI — identik dengan Daftar Belanja)")
                st.dataframe(df_radar, width="stretch", hide_index=True)
                lbl = {"cache_cocok": "⚡ cache sidang (data belum berubah)", "sinyal": "📄 file sinyal aktif", "sidang_baru": "🤖 sidang AI baru saja dijalankan"}.get(sumber_radar, sumber_radar)
                st.caption(f"Sumber: {lbl}.")
            else:
                st.info("📭 Belum ada hasil sidang AI. Jalankan **Bagian 1** sekali, atau centang Auto-sidang di atas.")
                df_radar = None

            if df_radar is not None and st.button("🧠 Mintakan opini AI sekarang (hemat kuota: hanya saat diklik)", key="btn_opini_radar"):
                prompt_radar = f"Berikut hasil radar top-5 per rumus screener IHSG saat ini:\n{df_radar.to_string(index=False)}\nBerikan opini singkat (maks 150 kata) dalam Bahasa Indonesia: rumus mana yang paling layak dieksekusi uang asli sore ini dan mana yang sebaiknya dihindari, beserta alasan teknikal singkat."
                with st.spinner("AI menyusun opini..."):
                    jawab_r, mesin_r = ai.panggil_ai_teks(prompt_radar)
                st.markdown(jawab_r)
                st.caption(f"⚡ via {mesin_r}")
