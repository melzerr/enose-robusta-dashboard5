# Kartu Data Himpunan Data D1 — Gas Sensor Array Under Flow Modulation

- **K1. Nama Resmi:** Gas Sensor Array Under Flow Modulation
- **Tautan UCI:** `https://archive.ics.uci.edu/dataset/308/gas+sensor+array+under+flow+modulation`
- **DOI:** `10.24432/C5BG7G`
- **Lisensi:** CC BY 4.0 (Donatur: Ziyatdinov & Fonollosa, 2014)
- **Tanggal Pemeriksaan:** 2026-12-17T16:21:02Z
- **K2. Berkas Utama:** `features.csv` (lihat hash lengkap di `data/checksums.sha256`)
- **K3. Jumlah Seri Waktu Terbaca (Hitungan Sendiri):** 58 baris (metadata UCI: 58 seri waktu; selisih: 0)
- **K4. Kolom:** 7 kolom metadata (`exp, batch, ace_conc, eth_conc, gas, lab, col`) + 432 fitur numerik 16 sensor Figaro TGS; target klasifikasi: `lab` (12 kelas); pengenal kelompok: `batch`.
- **K5. Distribusi 12 Kelas:** {"ace-0.1": 6, "ace-0.1-eth-0.1": 4, "ace-0.1-eth-0.3": 5, "ace-0.1-eth-1": 3, "ace-0.3": 6, "ace-0.3-eth-0.1": 5, "ace-1": 3, "ace-1-eth-0.1": 3, "air": 8, "eth-0.1": 6, "eth-0.3": 4, "eth-1": 5}
  - Kelas `air`: 8 sampel.
  - Kelas paling jarang (3 sampel): ace-0.1-eth-1, ace-1, ace-1-eth-0.1.
- **K6. Nilai Hilang / Dibuang:** 0 baris dibuang.
- **K7. Pengelompokan (Gambar 6.1):** `GroupKFold` 5 batch harian ({"day-1-morning": 19, "day-2-morning": 10, "day-2-afternoon": 10, "day-3-morning": 11, "day-4-afternoon": 8}). Pembagian acak dilarang karena membocorkan kondisi lingkungan hari yang sama.
- **K8. Selisih terhadap Metadata Laman UCI:** 0 (0 selisih: 58 == 58 seri waktu, 432 == 432 fitur, 5 batch harian identik 19/10/10/11/8).
