import pandas as pd
import os
import sys
import glob
import json
from datetime import datetime, timedelta, timezone
import subprocess

# ==========================================
# ⚙️ KONFIGURASI BOT SIMULATOR BSJP (9 ARENA)
# ==========================================
MODAL_AWAL = 100000000.0  # Rp 100 Juta per Rumus
FEE_BELI = 0.0015         # 0.15%
FEE_JUAL = 0.0025         # 0.25%
MAX_CHANGE_BSJP = 15.0    # Gate anti-pucuk BSJP: histori >=15% WR hanya 8.5% (-43.9 jt)
FILE_MARKET = "Database/hasil_screener.csv"
DIR_DB = "Database"

def hitung_skala_breadth(df_market):
    """Rem alokasi modal saat breadth pasar bearish (histori: breadth < 0.50 rawan CL massal)."""
    try:
        chg = pd.to_numeric(df_market.get("Change (%)"), errors="coerce").dropna()
        naik = int((chg > 0).sum())
        turun = int((chg < 0).sum())
        breadth = (naik / turun) if turun > 0 else 1.0
    except Exception:
        return 1.0, 1.0, "Normal"
    if breadth < 0.30:
        return 0.25, breadth, f"Sangat Bearish ({naik}↑/{turun}↓, breadth {breadth:.2f} → alokasi 25%)"
    if breadth < 0.50:
        return 0.50, breadth, f"Bearish ({naik}↑/{turun}↓, breadth {breadth:.2f} → alokasi 50%)"
    return 1.0, breadth, f"Normal/Bullish ({naik}↑/{turun}↓, breadth {breadth:.2f} → alokasi 100%)"

def validasi_sinyal_beli(df_sinyal, df_market, saham_dimiliki, label_arena, log=print):
    """Saring sinyal BSJP: anti-duplikat, gate anti-pucuk (<15%), guard pisau jatuh H+0,
    dan hitung Target_TP (+5%) / Target_CL (-3%) dari harga_beli aktual."""
    sinyal_valid = []
    for _, sinyal in df_sinyal.iterrows():
        ticker = str(sinyal['Ticker']).strip()
        if ticker in saham_dimiliki:
            log(f"   ↳ {ticker}: sudah dimiliki, lewati.")
            continue
        try:
            row_m = df_market[df_market['Ticker'] == ticker].iloc[0]
            harga_beli = float(row_m['Harga (Rp)'])
        except Exception:
            log(f"   ↳ {ticker}: TIDAK ADA di data market (suspend/delisting) — lewati.")
            continue
        if pd.isna(harga_beli) or harga_beli <= 0:
            log(f"   ↳ {ticker}: harga tidak valid (0) — lewati.")
            continue
        try:
            change_beli = float(row_m['Change (%)'])
            if change_beli >= MAX_CHANGE_BSJP:
                log(f"⛔ [{label_arena}] GATE ANTI-PUCUK: {ticker} sudah naik {change_beli:+.1f}% "
                    f"(batas <{MAX_CHANGE_BSJP:.0f}%) — DITOLAK.")
                continue
        except Exception:
            change_beli = 0.0
        # Guard H+0: tolak jika harga eksekusi sudah turun >= 1.5% dari harga snapshot sidang
        try:
            if 'Harga_Sinyal' in sinyal and pd.notna(sinyal['Harga_Sinyal']) and float(sinyal['Harga_Sinyal']) > 0:
                harga_sinyal = float(sinyal['Harga_Sinyal'])
            elif pd.notna(sinyal.get('Target_CL')) and float(sinyal['Target_CL']) > 0:
                harga_sinyal = float(sinyal['Target_CL']) / 0.97
            else:
                harga_sinyal = 0.0
            if harga_sinyal > 0 and ((harga_beli / harga_sinyal - 1.0) * 100.0) <= -1.5:
                log(f"🛡️ [{label_arena}] GUARD H+0: {ticker} turun {(harga_beli / harga_sinyal - 1.0) * 100:.1f}% "
                    f"dari harga sidang ({harga_sinyal:,.0f} → {harga_beli:,.0f}) — DITOLAK.")
                continue
        except Exception:
            pass
        tp_aktual = int(round(harga_beli * 1.05))
        cl_aktual = int(round(harga_beli * 0.97))
        sinyal_valid.append((ticker, harga_beli, tp_aktual, cl_aktual, change_beli))
    return sinyal_valid

# ==========================================
# 🧊 HELPER SAHAM SUSPEND
# ==========================================
def harga_terakhir_dari_arsip(ticker, base_dir="."):
    """Harga jual realistis untuk saham suspend: harga penutupan
    terakhir yang tercatat di arsip intraday (feed hanya 1 snapshot/hari,
    jadi cari di arsip hari-hari sebelumnya). Return 0 jika tidak ketemu."""
    files = sorted(glob.glob(os.path.join(base_dir, "Arsip_Data_Harian", "screener_*.csv")), reverse=True)
    for f in files[:7]:
        try:
            df = pd.read_csv(f, usecols=["Ticker", "Harga (Rp)", "Volume"])
            df = df[df["Ticker"].astype(str) == str(ticker)]
            df = df[pd.to_numeric(df["Volume"], errors="coerce") > 0]
            if not df.empty:
                return float(df["Harga (Rp)"].iloc[-1])
        except Exception:
            continue
    return 0.0

def hitung_harga_jual_suspend(posisi, df_market, base_dir="."):
    """Harga jual untuk posisi suspend: harga penutupan terakhir yang sah
    (dari arsip). Return (harga, keterangan). 0 = benar-benar tidak ada data."""
    ticker = posisi['Ticker']
    # 1) Jika kebetulan ada di data market (misal sesekali muncul), pakai itu
    try:
        h = float(df_market[df_market['Ticker'] == ticker]['Harga (Rp)'].values[0])
        if h > 0:
            return h, ""
    except Exception:
        pass
    # 2) Fallback: harga penutupan terakhir di arsip intraday
    h_arsip = harga_terakhir_dari_arsip(ticker, base_dir)
    ket = " @harga penutupan terakhir" if h_arsip > 0 else " (harga penutupan tidak ditemukan — lot dihapus tanpa nilai)"
    return h_arsip, ket


