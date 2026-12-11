#!/usr/bin/env bash
# ==========================================
# 🎫 UPDATE TOKEN STOCKBIT (1-KLIK DESKTOP)
# Pastikan Thorium CDP aktif -> ambil token -> sinkron ke DATA-CENTER & WEB-SCREENING -> uji exodus.
# ==========================================
set -u
BASE="/home/kaltaraid/Documents/SAHAM-SCREENING"
THORIUM_SH="/home/kaltaraid/Documents/BOT/stockbit-team/thorium-bot.sh"
PORT=9223

cd "$BASE" || exit 1

echo "=========================================="
echo "🔑 Update Token Stockbit — $(date '+%d %b %Y %H:%M WIB')"
echo "=========================================="

# 1. Pastikan Thorium berjalan dengan CDP port 9223 & tab Stockbit terbuka
if ! curl -s --max-time 2 "http://127.0.0.1:${PORT}/json/version" >/dev/null; then
    if [ -x "$THORIUM_SH" ]; then
        echo "🌐 Menyalakan Thorium Bot (port $PORT)..."
        "$THORIUM_SH" "https://stockbit.com/#/portfolio" || true
        sleep 5
    fi
elif ! curl -s --max-time 2 "http://127.0.0.1:${PORT}/json" | grep -qi "stockbit"; then
    if [ -x "$THORIUM_SH" ]; then
        echo "🌐 Membuka tab Stockbit di Thorium..."
        "$THORIUM_SH" "https://stockbit.com/#/portfolio" || true
        sleep 5
    fi
fi

# 2. Ambil token terbaru via CDP (fallback HAR jika CDP gagal)
echo "📡 Mengambil token terbaru dari browser..."
./.venv/bin/python ambil_token_cdp.py
RC_CDP=$?
if [ "$RC_CDP" -ne 0 ] && [ "$RC_CDP" -ne 3 ]; then
    echo "⚠️ CDP belum berhasil (kode $RC_CDP) — mencoba fallback HAR ~/Downloads..."
    ./.venv/bin/python ambil_token.py || true
fi

# 3. Sinkron ke semua konsumen & uji API exodus
echo "🔁 Sinkronisasi & uji koneksi Stockbit Exodus..."
OUT_TEST=$(./.venv/bin/python jaga_token.py --test 2>&1)
RC_TEST=$?
echo "$OUT_TEST"

RINGKAS=$(echo "$OUT_TEST" | grep -E "token OK|uji exodus|Token Stockbit MATI" | tail -n 2 | tr '\n' ' ')
if command -v notify-send >/dev/null 2>&1; then
    if [ "$RC_TEST" -eq 0 ] && echo "$OUT_TEST" | grep -q "token OK"; then
        notify-send -i dialog-information "Token Stockbit Diperbarui" "${RINGKAS:-Token aktif & tersinkron.}"
    else
        notify-send -i dialog-warning "Update Token Stockbit" "${RINGKAS:-Cek login Stockbit di Thorium.}"
    fi
fi

echo "=========================================="
if [ -t 0 ]; then
    read -r -t 15 -p "✅ Selesai! Tekan Enter untuk menutup (otomatis 15 dtk)..." || true
fi
exit "$RC_TEST"
