# Matriks Pengujian Penugasan Teknologi IoT (Lampiran C)

Aturan: Kolom **Bukti** diisi nama berkas keluaran pengujian; kolom **Status** diisi `LULUS`, `GAGAL`, atau `BELUM`.

## C.1 Pengujian Kelas 5A

| Kode | Yang Diuji | Bukti | Status |
| :--- | :--- | :--- | :---: |
| `T-DAT-01` | Hash SHA-256 setiap berkas unduhan UCI D2 | `data/checksums.sha256` | `LULUS` |
| `T-DAT-02` | Jumlah baris hitungan sendiri & selisih terhadap UCI | `data/kartu_data_D2.md` (`13.910 == 13.910`) | `LULUS` |
| `T-DAT-03` | Distribusi kelas termasuk kelas terjarang | `data/kartu_data_D2.md` | `LULUS` |
| `T-VAL-01` | Pembagian tidak menempatkan 1 kelompok di dua sisi | `hasil/manifes_uji.json` (`B1..B7` vs `B8..B10`) | `LULUS` |
| `T-VAL-02` | Manifes uji di-commit sebelum commit penyetelan | Belum ada `.git` dengan riwayat commit bertanggal | `BELUM` |
| `T-VAL-03` | Parameter penskalaan dihitung hanya dari lipatan latih | `src/praproses.py --self-test` | `LULUS` |
| `T-VAL-04` | Hasil dapat diulang dengan seed sama (2x jalan identik) | `hasil/verifikasi_T-VAL-04.json` (`seed=20262027`) | `LULUS` |
| `T-MOD-01` | Garis dasar dilatih dan dibandingkan (nested CV) | `hasil/skor_per_lipatan.csv`, `hasil/metrik_P2.json` | `LULUS` |
| `T-MOD-02` | Metrik per lipatan tersimpan, bukan hanya rata-rata | `hasil/skor_per_lipatan.csv` (6 lipatan luar) | `LULUS` |
| `T-MOD-03` | Ukuran bobot & penyangga di bawah anggaran (Gerbang G3) | `esp32/src/model_iot5.rs` (`768 B <= 16.384 B`) | `LULUS` |
| `T-INF-01` | 100 vektor acuan di papan ESP32-S3, selisih < ambang `0,02` | `hasil/uji_acuan_papan.csv` (maks `0,005071`, 99/100 cocok) | `LULUS` |
| `T-INF-02` | Kasus batas disertakan: nilai ekstrem & kelas terjarang | `hasil/vektor_acuan.csv`, `esp32/src/vektor_acuan_iot5.rs` | `LULUS` |
| `T-INF-03` | Waktu inferensi >= 1000 pengulangan (240 MHz, cache panas) | `hasil/waktu_inferensi.csv` (med `274 us`, p95 `274 us`, maks `325 us`) | `LULUS` |
| `T-MQTT-01` | Muatan terbit ESP32-S3 lolos validasi skema 5C tanpa penolakan | `hasil/ringkasan_uji_esp32.json` (`46 diterima, 0 ditolak`) | `LULUS` |
| `T-MQTT-02..06` | Pembatasan laju, LWT broker, sesi 30 menit kontinu | Kode di `esp32/src/iot/mqtt.rs`; uji broker Mosquitto 30m: `BELUM` | `BELUM` |
| `T-OTA-01..07` | 7 skenario OTA + 2 rollback | Uji FSM+SHA-256 di CPU ESP32: `hasil/ota_status_T-OTA-01..07.log`; uji flash A/B lewat broker: `BELUM` | `BELUM` |
| `T-RPL-01` | Mode `replay` berjalan penuh atas 100 cuplikan D2 berlabel | `hasil/replay_hasil.csv` | `LULUS` |
| `T-LIV-01` | Mode `live` membaca sensor fisik; garis dasar & hanyutan terekam | `hasil/live_rekaman.csv` (terbaca `0.0000` karena modul sensor eksternal belum tersambung saat uji USB) | `BELUM` |

## C.2 Pengujian Kelas 5C

| Kode | Yang Diuji | Bukti | Status |
| :--- | :--- | :--- | :---: |
| `T-ING-01..05` | Penolakan V1–V6 masuk ke `surat_mati` + alasan lengkap | `hasil/surat_mati_contoh.csv`, `tools/verifikasi_5c.py` | `LULUS` |
| `T-MQTT-04` | Deduplikasi QoS 1 di tingkat basis data (`UNIQUE`) | `hasil/bukti_dedup.log`, `tools/verifikasi_5c.py` | `LULUS` |
| `T-DB-01..03` | `UNIQUE` DB constraint, filter `synthetic`/`mode`, indeks, kueri | `platform/basisdata/skema.sql`, `laporan_otomatis/query/agregasi_periode.sql` | `LULUS` |
| `T-DSH-01..03` | 3 keadaan perangkat, `fw_version` telemetri, deteksi OTA mandek >15m | `platform/dasbor/server.py` (HTTP 200 `/api/d1-d6`), `tools/verifikasi_5c.py` | `LULUS` |
| `T-OTS-01..03` | Manifes, pemotongan + SHA-256, riwayat kampanye gagal/rollback | `platform/ota_server/ota_server.py`, `hasil/registri_firmware.csv` | `LULUS` |
| `T-STA-01` | Keenam kelompok statistik Tabel 12.1 terisi | `laporan_otomatis/hasil/stat.json` | `LULUS` |
| `T-STA-02` | Angka pada PDF cocok dengan hitungan manual `.dat` | Menunggu kompilasi `pdflatex` (`[PERLU VERIFIKASI]`) | `BELUM` |
| `T-STA-03` | Uji hipotesis (H0/H1, asumsi, Bonferroni, rank-biserial + bootstrap CI 95%) | `laporan_otomatis/tools/statistik.py`, `laporan_otomatis/templat/laporan.tex` | `LULUS` |
| `T-REP-01` | Rantai laporan berjalan dengan satu perintah | `laporan_otomatis/jalankan.ps1` & `jalankan.sh` | `LULUS` |
| `T-REP-02` | Dua kali eksekusi periode sama menghasilkan SHA-256 `stat.json` identik | `tools/verifikasi_5c.py` (`2d0c84c7a9eb9c39...`) | `LULUS` |
| `T-REP-03` | Halaman metadata pada PDF hasil kompilasi | Menunggu `pdflatex` + `gnuplot` (`[PERLU VERIFIKASI]`) | `BELUM` |
| `T-SEC-01..03` | Sanitasi karakter LaTeX/shell, `-no-shell-escape`, ACL `deny write` OTA | `tools/verifikasi_5c.py`, `platform/broker/acl.conf` | `LULUS` |
| `T-SEC-04` | Pemindaian kode sumber bebas kredensial (`.env` lokal wajib dikeluarkan saat zip) | `tools/verifikasi_5c.py` (0 temuan di kode sumber) | `LULUS` |

## C.3 Pengujian Integrasi Bersama (`I1`–`I6`)

| Kode | Yang Diuji | Bukti | Status |
| :--- | :--- | :--- | :---: |
| `I1`–`I6` | Pemeriksaan kontrak M2, sesi 30 menit, kampanye OTA broker, PDF, ketahanan | `kontrak/berita_acara_integrasi_template.md` (menunggu sesi lintas kelas & broker Mosquitto) | `BELUM` |