# ==========================================
# ☁️ FUNGSI SINKRON R2
# ==========================================
def sinkron_r2_masuk():
    """Tarik state portofolio terbaru dari R2 sebelum bot bekerja."""
    try:
        import r2_client
        if r2_client.download_database():
            print("☁️ State portofolio tersinkron dari R2.")
        else:
            print("⚠️ R2 kosong/belum ada data — pakai file lokal.")
        return True
    except Exception as e:
        print(f"⚠️ Gagal sinkron masuk R2: {e}")
        return False

def sinkron_r2_keluar():
    """Kirim state portofolio terbaru ke R2 (mode mirror: sinyal terbakar ikut terhapus)."""
    try:
        import r2_client
        if r2_client.upload_database(mirror=True):
            print("☁️ State portofolio ter-upload ke R2 (mirror).")
    except Exception as e:
        print(f"⚠️ Gagal sinkron keluar R2: {e}")

def _dapatkan_daftar_objek_r2():
    """Helper: dapatkan daftar SEMUA objek di R2 (bukan hanya arsip harian)."""
    import r2_client
    
    # Metode 1: fungsi list_semua_objek (jika ada)
    try:
        result = r2_client.list_semua_objek()
        if result:
            keys = set()
            for item in result:
                if isinstance(item, tuple):
                    keys.add(item[0])
                else:
                    keys.add(str(item))
            return keys
    except AttributeError:
        pass
    except Exception:
        pass
    
    # Metode 2: list_objects via boto3 langsung (fallback paling reliable)
    try:
        import boto3
        endpoint = os.environ.get("R2_ENDPOINT_URL") or os.environ.get("CLOUDFLARE_R2_ENDPOINT")
        access_key = os.environ.get("R2_ACCESS_KEY_ID") or os.environ.get("CLOUDFLARE_R2_ACCESS_KEY_ID")
        secret_key = os.environ.get("R2_SECRET_ACCESS_KEY") or os.environ.get("CLOUDFLARE_R2_SECRET_ACCESS_KEY")
        bucket = os.environ.get("R2_BUCKET_NAME") or os.environ.get("CLOUDFLARE_R2_BUCKET_NAME")
        if all([endpoint, access_key, secret_key, bucket]):
            s3 = boto3.client('s3',
                endpoint_url=endpoint,
                aws_access_key_id=access_key,
                aws_secret_access_key=secret_key,
            )
            keys = set()
            paginator = s3.get_paginator('list_objects_v2')
            for page in paginator.paginate(Bucket=bucket):
                for obj in page.get('Contents', []):
                    keys.add(obj['Key'])
            return keys
    except Exception:
        pass
    
    # Metode 3: list_arsip HANYA jika prefiks Database/ (tidak ideal, fallback terakhir)
    try:
        arsip_keys = r2_client.list_arsip()
        # list_arsip hanya mengembalikan arsip harian, jadi tidak bisa dipakai untuk cek Database/
        # Return empty agar tidak menghapus apa-apa
        return set()
    except Exception:
        return set()

def sinkron_sinyal_dari_r2():
    """Hapus sinyal lokal yang sudah tidak ada di R2 (misal disapu via tombol web).
    
    PERBAIKAN v2: hanya menghapus jika kita YAKIN sinyal tidak ada di R2.
    Jika gagal mendeteksi daftar R2, LEBIH AMAN tidak menghapus apa-apa
    daripada menghapus semua sinyal (bug lama).
    """
    try:
        kunci_r2 = _dapatkan_daftar_objek_r2()
        
        # KONSERVATIF: jika tidak bisa mendapatkan daftar R2, SKIP penghapusan
        if not kunci_r2:
            print("⚠️ Tidak bisa mendapatkan daftar objek R2 — sinkronisasi sinyal dilewati (aman: tidak ada sinyal yang dihapus).")
            return True
        
        terhapus = 0
        for i in range(1, 10):
            for pref in ("sinyal_ai_rumus_", "sinyal_top3_rumus_"):
                f_sinyal = os.path.join(DIR_DB, f"{pref}{i}.csv")
                kunci = f"Database/{pref}{i}.csv"
                if os.path.exists(f_sinyal) and kunci not in kunci_r2:
                    try:
                        os.remove(f_sinyal)
                        terhapus += 1
                        print(f"🗑️ {pref}{i}.csv lokal dibuang (tidak ada di R2 — disapu via web).")
                    except Exception:
                        pass
        if terhapus == 0:
            print("✅ Sinyal lokal & R2 selaras.")
        return True
    except Exception as e:
        print(f"⚠️ Sinkron sinyal gagal: {e}")
        return False

# ==========================================
# 🛠️ FUNGSI AUTO-SAVE KE GITHUB (ABADI)
# ==========================================
def auto_save_github():
    print("\n🔄 Memulai pencadangan (Auto-Save) permanen ke GitHub...")
    try:
        subprocess.run(["git", "add", "-A", "Database/"], check=True)
        waktu_sekarang = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        pesan_komit = f"🤖 Bot Update Portofolio: {waktu_sekarang}"
        commit_process = subprocess.run(["git", "commit", "-m", pesan_komit], capture_output=True, text=True)
        if "nothing to commit" in commit_process.stdout or "nothing to commit" in commit_process.stderr:
            print("✅ Data aman. Tidak ada transaksi baru.")
            return
        subprocess.run(["git", "pull", "--rebase", "origin", "main"], capture_output=True, text=True)
        push_process = subprocess.run(["git", "push", "origin", "main"], capture_output=True, text=True)
        if push_process.returncode != 0:
            subprocess.run(["git", "pull", "--rebase", "origin", "main"], capture_output=True, text=True)
            subprocess.run(["git", "push", "origin", "main"], check=True)
        print("🚀 Pencadangan berhasil! Data portofolio Anda abadi.")
    except Exception as e:
        print(f"❌ Gagal melakukan Auto-Save. Error: {e}")

