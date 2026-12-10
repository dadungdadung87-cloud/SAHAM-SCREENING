"""Tab 4 — Monitor Bot Simulator, Kurasi Daftar Belanja, & Shadow Porto Top 3."""
import os
import subprocess
import sys
import time
import pandas as pd
import streamlit as st
import r2_client
from services import data_loader as dl


@st.cache_data(ttl=300, show_spinner=False)
def _sedot_porto_r2():
    try:
        return r2_client.download_database()
    except Exception:
        return False


def _jalankan_bot_locked(arg_cmd, spinner_msg, timeout=None):
    perintah = (
        f'exec 200>/tmp/bot_simulator.lock; '
        f'flock -w 120 200 || {{ echo "⏳ Bot sedang sibuk (siklus cron lain) — coba lagi sebentar."; exit 42; }}; '
        f'exec "{sys.executable}" {arg_cmd}'
    )
    with st.spinner(spinner_msg):
        return subprocess.run(["bash", "-c", perintah], capture_output=True, text=True, timeout=timeout)


def render_tab_portofolio():
    _sedot_porto_r2()
    st.markdown("## 🤖 Monitor Bot Simulator")
    st.info("🎯 **Mode terkontrol:** posisi otomatis dijual jika menyentuh Target_TP/Target_CL, dan sisa posisi di-square-off otomatis mulai jam **15:00**. Beli otomatis jam **15:45** (daftar belanja AI + Telegram). 🛒 BELI & 💸 JUAL tersedia untuk aksi manual di luar jadwal.")

    col_beli, col_jual = st.columns(2)
    with col_beli:
        if st.button("🛒 EKSEKUSI BELI Semua Sinyal!", type="primary", use_container_width=True,
                     help="Beli seluruh kertas belanja yang lolos kurasi (alokasi saldo dinamis per rumus). Tidak ada penjualan."):
            try:
                proses = _jalankan_bot_locked("bot_simulator.py --beli-only", "Bot mengeksekusi pembelian dengan harga terakhir...")
                if proses.returncode != 0:
                    st.error("❌ Bot beli gagal dijalankan. Log error:")
                    st.code(proses.stderr, language="bash")
                else:
                    st.success("✅ Pembelian selesai! Log eksekusi:")
                    st.code(proses.stdout[-2500:], language="bash")
                    st.cache_data.clear()
                    time.sleep(1)
                    st.rerun()
            except Exception as e:
                st.error(f"Sistem web gagal memanggil file bot: {e}")

    with col_jual:
        if st.button("💸 JUAL SORE Semua Posisi!", use_container_width=True,
                     help="Menutup semua posisi yang belum tersentuh TP/SL (saham suspend ikut dijual @ harga penutupan terakhir). Tidak ada pembelian."):
            try:
                proses = _jalankan_bot_locked("bot_simulator.py --jual-only", "Bot mengeksekusi penjualan (TP/CL/square-off)...")
                if proses.returncode != 0:
                    st.error("❌ Bot jual gagal dijalankan. Log error:")
                    st.code(proses.stderr, language="bash")
                else:
                    st.success("✅ Jual sore selesai! Log eksekusi:")
                    st.code(proses.stdout[-2500:], language="bash")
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
                try:
                    hasil_reset = _jalankan_bot_locked("reset_porto.py --yes", "Mengarsipkan & mereset 9 arena...", timeout=120)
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
                ok = r2_client.upload_database()
            if ok:
                st.success("✅ Portofolio, histori & sinyal AMAN di R2!")
            else:
                st.error("❌ Gagal backup ke R2.")
    with col_restore:
        if st.button("⬇️ Tarik Portofolio dari R2", use_container_width=True):
            with st.spinner("Menarik data portofolio terbaru dari R2..."):
                ok = r2_client.download_database()
            if ok:
                st.success("✅ Data portofolio terbaru berhasil ditarik!")
                st.cache_data.clear()
                time.sleep(1)
                st.rerun()
            else:
                st.error("❌ Gagal menarik dari R2.")

    st.markdown("---")
    st.markdown("### 🗑️ Kurasi Daftar Belanja")
    st.caption("Buang kertas belanja yang tidak ingin Anda beli — terhapus di web DAN di R2, sehingga cron laptop & tombol Eksekusi tidak akan menyentuhnya. Posisi yang sudah dibeli TIDAK tersentuh.")
    if st.session_state.get("konfirmasi_sapu_sinyal"):
        st.warning("⚠️ Seluruh daftar belanja di 9 arena akan dihapus (lokal & R2). Lanjutkan?")
        col_ya, col_batal = st.columns(2)
        with col_ya:
            if st.button("✅ YA, SAPU BERSIH SEMUA", type="primary", key="sapu_ya"):
                terhapus = 0
                for i in range(1, 10):
                    for pref in ("sinyal_ai_rumus_", "sinyal_top3_rumus_"):
                        f_local = f"Database/{pref}{i}.csv"
                        if os.path.exists(f_local):
                            try:
                                os.remove(f_local)
                                terhapus += 1
                            except Exception:
                                pass
                        try:
                            r2_client.hapus_objek(f"Database/{pref}{i}.csv")
                        except Exception:
                            pass
                st.session_state["konfirmasi_sapu_sinyal"] = False
                st.success(f"🧹 Selesai: {terhapus} file lokal dibuang + seluruh objek sinyal di R2 dihapus.")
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
    file_sinyal = f"Database/sinyal_ai_rumus_{nomor_rumus}.csv"
    modal_awal = 100000000.0

    df_porto = dl.muat_portofolio_arena(nomor_rumus)
    df_hist = dl.muat_histori_arena(nomor_rumus)

    total_profit_rp = df_hist['Total_Return_Rp'].sum() if not df_hist.empty and 'Total_Return_Rp' in df_hist.columns else 0
    modal_terpakai = df_porto['Total_Modal'].sum() if not df_porto.empty and 'Total_Modal' in df_porto.columns else 0
    saldo_saat_ini = modal_awal + total_profit_rp - modal_terpakai
    total_aset = saldo_saat_ini + modal_terpakai

    total_trade = len(df_hist)
    win_trade = loss_trade = be_trade = 0
    winrate = profit_factor = avg_return = 0.0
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
        st.metric(label="📈 Realized Profit/Loss", value=f"Rp {total_profit_rp:,.0f}".replace(",", "."),
                  delta=f"{tanda} Rp {abs(total_profit_rp):,.0f}".replace(",", "."), delta_color="normal")
    with col4:
        st.metric(label="🎯 Winrate AI", value=f"{winrate:.1f}%",
                  delta=f"✅ {win_trade} Win | ❌ {loss_trade} Loss | ➖ {be_trade} BE", delta_color="off")

    m1, m2 = st.columns(2)
    with m1:
        st.metric(label="⚖️ Profit Factor (ideal > 1.5)", value="∞" if profit_factor == float('inf') else f"{profit_factor:.2f}")
    with m2:
        st.metric(label="📊 Rata-rata Return/Trade", value=f"{avg_return:.2f}%")

    st.markdown("---")
    sub1, sub2, sub3 = st.tabs(["📝 Sinyal Antrean", "🟢 Lapis 1: Portofolio Aktif", "📚 Lapis 2: Histori Transaksi"])
    with sub1:
        if os.path.exists(file_sinyal):
            st.success("🔥 Sinyal AI (Kertas Belanja) diterima! Tunggu Anda menekan tombol 🛒 **EKSEKUSI BELI** di atas atau jadwal otomatis 15:45.")
            st.dataframe(dl.muat_sinyal_arena(nomor_rumus), use_container_width=True, hide_index=True)
        else:
            st.info(f"KOSONG. Belum ada sinyal masuk untuk {pilihan_arena}, atau bot sudah membelinya dan membakar kertas belanja.")

    with sub2:
        if not df_porto.empty:
            df_pt = df_porto.copy()
            for c in ['Harga_Beli', 'Target_TP', 'Target_CL', 'Total_Modal']:
                if c in df_pt.columns:
                    df_pt[c] = df_pt[c].apply(lambda x: f"Rp {x:,.0f}".replace(",", "."))
            st.dataframe(df_pt, use_container_width=True, hide_index=True)
        else:
            st.info("📦 Gudang kosong. Belum ada saham yang dibeli atau semua sudah terjual (Masuk ke Lapis 2).")

    with sub3:
        if not df_hist.empty:
            def warnai_profit(val):
                if isinstance(val, (int, float)):
                    return 'background-color: #166534' if val > 0 else ('background-color: #991b1b' if val < 0 else '')
                return ''
            df_ht = df_hist.sort_values(by='Tanggal_Jual', ascending=False).reset_index(drop=True) if 'Tanggal_Jual' in df_hist.columns else df_hist.copy()
            styler = df_ht.style
            kw = [c for c in ['Total_Return_Rp', 'Return_%'] if c in df_ht.columns]
            if kw:
                styler = styler.map(warnai_profit, subset=kw) if hasattr(styler, "map") else styler.applymap(warnai_profit, subset=kw)
            fmt = {c: f for c, f in [('Harga_Beli', "Rp {:,.0f}"), ('Harga_Jual', "Rp {:,.0f}"), ('Total_Return_Rp', "Rp {:,.0f}"), ('Return_%', "{:.2f}%")] if c in df_ht.columns}
            st.dataframe(styler.format(fmt), use_container_width=True, hide_index=True)
        else:
            st.info(f"📭 Belum ada riwayat penjualan saham untuk {pilihan_arena}.")

    st.markdown("---")
    st.markdown(f"### 🥇 PORTO TOP 3 SAHAM — {pilihan_arena} (SHADOW, virtual)")
    st.caption("Re-filter AI: 3 terbaik dari Top 5. Simulasi murni dengan modal virtual Rp100 Juta — tanpa dana riil.")

    f_sp = f"Database/shadow_top3_rumus_{nomor_rumus}.csv"
    f_sh = f"Database/shadow_top3_history_rumus_{nomor_rumus}.csv"
    try:
        df_sp = pd.read_csv(f_sp) if os.path.exists(f_sp) else pd.DataFrame()
        df_sh = pd.read_csv(f_sh) if os.path.exists(f_sh) else pd.DataFrame()
    except Exception:
        df_sp, df_sh = pd.DataFrame(), pd.DataFrame()

    shadow_profit_rp = df_sh['Total_Return_Rp'].sum() if (not df_sh.empty and 'Total_Return_Rp' in df_sh.columns) else 0
    shadow_modal = df_sp['Total_Modal'].sum() if (not df_sp.empty and 'Total_Modal' in df_sp.columns) else 0
    shadow_saldo = modal_awal + shadow_profit_rp - shadow_modal
    shadow_aset = shadow_saldo + shadow_modal
    shadow_trades = len(df_sh)
    shadow_win = int((df_sh['Return_%'] > 0).sum()) if shadow_trades else 0

    sc1, sc2, sc3, sc4 = st.columns(4)
    sc1.metric(label="🥇 Aset Shadow (Kas + Saham)", value=f"Rp {shadow_aset:,.0f}".replace(",", "."))
    sc2.metric(label="💵 Kas Virtual", value=f"Rp {shadow_saldo:,.0f}".replace(",", "."))
    tanda_s = "+" if shadow_profit_rp >= 0 else "-"
    sc3.metric(label="📈 Shadow Realized P/L", value=f"Rp {shadow_profit_rp:,.0f}".replace(",", "."),
               delta=f"{tanda_s} Rp {abs(shadow_profit_rp):,.0f}".replace(",", "."), delta_color="normal")
    sc4.metric(label="🎯 Shadow Winrate", value=f"{(shadow_win / shadow_trades * 100) if shadow_trades else 0:.1f}%",
               delta=f"{shadow_trades} trade", delta_color="off")

    pl5_pct = total_profit_rp / modal_awal * 100
    pl3_pct = shadow_profit_rp / modal_awal * 100
    pemenang = "🥇 TOP 3 unggul" if pl3_pct > pl5_pct else ("💼 TOP 5 unggul" if pl5_pct > pl3_pct else "⚖️ Imbang")
    b5, b3, bw = st.columns(3)
    b5.metric(label="💼 Profit Top 5 (Riil)", value=f"{pl5_pct:+.2f}%", delta=f"Rp {total_profit_rp:,.0f}".replace(",", "."))
    b3.metric(label="🥇 Profit Top 3 (Shadow)", value=f"{pl3_pct:+.2f}%", delta=f"Rp {shadow_profit_rp:,.0f}".replace(",", "."))
    bw.metric(label="⚔️ Status A/B Test", value=pemenang, delta=f"selisih {abs(pl3_pct - pl5_pct):.2f}%", delta_color="off")

    sub_s1, sub_s2 = st.tabs(["🟢 Posisi Shadow Aktif", "📚 Histori Shadow"])
    with sub_s1:
        if not df_sp.empty:
            st.dataframe(df_sp, use_container_width=True, hide_index=True)
        else:
            st.info("📦 Belum ada posisi shadow. Beli virtual pertama terjadi jam 15:45 setelah sidang AI.")
    with sub_s2:
        if not df_sh.empty:
            df_sh_t = df_sh.sort_values(by='Tanggal_Jual', ascending=False).reset_index(drop=True) if 'Tanggal_Jual' in df_sh.columns else df_sh
            st.dataframe(df_sh_t, use_container_width=True, hide_index=True)
        else:
            st.info("📭 Belum ada histori shadow (muncul setelah posisi virtual terjual via TP/CL/square-off).")
