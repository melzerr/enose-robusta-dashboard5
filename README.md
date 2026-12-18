# Sistem IoT Terintegrasi untuk Inferensi Sensor Gas (Teknologi IoT — Kelas 5A & 5C)

Repositori penugasan kolaboratif Mata Kuliah Teknologi IoT, Departemen Teknik Instrumentasi, Institut Teknologi Sepuluh Nopember (Dosen Pengampu: Ahmad Radhy, S.Si., M.Si).

---

## 1. Identitas Kelompok & Pembagian Kerja Sebenarnya
- **Kelas:** `[ISI: 5A / 5C]`
- **Nomor Kelompok:** `[ISI]`
- **Daftar Anggota & Pembagian Kerja Sebenarnya:**
  - `[ISI NAMA — NRP]`: `[ISI pekerjaan aktual]`

## 2. Perintah Tunggal Build, Uji, & Pembangkitan Laporan
- **Pipa pelatihan Kelas 5A (P2/D2 *Nested CV*, ekspor bobot `int8`, 100 vektor acuan):**
  ```powershell
  python src/muat.py --dataset D2 --data-dir data/raw/D2 --out-md data/kartu_data_D2.md --checksums data/checksums.sha256
  python src/praproses.py --self-test
  python src/latih.py --dataset D2 --data-dir data/raw/D2 --out-dir hasil --seed 20262027
  python tools/ekspor_bobot.py --model hasil/model_P2.json --out esp32/src/model_iot5.rs --max-bytes 16384
  python tools/buat_vektor_acuan.py --model hasil/model_P2.json --data-dir data/raw/D2 --count 100 --out-csv hasil/vektor_acuan.csv --out-rs esp32/src/vektor_acuan_iot5.rs
  ```
- **Build, flash, & tangkap bukti pengujian papan fisik ESP32-S3 (`COM6`):**
  ```powershell
  cd esp32; cargo build --release --offline
  espflash flash --port COM6 --partition-table partisi.csv target\xtensa-esp32s3-none-elf\release\esp32-coffee
  cd ..; python tools/tangkap_bukti_esp32.py --port COM6 --duration 35 --trigger-bench
  ```
- **Uji mandiri lengkap Kelas 5C (`T-ING-01..05`, `T-MQTT-04`, `T-DB-01..03`, `T-DSH-01..03`, `T-OTS-01..03`, `T-STA-01`, `T-STA-03`, `T-REP-01..02`, `T-SEC-01..04`):**
  ```powershell
  python tools/verifikasi_5c.py
  ```
- **Layanan Platform 5C (Ingestion + Dasbor D1–D6 di `http://127.0.0.1:8050`):**
  ```powershell
  python platform/ingestion/ingestion_service.py
  python platform/dasbor/server.py --port 8050
  ```
- **Rantai laporan PDF otomatis satu perintah (Kelas 5C):**
  ```powershell
  .\laporan_otomatis\jalankan.ps1 -Awal "2026-12-18T00:00:00Z" -Akhir "2026-12-18T23:59:59Z"
  ```
  ```bash
  ./laporan_otomatis/jalankan.sh 2026-12-18T00:00:00Z 2026-12-18T23:59:59Z
  ```
- **Kompilasi laporan akhir LaTeX (`dok/laporan.tex`):**
  ```powershell
  cd dok; pdflatex -no-shell-escape laporan.tex; bibtex laporan; pdflatex -no-shell-escape laporan.tex; pdflatex -no-shell-escape laporan.tex
  ```

## 3. Daftar Versi Perangkat Lunak & Pustaka
- **Python:** `3.13` (`numpy`, `scipy`, `pandas`, `paho-mqtt`, `pyyaml`, `jsonschema`, `scikit-learn`; rincian di `hasil/lingkungan.txt`)
- **Firmware ESP32-S3:** Embedded Rust Jalur A (`no_std`, `esp-hal` v1.2.1, `esp-bootloader-esp-idf` v0.6.0, `espflash`; dependensi terkunci di `esp32/Cargo.lock`)
- **Basis Data:** SQLite 3 (`platform/basisdata/skema.sql` + `migrasi/`)
- **Broker MQTT:** Mosquitto (`platform/broker/mosquitto.conf`, `acl.conf`)
- **Grafik & Dokumen:** `gnuplot` (`pdfcairo`) + `pdflatex` / `bibtex` (wajib dipasang pada mesin kompilasi akhir)

