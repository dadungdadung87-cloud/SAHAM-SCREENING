"""Unit test regresi untuk komponen inti SAHAM-SCREENING (tanpa jaringan/R2)."""
import os
import sys
import tempfile
import unittest
from unittest.mock import patch
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import bot_simulator as bs
import buat_halaman_saham as bhs
import jembatan_opencode as jo
import sidang_lib
from services import alpha_features as af


class TestSidangLib(unittest.TestCase):
    def _sample_market(self):
        return pd.DataFrame([
            {
                "Ticker": "HI18", "Harga (Rp)": 500.0, "Volume": 90000, "Change (%)": 18.0, "Total Score": 9,
                "Tekanan Bandar": "Dominan Beli (Hajar Kanan)", "Fase Siklus Bandar": "Mark-Up (Fase Pesta)",
                "Kondisi Supply": "Kering", "Kekuatan A/D": "Akumulasi Pro (Smart Money)", "Vol Breakout": "Tembus MA20",
                "Pola Candle": "Marubozu (Strong Bullish)", "Pola Sisir": "spike 12H", "Sinyal Cuci Barang": "Normal",
                "MACD": "Strong Bullish", "Posisi VWAP": "Di Atas VWAP (Kuat)", "Support": 450.0, "Resistance": 550.0,
                "Harga MA20": 460.0, "Terakhir Update": "2026-12-11 15:45",
            },
            {
                "Ticker": "OK10", "Harga (Rp)": 400.0, "Volume": 80000, "Change (%)": 10.0, "Total Score": 8,
                "Tekanan Bandar": "Dominan Beli (Hajar Kanan)", "Fase Siklus Bandar": "Mark-Up (Fase Pesta)",
                "Kondisi Supply": "Kering", "Kekuatan A/D": "Akumulasi Pro (Smart Money)", "Vol Breakout": "Tembus MA20",
                "Pola Candle": "Marubozu (Strong Bullish)", "Pola Sisir": "spike 12H", "Sinyal Cuci Barang": "Normal",
                "MACD": "Strong Bullish", "Posisi VWAP": "Di Atas VWAP (Kuat)", "Support": 360.0, "Resistance": 440.0,
                "Harga MA20": 370.0, "Terakhir Update": "2026-12-11 15:45",
            },
            {
                "Ticker": "BEKU", "Harga (Rp)": 100.0, "Volume": 0, "Change (%)": 0.0, "Total Score": 9,
                "Tekanan Bandar": "Dominan Beli (Hajar Kanan)", "Fase Siklus Bandar": "Mark-Up (Fase Pesta)",
                "Kondisi Supply": "Kering", "Kekuatan A/D": "Akumulasi Pro (Smart Money)", "Vol Breakout": "Tembus MA20",
                "Pola Candle": "Marubozu (Strong Bullish)", "Pola Sisir": "spike 12H", "Sinyal Cuci Barang": "Normal",
                "MACD": "Strong Bullish", "Posisi VWAP": "Di Atas VWAP (Kuat)", "Support": 100.0, "Resistance": 100.0,
                "Harga MA20": 100.0, "Terakhir Update": "2026-12-11 15:45",
            },
        ])

    def test_hitung_rumus_filters_beku_and_returns_9_keys(self):
        df = self._sample_market()
        res = sidang_lib.hitung_rumus(df, momentum_30m={"HI18": (10.0, 450), "OK10": (10.0, 360), "BEKU": (10.0, 90)})
        self.assertEqual(set(res.keys()), set(range(1, 10)))
        for i in range(1, 10):
            self.assertNotIn("BEKU", res[i]["Ticker"].tolist())
        self.assertIn("OK10", res[1]["Ticker"].tolist())

    def test_jalankan_sidang_n0_no_unpack_error_and_prefilter_15pct(self):
        df = self._sample_market()
        daftar = sidang_lib.hitung_rumus(df, momentum_30m={"HI18": (10.0, 450), "OK10": (10.0, 360)})
        # Make R2 empty so n == 0 branch is exercised
        daftar[2] = df.iloc[0:0].copy()
        with tempfile.TemporaryDirectory() as tmpd, \
             patch.object(sidang_lib, "DIR_DB", tmpd), \
             patch.object(sidang_lib, "radar_model_gemini_cepat", return_value=["dummy-model"]), \
             patch("r2_client.upload_arsip", return_value=True):
            k5, k3, err = sidang_lib.jalankan_sidang(daftar, df, "dummy", log=lambda *_: None, mode_tulis=True)
            self.assertIsNone(err)
            self.assertEqual(k5["RUMUS 2"], ["", "", "", "", ""])
            self.assertEqual(k3["RUMUS 2"], [])
            for r_idx in range(1, 10):
                self.assertNotIn("HI18", k5[f"RUMUS {r_idx}"])
            s1 = pd.read_csv(os.path.join(tmpd, "sinyal_ai_rumus_1.csv"))
            self.assertEqual(s1["Ticker"].tolist(), ["OK10"])
            self.assertEqual(float(s1["Harga_Sinyal"].iloc[0]), 400.0)