# ==========================================
# 🛠️ FUNGSI INISIALISASI (BRANKAS 3 LAPIS)
# ==========================================
def inisialisasi_database(rumus_id):
    file_porto = os.path.join(DIR_DB, f"portofolio_aktif_rumus_{rumus_id}.csv")
    file_hist = os.path.join(DIR_DB, f"histori_transaksi_rumus_{rumus_id}.csv")
    
    if not os.path.exists(file_porto):
        pd.DataFrame(columns=['Tanggal_Beli', 'Ticker', 'Harga_Beli', 'Lot', 'Total_Modal', 'Target_TP', 'Target_CL', 'Mode_Beli', 'Change_Beli']).to_csv(file_porto, index=False)
        
    if not os.path.exists(file_hist):
        pd.DataFrame(columns=['Tanggal_Beli', 'Tanggal_Jual', 'Ticker', 'Harga_Beli', 'Harga_Jual', 'Status', 'Total_Return_Rp', 'Return_%']).to_csv(file_hist, index=False)
        
    return file_porto, file_hist

def cek_saldo_tersedia(df_porto, df_history=None):
    """Saldo = MODAL_AWAL + profit realized - modal terpasang.
    Profit ikut agar kas > 100jt bisa dideploy (BAGIAN 3.6)."""
    modal = MODAL_AWAL
    if df_history is not None and not df_history.empty and 'Total_Return_Rp' in df_history.columns:
        modal += pd.to_numeric(df_history['Total_Return_Rp'], errors='coerce').fillna(0).sum()
    if df_porto.empty:
        return modal
    return modal - pd.to_numeric(df_porto['Total_Modal'], errors='coerce').fillna(0).sum()

# ==========================================
# 🤖 MESIN EKSEKUSI UTAMA (MODE BSJP)
# ==========================================
# ==========================================
# 🥇 SHADOW PORTO TOP 3 — portofolio virtual per rumus (tanpa uang riil)
# ==========================================
SHADOW_MODAL = 100000000.0  # Rp 100 Juta virtual per Rumus

def inisialisasi_shadow(rumus_id):
    file_porto = os.path.join(DIR_DB, f"shadow_top3_rumus_{rumus_id}.csv")
    file_hist = os.path.join(DIR_DB, f"shadow_top3_history_rumus_{rumus_id}.csv")
    if not os.path.exists(file_porto):
        pd.DataFrame(columns=['Tanggal_Beli', 'Ticker', 'Harga_Beli', 'Lot', 'Total_Modal', 'Target_TP', 'Target_CL', 'Stempel']).to_csv(file_porto, index=False)
    if not os.path.exists(file_hist):
        pd.DataFrame(columns=['Tanggal_Beli', 'Tanggal_Jual', 'Ticker', 'Harga_Beli', 'Harga_Jual', 'Status', 'Total_Return_Rp', 'Return_%']).to_csv(file_hist, index=False)
    return file_porto, file_hist

def shadow_saldo(df_porto, df_history):
    modal = SHADOW_MODAL
    if df_history is not None and not df_history.empty and 'Total_Return_Rp' in df_history.columns:
        modal += pd.to_numeric(df_history['Total_Return_Rp'], errors='coerce').fillna(0).sum()
    if df_porto.empty:
        return modal
    return modal - pd.to_numeric(df_porto['Total_Modal'], errors='coerce').fillna(0).sum()