## 4. Peta Berkas Keluaran ke Angka di Laporan
| Komponen Laporan | Berkas Sumber |
| :--- | :--- |
| Kartu Data UCI D2 & Hash | `data/kartu_data_D2.md`, `data/checksums.sha256` |
| Manifes Uji Beku & Nested CV Per Lipatan | `hasil/manifes_uji.json`, `hasil/skor_per_lipatan.csv`, `hasil/metrik_P2.json`, `hasil/verifikasi_T-VAL-04.json` |
| Kinerja Jarak Batch & Bulan (Drift) | `hasil/kinerja_jarak_batch.csv`, `dok/dat/kinerja_jarak_batch.dat` |
| Kuantisasi `int8` & 100 Vektor Acuan di ESP32-S3 | `hasil/dampak_kuantisasi.json`, `hasil/vektor_acuan.csv`, `hasil/uji_acuan_papan.csv`, `esp32/src/model_iot5.rs` |
| Waktu Inferensi 1000 Pengulangan di ESP32-S3 | `hasil/waktu_inferensi.csv`, `dok/dat/waktu_inferensi_cdf.dat`, `hasil/firmware_sha256.txt` |
| Mode `replay`, Mode `live`, & Log OTA FSM Papan | `hasil/replay_hasil.csv`, `hasil/live_rekaman.csv`, `hasil/ota_status_T-OTA-01..07.log` |
| Kesehatan Ingestion, Deduplikasi, & Registri OTA 5C | `hasil/penghitung_penerimaan.csv`, `hasil/surat_mati_contoh.csv`, `hasil/bukti_dedup.log`, `hasil/registri_firmware.csv` |
| Statistik 6 Kelompok & Angka LaTeX 5C | `laporan_otomatis/hasil/stat.json`, `laporan_otomatis/nilai.tex`, `laporan_otomatis/dat/*.dat` |
| Matriks Pengujian Lengkap | `dok/matriks_pengujian.md` |

## 5. Daftar Butir yang Belum Selesai (Status Terbuka)
- `T-VAL-02`: Inisialisasi riwayat Git terpisah dengan *commit* pembekuan `hasil/manifes_uji.json` sebelum *commit* penyetelan.
- `T-LIV-01`: Perekaman garis dasar, waktu pemanasan, dan hanyutan sensor fisik pada mode `live` setelah modul ADS1115 + larik sensor gas terhubung ke ESP32-S3.
- `T-MQTT-02..06`, `T-OTA-01..07` lintas broker Mosquitto, & integrasi `I1`–`I6` (sesi 30 menit + 2 *rollback* flash A/B langsung lewat Mosquitto + berita acara bertanda tangan).
- Pengisian nilai `[ISI]` pada identitas kelompok di `README.md`, `dok/laporan.tex`, dan pembekuan M2 pada `kontrak/kontrak_mqtt_v1.0.md` & `kontrak/kontrak_ota_v1.0.md`.

## 6. Pernyataan Bertanda `[PERLU VERIFIKASI]`
- Render visual grafik `.gp` (`dok/gnuplot/*.gp`, `laporan_otomatis/gnuplot/*.gp`) dan kompilasi akhir `pdflatex` (`dok/laporan.pdf`, `laporan_otomatis/hasil/laporan_*.pdf`): belum dapat diverifikasi di mesin ini karena `gnuplot` dan distribusi TeX (`pdflatex`/`bibtex`) belum terpasang di PATH.

## 7. Pernyataan Bebas Kredensial
Kode sumber bebas dari kata sandi, token, maupun kunci privat (terverifikasi 0 temuan oleh `tools/verifikasi_5c.py`). Kredensial lokal dibaca dari `.env` yang dikecualikan oleh `.gitignore` (contoh kosong pada `.env.contoh`). Sebelum mengemas arsip pengumpulan `.zip` resmi (Bagian 15.1 & Tabel F.2), pastikan berkas `.env` dan `backend/.env` lokal **tidak ikut dikemas**, dan seluruh kredensial yang pernah terbagikan pada pengiriman sebelumnya wajib dirotasi.