class TestBotSimulatorRules(unittest.TestCase):
    def test_hitung_skala_breadth(self):
        s_bull, _, _ = bs.hitung_skala_breadth(pd.DataFrame({"Change (%)": [1.0, 2.0, -1.0]}))
        s_bear, _, _ = bs.hitung_skala_breadth(pd.DataFrame({"Change (%)": [1.0, -1.0, -2.0, -3.0]}))
        s_sbear, _, _ = bs.hitung_skala_breadth(pd.DataFrame({"Change (%)": [1.0, -1.0, -2.0, -3.0, -4.0]}))
        self.assertEqual(s_bull, 1.0)
        self.assertEqual(s_bear, 0.50)
        self.assertEqual(s_sbear, 0.25)

    def test_validasi_sinyal_beli_gates_and_recalculation(self):
        df_mkt = pd.DataFrame([
            {"Ticker": "GOOD", "Harga (Rp)": 1010.0, "Change (%)": 14.5},
            {"Ticker": "PUCK", "Harga (Rp)": 500.0, "Change (%)": 15.0},
            {"Ticker": "DROP", "Harga (Rp)": 980.0, "Change (%)": 5.0},
            {"Ticker": "OWND", "Harga (Rp)": 200.0, "Change (%)": 4.0},
            {"Ticker": "ZERO", "Harga (Rp)": 0.0, "Change (%)": 0.0},
        ])
        df_sig = pd.DataFrame([
            {"Ticker": "GOOD", "Harga_Sinyal": 1000.0, "Target_TP": 1050, "Target_CL": 970},
            {"Ticker": "PUCK", "Harga_Sinyal": 500.0, "Target_TP": 525, "Target_CL": 485},
            {"Ticker": "DROP", "Harga_Sinyal": 1000.0, "Target_TP": 1050, "Target_CL": 970},
            {"Ticker": "OWND", "Harga_Sinyal": 200.0, "Target_TP": 210, "Target_CL": 194},
            {"Ticker": "ZERO", "Harga_Sinyal": 100.0, "Target_TP": 105, "Target_CL": 97},
            {"Ticker": "MISS", "Harga_Sinyal": 300.0, "Target_TP": 315, "Target_CL": 291},
        ])
        valid = bs.validasi_sinyal_beli(df_sig, df_mkt, ["OWND"], "TEST", log=lambda *_: None)
        self.assertEqual(len(valid), 1)
        tk, hb, tp, cl, chg = valid[0]
        self.assertEqual(tk, "GOOD")
        self.assertEqual(hb, 1010.0)
        self.assertEqual(tp, int(round(1010.0 * 1.05)))
        self.assertEqual(cl, int(round(1010.0 * 0.97)))
        self.assertEqual(chg, 14.5)


class TestAlphaFeaturesAndHelpers(unittest.TestCase):
    def test_premarket_gap_scanner(self):
        df = pd.DataFrame([
            {"Ticker": "BBCA", "Harga (Rp)": 9000, "Change (%)": 3.0, "Status Gap": "Gap Up (+2.5%)"},
            {"Ticker": "BBRI", "Harga (Rp)": 4500, "Change (%)": -2.5, "Status Gap": "Gap Down (-3.1%)"},
            {"Ticker": "TLKM", "Harga (Rp)": 3000, "Change (%)": 0.5, "Status Gap": "Normal (+0.5%)"},
        ])
        res = af.premarket_gap_scanner(df, threshold_pct=2.0)
        self.assertEqual(res["gap_up"]["Ticker"].tolist(), ["BBCA"])
        self.assertEqual(res["gap_down"]["Ticker"].tolist(), ["BBRI"])

    def test_market_breadth_and_position_sizing(self):
        mb = af.market_breadth(pd.DataFrame({"Change (%)": [2.0, 1.0, -1.0, 0.0]}))
        self.assertEqual((mb["advance"], mb["decline"], mb["unchanged"]), (2, 1, 1))
        ps = af.position_sizing(100_000_000, 2.0, 1000, 50)
        self.assertEqual(ps["lot"], 400)

    def test_buat_halaman_saham_prioritaskan_ticker(self):
        with tempfile.TemporaryDirectory() as tmpd:
            old_f = os.path.join(tmpd, "AAAA.html")
            fresh_f = os.path.join(tmpd, "BBBB.html")
            open(old_f, "w").write("x")
            open(fresh_f, "w").write("x")
            now_ts = 1_800_000_000.0
            os.utime(old_f, (now_ts - 10 * 86400, now_ts - 10 * 86400))
            os.utime(fresh_f, (now_ts - 3600, now_ts - 3600))
            antrean = bhs.prioritaskan_ticker(
                ["BBBB", "AAAA", "CCCC", "INVALID1", "CCCC"],
                out_dir=tmpd, ttl_detik=6 * 86400, now_ts=now_ts,
            )
            # Missing CCCC first, then stale AAAA, then fresh BBBB (perlu=False)
            self.assertEqual(antrean, [("CCCC", True), ("AAAA", True), ("BBBB", False)])

    def test_jembatan_status_porto_no_crash(self):
        with tempfile.TemporaryDirectory() as tmpd, \
             patch.object(jo, "BASE", tmpd), \
             patch.object(jo, "kirim") as mock_kirim:
            os.makedirs(os.path.join(tmpd, "Database"))
            pd.DataFrame([{"Ticker": "BBCA", "Total_Modal": 5000000}]).to_csv(
                os.path.join(tmpd, "Database", "portofolio_aktif_rumus_1.csv"), index=False)
            pd.DataFrame([{"Ticker": "BBRI", "Total_Return_Rp": 250000}]).to_csv(
                os.path.join(tmpd, "Database", "histori_transaksi_rumus_1.csv"), index=False)
            pd.DataFrame([{"Ticker": "TLKM", "Total_Return_Rp": 100000}]).to_csv(
                os.path.join(tmpd, "Database", "shadow_top3_history_rumus_1.csv"), index=False)
            jo.status_porto("tok", 123)
            msg = mock_kirim.call_args[0][2]
            self.assertIn("5,000,000", msg)
            self.assertIn("250,000", msg)
            self.assertIn("SHADOW TOP3", msg)
            self.assertIn("100,000", msg)


if __name__ == "__main__":
    unittest.main()
