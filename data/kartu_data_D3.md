# Kartu Data Himpunan Data D3 — Gas Sensor Array Under Dynamic Gas Mixtures

- **K1. Nama Resmi:** Gas Sensor Array Under Dynamic Gas Mixtures
- **Tautan UCI:** `https://archive.ics.uci.edu/dataset/322/gas+sensor+array+under+dynamic+gas+mixtures`
- **DOI:** `10.24432/C5WP4C`
- **Lisensi:** CC BY 4.0 (Donatur: Fonollosa, 2015)
- **Tanggal Pemeriksaan:** 2026-12-17T16:35:56Z
- **K2. Arsip & SHA-256:** `gas_sensor_array_under_dynamic_gas_mixtures.zip` (`8b6323b801363e11343ba1a5a7718e76666b715e753b3a40dbdfd1838d953fe7`)
- **K3. Jumlah Baris Terbaca (Hitungan Sendiri):** 8,386,765 baris ({"ethylene_CO.txt": 4208261, "ethylene_methane.txt": 4178504}) — Metadata UCI: 4.178.504 baris (selisih: 4,208,261).
- **K4. Kolom:** 19 kolom (`time_s`, `CO_ppm`, `ethylene_ppm`, 16 kanal Figaro TGS); konversi resistansi $k\Omega = 40000/S_i$; diekstrak menjadi 4208 jendela waktu 10 detik × 32 fitur (16 rerata + 16 transien delta).
- **K5. Sebaran Target (ethylene_CO.txt):** Ethylene mean=5.32 ppm (max=20.0), CO mean=127.63 ppm (max=533.3).
- **K6. Baris Dibaca & Dibuang (ethylene_CO.txt):** dibaca=4,208,261, dibuang=0.
- **K7. Protokol Pembagian (Gambar 6.1):** Kampanye dipisah (tidak digabung acak). Pembagian blok waktu berurutan dengan **jeda dibuang = 6 jendela (60 detik >= 1 panjang jendela 10 detik)**.
- **K8. Selisih Metadata Laman:** 4,208,261 baris.
