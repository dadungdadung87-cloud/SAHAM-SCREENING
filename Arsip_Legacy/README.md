# Arsip Skrip Legacy (Non-Aktif)

Folder ini menyimpan skrip lama yang sudah digantikan atau tidak lagi dipanggil oleh cron maupun `app.py`:

- `update_data.py` — Penarik data versi lama (digantikan oleh producer tunggal `/home/kaltaraid/Documents/DATA-CENTER/update_data.py`).
- `sidang_sore.py` & `kirim_telegram_sore.py` — Sesi sidang & Telegram sore 16:00 yang sudah dihapus dari `jalankan_bot.sh` (kini sesi tunggal harian 15:45).
- `beli_jadwal.py` — Wrapper lama (digantikan oleh `bot_simulator.py --jadwal`).
- `mesin_ai.py` — Helper Groq / `Arsip_Data_Saham` versi lama (tidak diimpor di modul mana pun).
- `update_akuisisi.py` & `generate_keywords.py` — Pemindai RSS & generator keyword lama (tidak dipanggil cron; `Konfigurasi/RENCANA_AKUISISI.txt` & `DALAM_AKUISISI.txt` sudah tersedia).
