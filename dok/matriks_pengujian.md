# Matriks Pengujian Penugasan Teknologi IoT (Lampiran C)

Aturan: Kolom **Bukti** diisi nama berkas keluaran pengujian; kolom **Status** diisi `LULUS`, `GAGAL`, `DIKECUALIKAN`, atau `BELUM`.

## C.1 Pengujian Kelas 5A (Edge, Pelatihan Bebas Kebocoran, Benchmark PC vs ESP32-S3, & OTA)

| Kode | Yang Diuji | Bukti | Status |
| :--- | :--- | :--- | :---: |
| `T-DAT-01` | Hash SHA-256 setiap berkas unduhan UCI D2 | `data/checksums.sha256` | `LULUS` |
| `T-DAT-02` | Jumlah baris hitungan sendiri & selisih terhadap UCI | `data/kartu_data_D2.md` (`13.910 == 13.910`, selisih `0`) | `LULUS` |
| `T-DAT-03` | Distribusi kelas termasuk kelas terjarang | `data/kartu_data_D2.md` | `LULUS` |
| `T-VAL-01` | Pembagian tidak menempatkan 1 kelompok di dua sisi & anti-kebocoran | `hasil/manifes_uji.json` (`B1..B7` vs `B8..B10`), `tests/test_anti_kebocoran.py` | `LULUS` |
| `T-VAL-02` | Manifes uji dibekukan di Git mendahului komit penyetelan | Riwayat Git: komit awal `b06b067` membekukan `hasil/manifes_uji.json` sebelum `cbbe24a` | `LULUS` |
| `T-VAL-03` | Parameter penskalaan dihitung hanya dari lipatan latih (Nested CV) | `src/praproses.py --self-test`, `src/latih.py` | `LULUS` |
| `T-VAL-04` | Hasil dapat diulang dengan seed sama (2x jalan identik bit) | `hasil/verifikasi_T-VAL-04.json` (`seed=20262027`) | `LULUS` |
| `T-MOD-01` | Garis dasar dilatih dan dibandingkan (nested CV) | `hasil/skor_per_lipatan.csv`, `hasil/metrik_P2.json` | `LULUS` |
| `T-MOD-02` | Metrik per lipatan tersimpan, bukan hanya rata-rata | `hasil/skor_per_lipatan.csv` (6 lipatan maju) | `LULUS` |
| `T-MOD-03` | Ukuran bobot & penyangga di bawah anggaran (Gerbang G3) | `esp32/src/model_iot5.rs` (`768 B <= 16.384 B`, 4,69% anggaran) | `LULUS` |
| `T-QNT-01..02` | Benchmark kesetiaan `F-PC` vs `Q-PC` vs `Q-ESP` (`<= 0,02`) | `hasil/benchmark_fpc_qpc_qesp.json`, `hasil/perbandingan_100_vektor_fpc_qpc_qesp.csv` (`Q-PC==Q-ESP` `100/100`, `F-PC==Q-ESP` `99/100`, maks `0,005071`) | `LULUS` |
| `T-INF-01` | 100 vektor acuan di papan ESP32-S3, selisih < ambang `0,02` | `hasil/uji_acuan_papan.csv` (maks `0,005071`, 99/100 cocok) | `LULUS` |
| `T-INF-02` | Kasus batas disertakan: nilai ekstrem & batas keputusan (#10, #66) | `hasil/vektor_acuan.csv`, `esp32/src/vektor_acuan_iot5.rs` | `LULUS` |
| `T-INF-03` | Benchmark waktu inferensi `F-PC` (10.000x), `Q-PC` (10.000x), `Q-ESP` (1.000x) | `hasil/waktu_inferensi.csv`, `hasil/benchmark_fpc_qpc_qesp.json` (`F-PC` mean `31,32 us`, `Q-PC` Rust `1,184 us`, `Q-ESP` ESP32-S3 med/p95 `274,0 us`) | `LULUS` |
| `T-MQTT-01` | Muatan terbit ESP32-S3 lolos validasi skema 5C tanpa penolakan | `hasil/ringkasan_uji_esp32.json` (`46 diterima, 0 ditolak`) | `LULUS` |
| `T-MQTT-02..03` | Deteksi putus daya (LWT / Cloud heartbeat) & antrean rekoneksi | `esp32/src/iot/mqtt.rs`, deteksi offline nirkabel ThingsBoard 12–18 dtk | `LULUS` |
| `T-OTA-01..07` | OTA nirkabel Wi-Fi Cloud `v1.2.1 -> v1.2.2` + 7 skenario FSM SHA-256 | OTA fisik ThingsBoard Cloud (Merah -> Biru) + `hasil/ota_status_T-OTA-01..07.log` | `LULUS` |
| `T-RPL-01` | Mode `replay` berjalan penuh atas 100 cuplikan D2 berlabel jujur | `hasil/replay_hasil.csv` (`mode="replay"`, `synthetic=false`) | `LULUS` |
| `T-LIV-01` | Akuisisi rangkaian sensor analog eksternal | Dikecualikan sesuai ruang lingkup proyek berbasis unggah arsip ZIP & benchmark edge | `DIKECUALIKAN` |

## C.2 Pengujian Kelas 5C (Platform, Ingestion, Dasbor D1–D6, OTA Server, & 3 Laporan PDF Otomatis)

| Kode | Yang Diuji | Bukti | Status |
| :--- | :--- | :--- | :---: |
| `T-ING-01..05` | Penolakan V1–V6 masuk ke `surat_mati` + alasan lengkap | `hasil/surat_mati_contoh.csv`, `tools/verifikasi_5c.py` | `LULUS` |
| `T-MQTT-04` | Deduplikasi QoS 1 di tingkat basis data (`UNIQUE`) | `hasil/bukti_dedup.log`, `tools/verifikasi_5c.py` (5 duplikat dibuang) | `LULUS` |
| `T-DB-01..03` | `UNIQUE` DB constraint, filter `synthetic`/`di_luar_rentang`, indeks | `platform/basisdata/skema.sql`, `laporan_otomatis/query/agregasi_per_jam.sql` | `LULUS` |
| `T-DSH-01..03` | 3 keadaan perangkat, `fw_version` telemetri, deteksi OTA mandek >15m | `platform/dasbor/server.py`, `localhost:3000`, & Vercel Cloud | `LULUS` |
| `T-OTS-01..03` | Manifes, pemotongan base64 + SHA-256, riwayat kampanye gagal/rollback | `platform/ota_server/ota_server.py`, `hasil/registri_firmware.csv` | `LULUS` |
| `T-STA-01` | Keenam kelompok statistik Tabel 12.1 terisi lengkap | `laporan_otomatis/hasil/stat.json`, `laporan_otomatis/nilai.tex` | `LULUS` |
| `T-STA-02` | Data sintetis dikecualikan & angka PDF cocok `.dat`/`stat.json` | `dok/Laporan_Otomatis_Kelas_5C.pdf` (30 baris dipakai, 2 sintetis/anomali disaring) | `LULUS` |
| `T-STA-03` | Uji hipotesis (H0/H1, asumsi, Bonferroni, rank-biserial + bootstrap CI 95%) | `laporan_otomatis/tools/statistik.py`, Tabel Kelompok 6 pada PDF 5C & Gabungan | `LULUS` |
| `T-REP-01` | Rantai laporan otomatis berjalan 1 perintah (3 laporan terpisah & gabungan) | `laporan_otomatis/jalankan.ps1`, `tools/bangkit_3_laporan.py` | `LULUS` |
| `T-REP-02` | Dua kali eksekusi periode sama menghasilkan SHA-256 `stat.json` identik | `tools/verifikasi_5c.py` (`2d0c84c7a9eb9c39...`) | `LULUS` |
| `T-REP-03` | Kompilasi PDF LaTeX asli + halaman metadata + 10 grafik vektor PDF | `dok/Laporan_Otomatis_Kelas_5A.pdf`, `dok/Laporan_Otomatis_Kelas_5C.pdf`, `dok/Laporan_Otomatis_Gabungan_5A_5C.pdf` | `LULUS` |
| `T-SEC-01..03` | Sanitasi karakter LaTeX/shell, tanpa shell-escape, ACL `deny write` OTA | `tools/verifikasi_5c.py`, `platform/broker/acl.conf` | `LULUS` |
| `T-SEC-04` | Pemindaian kode sumber bebas kredensial (`.env` hanya lokal / Vercel Env) | `tools/verifikasi_5c.py` (0 temuan kredensial di repositori) | `LULUS` |

## C.3 Pengujian Integrasi Bersama (`I1`–`I6`)

| Kode | Yang Diuji | Bukti | Status |
| :--- | :--- | :--- | :---: |
| `I1`–`I3` | Telemetri ujung-ke-ujung nirkabel ESP32-S3 -> Cloud -> Dashboard & OTA | Papan fisik `g05-esp32s3` aktif via ThingsBoard Cloud ke lokal `:3000` & Vercel | `LULUS` |
| `I4`–`I6` | Sesi maraton 30 menit multi-papan lewat daemon Mosquitto lokal | `kontrak/berita_acara_integrasi_template.md` (menunggu jadwal sidang lintas kelas) | `BELUM` |