def jalankan_shadow_top3(now, df_market, is_square_off_time, liquidate, boleh_beli=True, log=print):
    """Evaluasi jual (TP/CL + square-off) lalu beli dari sinyal_top3_rumus_N.csv.
    Uang virtual; mekanika identik bot riil (lot, fee, gate 15%, rem breadth)."""
    tanggal_hari_ini = now.strftime('%Y-%m-%d')
    skala_modal, _, _ = hitung_skala_breadth(df_market)
    for i in range(1, 10):
        file_porto, file_hist = inisialisasi_shadow(i)
        try:
            df_porto = pd.read_csv(file_porto)
            df_history = pd.read_csv(file_hist)
        except Exception as e:
            log(f"⚠️ [SHADOW R{i}] gagal baca file: {e}")
            continue
        porto_baru, history_baru = [], []

        for _, posisi in df_porto.iterrows():
            ticker = posisi['Ticker']
            tgl_beli_saham = str(posisi['Tanggal_Beli']).split()[0]
            try:
                _h = df_market[df_market['Ticker'] == ticker]['Harga (Rp)'].values[0]
                harga_sekarang = float(_h) if pd.notna(_h) and float(_h) > 0 else None
            except Exception:
                harga_sekarang = None

            terjual, status_jual, harga_jual = False, "", 0.0
            if harga_sekarang is None:
                if is_square_off_time or liquidate:
                    harga_jual, _ket = hitung_harga_jual_suspend(posisi, df_market)
                    status_jual = "SHADOW_LIQUIDATE 🧨" if liquidate else "SHADOW_SUSPEND_OFF 🧊"
                    terjual = harga_jual > 0
                if not terjual:
                    porto_baru.append(posisi)
                    continue
            else:
                if is_square_off_time and tgl_beli_saham != tanggal_hari_ini:
                    terjual, status_jual, harga_jual = True, "SHADOW_SQUARE_OFF 🧹", harga_sekarang
                elif harga_sekarang >= posisi['Target_TP']:
                    terjual, status_jual, harga_jual = True, "SHADOW_TP 🎯", harga_sekarang
                elif harga_sekarang <= posisi['Target_CL']:
                    terjual, status_jual, harga_jual = True, "SHADOW_CL ✂️", harga_sekarang

            if terjual:
                if not df_history.empty and ((df_history['Ticker'] == ticker) & (df_history['Tanggal_Beli'] == posisi['Tanggal_Beli'])).any():
                    continue
                modal = float(posisi['Total_Modal'])
                kotor = harga_jual * posisi['Lot'] * 100
                bersih = kotor - (kotor * FEE_JUAL)
                profit_rp = bersih - modal
                profit_pct = (profit_rp / modal) * 100 if modal > 0 else 0.0
                history_baru.append({
                    'Tanggal_Beli': posisi['Tanggal_Beli'], 'Tanggal_Jual': now.strftime("%Y-%m-%d %H:%M"),
                    'Ticker': ticker, 'Harga_Beli': posisi['Harga_Beli'], 'Harga_Jual': harga_jual,
                    'Status': status_jual, 'Total_Return_Rp': round(profit_rp, 2), 'Return_%': round(profit_pct, 2)})
                log(f"🥇 [SHADOW R{i}] JUAL: {ticker} @ Rp {harga_jual:,.0f} | {status_jual} | {profit_pct:+.2f}%")
            else:
                porto_baru.append(posisi)

        df_porto = pd.DataFrame(porto_baru)
        if df_porto.empty:
            df_porto = pd.DataFrame(columns=['Tanggal_Beli', 'Ticker', 'Harga_Beli', 'Lot', 'Total_Modal', 'Target_TP', 'Target_CL', 'Stempel'])
        if history_baru:
            df_history = pd.concat([df_history, pd.DataFrame(history_baru)], ignore_index=True)

        # BELI (virtual) dari sinyal_top3 saat mode jadwal 15:45
        file_sinyal3 = os.path.join(DIR_DB, f"sinyal_top3_rumus_{i}.csv")
        if boleh_beli and os.path.exists(file_sinyal3):
            try:
                df_sinyal3 = pd.read_csv(file_sinyal3)
                if 'Stempel' in df_sinyal3.columns:
                    df_sinyal3 = df_sinyal3[df_sinyal3['Stempel'] == tanggal_hari_ini]
                if df_sinyal3.empty:
                    df_sinyal3 = None
            except Exception:
                df_sinyal3 = None
            if df_sinyal3 is not None:
                saldo = shadow_saldo(df_porto, df_history)
                dimiliki = df_porto['Ticker'].tolist() if not df_porto.empty else []
                sinyal_valid = validasi_sinyal_beli(df_sinyal3, df_market, dimiliki, f"SHADOW R{i}", log=log)
                N = len(sinyal_valid)
                if N > 0:
                    alokasi = (saldo * skala_modal) / N
                    for t, hp, tp_a, cl_a, _chg in sinyal_valid:
                        harga_1lot_fee = (hp * 100) * (1 + FEE_BELI)
                        lot = min(int(alokasi // harga_1lot_fee), int(saldo // harga_1lot_fee))
                        if lot < 1:
                            continue
                        modal_keluar = lot * harga_1lot_fee
                        df_porto = pd.concat([df_porto, pd.DataFrame([{
                            'Tanggal_Beli': now.strftime("%Y-%m-%d %H:%M"), 'Ticker': t, 'Harga_Beli': hp,
                            'Lot': lot, 'Total_Modal': modal_keluar,
                            'Target_TP': tp_a, 'Target_CL': cl_a, 'Stempel': tanggal_hari_ini}])], ignore_index=True)
                        saldo -= modal_keluar
                        log(f"🥇 [SHADOW R{i}] BELI: {t} @ Rp {hp:,.0f} | {lot} Lot (virtual)")
                    os.remove(file_sinyal3)
                    log(f"🔥 [SHADOW R{i}] Kertas top-3 dibakar.")

        df_porto.to_csv(file_porto, index=False)
        df_history.to_csv(file_hist, index=False)
    log("🥇 Shadow Top 3 selesai dievaluasi.")

def jalankan_bot():
    now = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(hours=7)  # WIB (UTC+7): laptop & Cloud pakai jam yang sama
    tanggal_hari_ini = now.strftime('%Y-%m-%d')
    jam_sekarang = now.time()
    jam_square_off = datetime.strptime("15:00", "%H:%M").time()
    
    print(f"[{now.strftime('%H:%M:%S')}] Membangunkan Bot Simulator AI...")

    # ----------------------------------------------------
    # 🔑 DETEKSI MODE: manual / cron / jadwal / beli-only / jual-only / tp-sl-only / liquidate
    # ----------------------------------------------------
    mode = "jadwal" if "--jadwal" in sys.argv[1:] else ("manual" if "--manual" in sys.argv[1:] else "cron")
    tp_sl_only = "--tp-sl-only" in sys.argv[1:] or "--tp-sl-catchup" in sys.argv[1:]
    tp_sl_catchup = "--tp-sl-catchup" in sys.argv[1:]
    if tp_sl_only:
        mode = "cron"
        beli_only = False
    elif "--beli-only" in sys.argv[1:]:
        mode = "manual"
        beli_only = True
    elif "--jual-only" in sys.argv[1:]:
        mode = "manual"
        beli_only = False
    else:
        beli_only = None  # None = perilaku klasik (beli+jual sesuai mode)
    liquidate = "--liquidate" in sys.argv[1:]
    if liquidate:
        print("🧨 MODE LIQUIDATE: SEMUA posisi dijual paksa sekarang (aturan 'beli hari ini tahan' dilewati).")

    # ----------------------------------------------------
    # 😴 GEMBOK AKHIR PEKAN — cron libur total; mode manual tetap
    # boleh membeli karena harga penutupan tidak berubah saat akhir pekan
    # >>> LIQUIDATE BEBAS lewat kapan saja <<<
    # ----------------------------------------------------
    if now.weekday() >= 5 and mode == "cron" and not liquidate:
        print("😴 Akhir pekan terdeteksi. Cron libur — posisi aman sampai Senin.")
        return
    if now.weekday() >= 5 and not liquidate:
        print("🛒 Manual akhir pekan: pembelian harga penutupan terakhir dilayani; evaluasi jual libur sampai Senin.")

    # ----------------------------------------------------
    # 🕒 PEMBAGIAN PENULIS (anti-race): cron vs manual
    # ----------------------------------------------------
    jam_bursa_awal = datetime.strptime("08:45", "%H:%M").time()
    jam_bursa_akhir = datetime.strptime("16:05", "%H:%M").time()
    di_jam_bursa = (jam_bursa_awal <= jam_sekarang <= jam_bursa_akhir) and now.weekday() < 5
    if mode == "cron" and not di_jam_bursa and not liquidate and not tp_sl_catchup:
        print("😴 Mode cron: di luar jam bursa. Penulis malam adalah tombol web — bot tidur.")
        return


    # ----------------------------------------------------
    # ☁️ SINKRON MASUK: tarik state terbaru dari R2
    # ----------------------------------------------------
    r2_ok = sinkron_r2_masuk()

    # ----------------------------------------------------
    # 🔄 JANGAN timpa data milik FEED (hasil_screener, fundamental) dengan R2!
    # Feed = sumber kebenaran data market (dari DATA-CENTER producer).
    # R2 hanya sumber untuk state portfolio/histori/sinyal.
    # ----------------------------------------------------

    # ----------------------------------------------------
    # 🔒 GEMBOK PAGI: SISTEM PENGAMAN ANTI-HILANG DATA
    # ----------------------------------------------------
    if not os.path.exists(FILE_MARKET):
        print("🔒 GEMBOK AKTIF: File hasil_screener.csv tidak ditemukan. Bot menolak beroperasi agar portofolio aman!")
        return
        
    try:
        df_market = pd.read_csv(FILE_MARKET)
        if df_market.empty or 'Ticker' not in df_market.columns or 'Harga (Rp)' not in df_market.columns:
            print("🔒 GEMBOK AKTIF: Data market kosong atau cacat. Bot tidur kembali untuk melindungi data Anda.")
            return
    except Exception as e:
        print(f"🔒 GEMBOK AKTIF: Gagal membaca data market ({e}). Bot tidur kembali.")
        return
    # ----------------------------------------------------

    # ----------------------------------------------------
    # 🧓 GEMBOK DATA BASI: beli boleh malam hari (harga penutupan),
    # tetapi dilarang jika data market berusia > 3 hari
    # ----------------------------------------------------
    try:
        stempel_market = str(df_market['Terakhir Update'].iloc[0])[:10]
        usia_data = (now - datetime.strptime(stempel_market, '%Y-%m-%d')).days
    except Exception:
        usia_data = 0
    mode_beli_aktif = usia_data <= 3
    if not mode_beli_aktif:
        print(f"🔒 GEMBOK DATA BASI AKTIF: data market berusia {usia_data} hari — bot hanya evaluasi jual, tidak membeli.")

    # ----------------------------------------------------
    # 🧹 SINKRON SINYAL: R2 adalah sumber kebenaran
    # Sinyal yang sudah disapu via web (tombol Tab 4) akan
    # ikut dihapus di lokal agar cron tidak membeli diam-diam.
    # PERBAIKAN v2: hanya hapus jika kita YAKIN sinyal tidak ada di R2
    # ----------------------------------------------------
    sinkron_sinyal_dari_r2()

    is_square_off_time = (jam_sekarang >= jam_square_off) and now.weekday() < 5
    if is_square_off_time:
        print("🧹 WAKTU SQUARE OFF / SORE HARI! Evaluasi jual paksa diaktifkan.")

    # >>> MODE PENUH-MANUAL: --jual-only / --beli-only memutus semua otomatisasi.
    # Tidak dipakai cron; dipanggil dari tombol web Tab 4 (BELI/JUAL manual).
    if tp_sl_only:
        is_square_off_time = False
        print("🎯 MODE TP/SL-ONLY: hanya menjual posisi yang menyentuh Target_TP atau Target_CL.")
    elif beli_only is not None:
        is_square_off_time = bool(not beli_only)  # jual-only = square-off aktif; beli-only = mati
        if not beli_only:
            print("🔒 MODE JUAL-ONLY: evaluasi jual saja (TP/CL/square-off), TIDAK ada pembelian.")
        else:
            print("🛒 MODE BELI-ONLY: eksekusi sinyal saja, TIDAK ada penjualan.")

    skala_modal, _, ket_breadth = hitung_skala_breadth(df_market)
    if (mode == "manual" or mode == "jadwal") and not tp_sl_only and beli_only is not False and mode_beli_aktif and not liquidate:
        print(f"🧭 Rejim Pasar BSJP: {ket_breadth}")

    # MENYAPU RUMUS 1 SAMPAI 9
    for i in range(1, 10):
        file_porto, file_hist = inisialisasi_database(i)
        file_sinyal = os.path.join(DIR_DB, f"sinyal_ai_rumus_{i}.csv")
        
        df_porto = pd.read_csv(file_porto)
        df_history = pd.read_csv(file_hist)
        
        porto_baru = []
        history_baru = []
        
# ==========================================
        # FASE A: MODE JUAL (CABUT SAHAM DARI GUDANG)
        # INVARIANT: TP/CL WAJIB menjual kapan pun tersentuh selama jam bursa,
        # meski posisi dibeli hari ini. Aturan "beli hari ini tahan" HANYA berlaku
        # untuk square-off (di bawah, via is_square_off_time).
        # ==========================================
        for idx, posisi in df_porto.iterrows():
            ticker = posisi['Ticker']
            tgl_beli_saham = str(posisi['Tanggal_Beli']).split()[0]

            # Cek apakah ticker masih ada di market
            harga_sekarang = None
            try:
                _h = df_market[df_market['Ticker'] == ticker]['Harga (Rp)'].values[0]
                if pd.notna(_h) and float(_h) > 0:
                    harga_sekarang = float(_h)
            except Exception:
                harga_sekarang = None

            if harga_sekarang is None:
                # Ticker tidak ada / harga tidak valid di feed (suspend/delisting).
                # >>> JUAL-ONLY / LIQUIDATE: jual tetap dieksekusi pakai harga
                # penutupan terakhir dari arsip, agar tombol JUAL SORE benar-benar
                # mengosongkan porto tanpa kecuali.
                if (beli_only is False and not liquidate) or liquidate:
                    harga_jual, ket = hitung_harga_jual_suspend(posisi, df_market)
                    status_jual = "LIQUIDATE SUSPEND 🧨" if liquidate else "SUSPEND_SQUARE_OFF 🧊 (manual)"
                    sudah_ada = False
                    if not df_history.empty:
                        sudah_ada = ((df_history['Ticker'] == ticker) & (df_history['Tanggal_Beli'] == posisi['Tanggal_Beli'])).any()
                    if sudah_ada:
                        print(f"⚠️ [RUMUS {i}] {ticker} (suspend) sudah ada di histori — duplikat dicegah.")
                        continue
                    nilai_jual_kotor = harga_jual * posisi['Lot'] * 100
                    nilai_jual_bersih = nilai_jual_kotor - (nilai_jual_kotor * FEE_JUAL)
                    profit_rp = (nilai_jual_bersih - posisi['Total_Modal']) if harga_jual > 0 else 0.0
                    profit_pct = (profit_rp / posisi['Total_Modal']) * 100 if harga_jual > 0 else 0.0
                    history_baru.append({
                        'Tanggal_Beli': posisi['Tanggal_Beli'],
                        'Tanggal_Jual': now.strftime("%Y-%m-%d %H:%M"),
                        'Ticker': ticker, 'Harga_Beli': posisi['Harga_Beli'], 'Harga_Jual': harga_jual,
                        'Status': status_jual, 'Total_Return_Rp': round(profit_rp, 2),
                        'Return_%': round(profit_pct, 2),
                        'Mode_Beli': posisi.get('Mode_Beli', 'MANUAL'),
                        'Change_Beli': posisi.get('Change_Beli', 0)
                    })
                    print(f"🧊 [RUMUS {i}] JUAL: {ticker} (SUSPEND) @ Rp {harga_jual:,.0f}{ket} | {profit_pct:.2f}%")
                    continue
                # Mode lain (cron / tp-sl-only / beli-only): posisi suspend ditahan,
                # alert Telegram (kirim_telegram.py) yang memberi tahu user.
                porto_baru.append(posisi)
                continue

            # >>> Flow normal: ticker ada → evaluasi TP/CL/square-off/liquidate
            terjual = False
            status_jual = ""
            harga_jual = 0

            # >>> BELI-ONLY: lewati seluruh evaluasi jual (posisi aman)
            if beli_only is True:
                porto_baru.append(posisi)
                continue

            # >>> TP/SL-ONLY: posisi yang belum menyentuh target tetap disimpan.
            # Penjualan sore untuk posisi tersebut dilakukan lewat tombol JUAL di web.
            if tp_sl_only:
                if harga_sekarang >= posisi['Target_TP']:
                    terjual = True
                    status_jual = "TAKE_PROFIT 🎯 (auto TP)"
                    harga_jual = harga_sekarang
                elif harga_sekarang <= posisi['Target_CL']:
                    terjual = True
                    status_jual = "CUT_LOSS ✂️ (auto SL)"
                    harga_jual = harga_sekarang
                else:
                    porto_baru.append(posisi)
                    continue

                sudah_ada = False
                if not df_history.empty:
                    sudah_ada = ((df_history['Ticker'] == ticker) & (df_history['Tanggal_Beli'] == posisi['Tanggal_Beli'])).any()
                if sudah_ada:
                    print(f"⚠️ [RUMUS {i}] {ticker} sudah ada di histori — duplikat TP/SL dicegah.")
                    continue

                nilai_jual_kotor = harga_jual * posisi['Lot'] * 100
                nilai_jual_bersih = nilai_jual_kotor - (nilai_jual_kotor * FEE_JUAL)
                profit_rp = nilai_jual_bersih - posisi['Total_Modal']
                profit_pct = (profit_rp / posisi['Total_Modal']) * 100
                history_baru.append({
                    'Tanggal_Beli': posisi['Tanggal_Beli'],
                    'Tanggal_Jual': now.strftime("%Y-%m-%d %H:%M"),
                    'Ticker': ticker,
                    'Harga_Beli': posisi['Harga_Beli'],
                    'Harga_Jual': harga_jual,
                    'Status': status_jual,
                    'Total_Return_Rp': round(profit_rp, 2),
                    'Return_%': round(profit_pct, 2),
                    'Mode_Beli': posisi.get('Mode_Beli', 'MANUAL'),
                    'Change_Beli': posisi.get('Change_Beli', 0)
                })
                print(f"💰 [RUMUS {i}] JUAL: {ticker} @ Rp {harga_jual} | {status_jual} | {profit_pct:.2f}%")
                continue

            # >>> JUAL-ONLY: tombol manual — aturan 'beli hari ini tahan' DILEWATI.
            # Semua posisi (termasuk yang dibeli hari ini) dievaluasi paksa:
            # TP/CL tersentuh → jual; sisanya square-off (sesuai tombol JUAL).
            if beli_only is False and not liquidate:
                if harga_sekarang >= posisi['Target_TP']:
                    terjual = True; status_jual = "TAKE_PROFIT 🎯 (manual)"; harga_jual = harga_sekarang
                elif harga_sekarang <= posisi['Target_CL']:
                    terjual = True; status_jual = "CUT_LOSS ✂️ (manual)"; harga_jual = harga_sekarang
                else:
                    terjual = True; status_jual = "AUTO_SQUARE_OFF 🧹 (manual)"; harga_jual = harga_sekarang
                if terjual:
                    sudah_ada = False
                    if not df_history.empty:
                        sudah_ada = ((df_history['Ticker'] == ticker) & (df_history['Tanggal_Beli'] == posisi['Tanggal_Beli'])).any()
                    if sudah_ada:
                        print(f"⚠️ [RUMUS {i}] {ticker} sudah ada di histori — duplikat penjualan dicegah.")
                        continue
                    nilai_jual_kotor = harga_jual * posisi['Lot'] * 100
                    nilai_jual_bersih = nilai_jual_kotor - (nilai_jual_kotor * FEE_JUAL)
                    profit_rp = nilai_jual_bersih - posisi['Total_Modal']
                    profit_pct = (profit_rp / posisi['Total_Modal']) * 100
                    history_baru.append({
                        'Tanggal_Beli': posisi['Tanggal_Beli'],
                        'Tanggal_Jual': now.strftime("%Y-%m-%d %H:%M"),
                        'Ticker': ticker, 'Harga_Beli': posisi['Harga_Beli'], 'Harga_Jual': harga_jual,
                        'Status': status_jual, 'Total_Return_Rp': round(profit_rp, 2),
                        'Return_%': round(profit_pct, 2),
                        'Mode_Beli': posisi.get('Mode_Beli', 'MANUAL'),
                        'Change_Beli': posisi.get('Change_Beli', 0)
                    })
                    print(f"💰 [RUMUS {i}] JUAL: {ticker} @ Rp {harga_jual} | {status_jual} | {profit_pct:.2f}%")
                continue

            # >>> LIQUIDATE: jual paksa semua posisi
            if liquidate:
                terjual = True
                status_jual = "LIQUIDATE MANUAL 🧨"
                harga_jual = harga_sekarang
            elif is_square_off_time and tgl_beli_saham != tanggal_hari_ini:
                terjual = True
                status_jual = "AUTO_SQUARE_OFF 🧹"
                harga_jual = harga_sekarang
            elif harga_sekarang >= posisi['Target_TP']:
                terjual = True
                status_jual = "TAKE_PROFIT 🎯"
                harga_jual = harga_sekarang
            elif harga_sekarang <= posisi['Target_CL']:
                terjual = True
                status_jual = "CUT_LOSS ✂️"
                harga_jual = harga_sekarang

            if terjual:
                # >>> ANTI-DUPLIKASI: posisi yang sudah tercatat di histori tidak dicatat lagi
                sudah_ada = False
                if not df_history.empty:
                    sudah_ada = ((df_history['Ticker'] == ticker) & (df_history['Tanggal_Beli'] == posisi['Tanggal_Beli'])).any()
                if sudah_ada:
                    print(f"⚠️ [RUMUS {i}] {ticker} sudah ada di histori — duplikat penjualan dicegah.")
                    continue

                nilai_jual_kotor = harga_jual * posisi['Lot'] * 100
                nilai_jual_bersih = nilai_jual_kotor - (nilai_jual_kotor * FEE_JUAL)
                profit_rp = nilai_jual_bersih - posisi['Total_Modal']
                profit_pct = (profit_rp / posisi['Total_Modal']) * 100
                
                history_baru.append({
                    'Tanggal_Beli': posisi['Tanggal_Beli'],
                    'Tanggal_Jual': now.strftime("%Y-%m-%d %H:%M"),
                    'Ticker': ticker,
                    'Harga_Beli': posisi['Harga_Beli'],
                    'Harga_Jual': harga_jual,
                    'Status': status_jual,
                    'Total_Return_Rp': round(profit_rp, 2),
                    'Return_%': round(profit_pct, 2),
                    'Mode_Beli': posisi.get('Mode_Beli', 'MANUAL'),
                    'Change_Beli': posisi.get('Change_Beli', 0)
                })
                print(f"💰 [RUMUS {i}] JUAL: {ticker} @ Rp {harga_jual} | {status_jual} | {profit_pct:.2f}%")
            else:
                porto_baru.append(posisi)

        df_porto = pd.DataFrame(porto_baru)
        if df_porto.empty:
            df_porto = pd.DataFrame(columns=['Tanggal_Beli', 'Ticker', 'Harga_Beli', 'Lot', 'Total_Modal', 'Target_TP', 'Target_CL', 'Mode_Beli', 'Change_Beli'])
        
        if history_baru:
            df_history = pd.concat([df_history, pd.DataFrame(history_baru)], ignore_index=True)

        # ==========================================
        # FASE B: MODE BELI (MASUKKAN SAHAM KE GUDANG)
        # >>> LIQUIDATE: skip beli agar tidak langsung beli ulang sinyal lama
        # ==========================================
        if (mode == "manual" or mode == "jadwal") and not tp_sl_only and beli_only is not False and mode_beli_aktif and os.path.exists(file_sinyal) and not liquidate:
            saldo_sekarang = cek_saldo_tersedia(df_porto, df_history)
            saham_dimiliki = df_porto['Ticker'].tolist() if not df_porto.empty else []
            jumlah_beli = 0
            try:
                df_sinyal = pd.read_csv(file_sinyal)
                # Mode jadwal: hanya beli sinyal dengan stempel hari ini
                if mode == "jadwal" and 'Stempel' in df_sinyal.columns:
                    tgl_hari_ini = now.strftime('%Y-%m-%d')
                    df_sinyal = df_sinyal[df_sinyal['Stempel'] == tgl_hari_ini]
                    if df_sinyal.empty:
                        print(f"⏭️ [RUMUS {i}] Tidak ada sinyal jadwal hari ini — pembelian dilewati (hasil jual FASE A tetap disimpan).")
                # Pass 1: kumpulkan sinyal valid (gate <15%, guard H+0, TP/CL aktual)
                sinyal_valid = validasi_sinyal_beli(df_sinyal, df_market, saham_dimiliki, f"RUMUS {i}")
                # Pass 2: alokasi dinamis (saldo * skala_breadth) / N, dengan pagar saldo tersisa
                N = len(sinyal_valid)
                if N == 0:
                    print(f"⚠️ [RUMUS {i}] TIDAK ada pembelian — kertas belanja DIPERTAHANKAN.")
                else:
                    alokasi_rencana = (saldo_sekarang * skala_modal) / N
                    for ticker, harga_beli, tp_aktual, cl_aktual, change_beli in sinyal_valid:
                        harga_1_lot_plus_fee = (harga_beli * 100) * (1 + FEE_BELI)
                        lot = int(alokasi_rencana // harga_1_lot_plus_fee)
                        lot = min(lot, int(saldo_sekarang // harga_1_lot_plus_fee))
                        if lot < 1:
                            print(f"   ↳ {ticker}: lot < 1 (alokasi Rp {alokasi_rencana:,.0f}/sinyal tak cukup) — lewati.")
                            continue
                        total_modal_dikeluarkan = lot * harga_1_lot_plus_fee
                        df_porto = pd.concat([df_porto, pd.DataFrame([{
                            'Tanggal_Beli': now.strftime("%Y-%m-%d %H:%M"),
                            'Ticker': ticker,
                            'Harga_Beli': harga_beli,
                            'Lot': lot,
                            'Total_Modal': total_modal_dikeluarkan,
                            'Target_TP': tp_aktual,
                            'Target_CL': cl_aktual,
                            'Mode_Beli': 'JADWAL' if mode == 'jadwal' else 'MANUAL',
                            'Change_Beli': change_beli
                        }])], ignore_index=True)
                        saldo_sekarang -= total_modal_dikeluarkan
                        jumlah_beli += 1
                        print(f"🛒 [RUMUS {i}] BELI: {ticker} @ Rp {harga_beli} | {lot} Lot (alokasi Rp {alokasi_rencana:,.0f}/sinyal)")
                if jumlah_beli > 0:
                    os.remove(file_sinyal)
                    print(f"🔥 [RUMUS {i}] Kertas belanja dibakar ({jumlah_beli} saham dibeli).")
                else:
                    print(f"⚠️ [RUMUS {i}] TIDAK ada pembelian — kertas belanja DIPERTAHANKAN.")
            except Exception as e:
                print(f"⚠️ Gagal membaca sinyal Rumus {i}: {e}")
        elif os.path.exists(file_sinyal):
            if beli_only is False:
                print(f" 📝 [RUMUS {i}] Sinyal antre — mode jual-only, pembelian dilewati.")
            elif not mode_beli_aktif:
                print(f" [RUMUS {i}] Sinyal ditahan (data basi) — akan dieksekusi saat data segar.")

        df_porto.to_csv(file_porto, index=False)
        df_history.to_csv(file_hist, index=False)

    print("✅ Inspeksi 9 Arena selesai.")

    # ----------------------------------------------------
    # 🥇 SHADOW PORTO TOP 3: evaluasi virtual (jual + beli 15:45)
    # Skip pada --beli-only (jual shadow tetap jalan di mode lain)
    # ----------------------------------------------------
    if beli_only is not True:
        try:
            # Beli shadow hanya saat sesi beli (jadwal 15:45 / manual), selaras FASE B riil
            boleh_beli_shadow = (mode in ("jadwal", "manual")) and not tp_sl_only and beli_only is not False and not liquidate and mode_beli_aktif
            jalankan_shadow_top3(now, df_market, is_square_off_time, liquidate, boleh_beli=boleh_beli_shadow)
        except Exception as e:
            print(f"⚠️ Shadow Top 3 gagal (bot riil tetap aman): {e}")

    # ----------------------------------------------------
    # 📲 NOTIFIKASI TELEGRAM — ringkasan jualan otomatis sesi ini
    # (TP/SL otomatis, jual sore, liquidate). Tidak dikirim jika tidak ada jualan.
    # ----------------------------------------------------
    try:
        semua_jual = []
        for i in range(1, 10):
            fp_hist = os.path.join(DIR_DB, f"histori_transaksi_rumus_{i}.csv")
            if not os.path.exists(fp_hist):
                continue
            try:
                h = pd.read_csv(fp_hist)
                j = h[h["Tanggal_Jual"].astype(str) == now.strftime("%Y-%m-%d %H:%M")]
                for _, r in j.iterrows():
                    semua_jual.append((i, r))
            except Exception:
                continue
        if semua_jual:
            tot_rp = sum(float(r["Total_Return_Rp"]) for _, r in semua_jual)
            B = [f"{'🎯' if tot_rp >= 0 else '🩸'} <b>AUTO-SELL</b> — {now.strftime('%d %b %H:%M')} WIB"]
            for i, r in semua_jual[:25]:
                pct = float(r["Return_%"])
                ikon = "🟢" if pct > 0 else "🔴"
                B.append(f"{ikon} R{i} <code>{r['Ticker']}</code> @ {float(r['Harga_Jual']):,.0f} | {r['Status'][:28]} | <b>{pct:+.2f}%</b>")
            if len(semua_jual) > 25:
                B.append(f"... dan {len(semua_jual) - 25} lainnya")
            B.append(f"━━━ Total: <b>Rp {tot_rp:,.0f}</b> ({len(semua_jual)} posisi)")
            try:
                from konfig_situs import TELEGRAM_URL as TG_LINK
                if TG_LINK:
                    B.append(f"📢 {TG_LINK}")
            except Exception:
                pass
            _cfg = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "telegram_config.json")))
            import urllib.request, urllib.parse as _up
            _url = f"https://api.telegram.org/bot{_cfg['BOT_TOKEN']}/sendMessage"
            _data = _up.urlencode({"chat_id": _cfg["CHAT_ID"], "text": "\n".join(B),
                                   "parse_mode": "HTML", "disable_web_page_preview": "true"}).encode()
            with urllib.request.urlopen(urllib.request.Request(_url, data=_data), timeout=30) as resp:
                _resp = json.load(resp)
            print(f"📲 Notifikasi {len(semua_jual)} jualan terkirim: {'OK' if _resp.get('ok') else _resp}")
        else:
            print("📲 Tidak ada jualan sesi ini — notifikasi dilewati.")
    except Exception as e:
        print(f"⚠️ Notifikasi Telegram gagal (bot tetap jalan): {e}")
    
    # ----------------------------------------------------
    # ☁️ SINKRON KELUAR: kirim state terbaru ke R2 (mirror)
    # ----------------------------------------------------
    if r2_ok:
        sinkron_r2_keluar()

    # EKSEKUSI AUTO-SAVE KE GITHUB
    auto_save_github()

if __name__ == "__main__":
    jalankan_bot()
