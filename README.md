# Sistem IoT Terintegrasi untuk Inferensi Sensor Gas (Teknologi IoT — Kelas 5A & 5C)

Repositori penugasan kolaboratif Mata Kuliah Teknologi IoT, Program Studi D4 Teknologi Rekayasa Instrumentasi, Departemen Teknik Instrumentasi, Fakultas Vokasi, Institut Teknologi Sepuluh Nopember (Dosen Pengampu: Ahmad Radhy, S.Si., M.Si.).

---

## 1. Identitas Kelompok & Pembagian Kerja Sebenarnya
- **Kelas:** Kelas 5A (Edge, TinyML, Benchmark PC vs ESP32-S3, OTA) & Kolaborasi Platform Kelas 5C
- **Nomor Kelompok:** Kelompok 4
- **Daftar Anggota & Pembagian Kerja Sebenarnya:**
  - **Febri Firmansyah — 2042241103 (Kelas 5A):** Penyiapan kartu data UCI D1–D3 & checksum SHA-256, pipa pelatihan Python bebas kebocoran (*Nested CV* Tugas P2/D2), kuantisasi `int8`, dan *benchmark* `F-PC` vs `Q-PC` vs `Q-ESP`.
  - **Rahma Putra Prasetya — 2042241123 (Kelas 5A):** Firmware Embedded Rust `no_std` ESP32-S3, telemetri nirkabel MQTT v1.0 / ThingsBoard Cloud, partisi A/B & mesin keadaan OTA 10-keadaan ber-SHA-256, serta integrasi dasbor D1–D6 & pelaporan PDF otomatis.

## 2. Perintah Tunggal Build, Uji, & Pembangkitan 3 Laporan PDF Otomatis
- **Satu perintah pembangkitan & kompilasi 3 Laporan PDF LaTeX Asli (5A, 5C, dan Gabungan):**
  ```powershell
  python tools/bangkit_3_laporan.py --target all
  ```
- **Rantai laporan PDF otomatis satu perintah khusus Kelas 5C (periode terparameterisasi):**
  ```powershell
  .\laporan_otomatis\jalankan.ps1 -Awal "2026-12-18T00:00:00Z" -Akhir "2026-12-18T23:59:59Z"
  ```
  ```bash
  ./laporan_otomatis/jalankan.sh 2026-12-18T00:00:00Z 2026-12-18T23:59:59Z
  ```
- **Pipa pelatihan Kelas 5A (P2/D2 *Nested CV*, ekspor bobot `int8`, 100 vektor acuan, & benchmark PC vs ESP32-S3):**
  ```powershell
  python src/muat.py --dataset D2 --data-dir data/raw/D2 --out-md data/kartu_data_D2.md --checksums data/checksums.sha256
  python src/praproses.py --self-test
  python src/latih.py --dataset D2 --data-dir data/raw/D2 --out-dir hasil --seed 20262027
  python tools/ekspor_bobot.py --model hasil/model_P2.json --out esp32/src/model_iot5.rs --max-bytes 16384
  python tools/buat_vektor_acuan.py --model hasil/model_P2.json --data-dir data/raw/D2 --count 100 --out-csv hasil/vektor_acuan.csv --out-rs esp32/src/vektor_acuan_iot5.rs
  python tools/ukur_benchmark_pc_vs_esp32.py
  ```
- **Menjalankan Dashboard Web Terpadu & API Lokal (`http://127.0.0.1:3000`):**
  ```powershell
  .\target\debug\enose-backend.exe
  ```
- **Uji mandiri lengkap Kelas 5C (`T-ING-01..05`, `T-MQTT-04`, `T-DB-01..03`, `T-DSH-01..03`, `T-OTS-01..03`, `T-STA-01..03`, `T-REP-01..03`, `T-SEC-01..04`):**
  ```powershell
  python tools/verifikasi_5c.py
  ```

## 3. Daftar Versi Perangkat Lunak & Pustaka
- **Python:** `3.13.7` (`numpy 2.1.2`, `scipy`, `matplotlib`, `paho-mqtt`, `pyyaml`, `jsonschema`, `scikit-learn`; rincian lengkap di `hasil/lingkungan.txt`)
- **Firmware ESP32-S3 & Benchmark PC:** Embedded Rust Jalur A (`no_std`, `esp-hal` v1.2.1, `esp-bootloader-esp-idf` v0.6.0, `espflash`; `esp32/Cargo.lock` & `backend/src/bin/bench_qpc.rs`)
- **Basis Data & Broker:** SQLite 3 (`platform/basisdata/skema.sql` + `migrasi/`) & Mosquitto (`platform/broker/mosquitto.conf`, `acl.conf`) / ThingsBoard Cloud (`thingsboard.cloud`)
- **Grafik Vektor & Kompilator LaTeX:** Skrip `gnuplot` (`pdfcairo`) + perender PDF vektor `tools/render_grafik_vektor.py` + `Tectonic 0.17.0` (XeTeX + BibTeX, `--untrusted` / `-no-shell-escape`)

## 4. Peta Berkas Keluaran ke Angka & Gambar di Laporan
| Bab / Bagian Panduan | Komponen Laporan & Grafik | Berkas Sumber di Repositori |
| :--- | :--- | :--- |
| **Bagian 1** | Kontrak v1.0, Penerbit Tiruan 5A, Broker & OTA Tiruan 5C | `kontrak/kontrak_mqtt_v1.0.md`, `kontrak/kontrak_ota_v1.0.md`, `tools/penerbit_tiruan_5a.py`, `platform/broker/pelanggan_pencatat.py`, `platform/broker/paket_ota_tiruan.py` |
| **Bagian 2** | 3 Laporan PDF LaTeX Asli + `.tex` + `.bib` + `.gp` + `.dat` | `dok/Laporan_Otomatis_Kelas_5A.pdf` (`dok/laporan_5a.tex`), `dok/Laporan_Otomatis_Kelas_5C.pdf` (`laporan_otomatis/templat/laporan.tex`), `dok/Laporan_Otomatis_Gabungan_5A_5C.pdf` (`dok/laporan.tex`), `dok/referensi.bib` |
| **Bagian 3** | Identitas, Spesifikasi Papan, & Peta Milestone | `README.md`, `hasil/lingkungan.txt`, `dok/matriks_pengujian.md` |
| **Bagian 4** | Kartu Data K1–K8 (D1, D2, D3) & Checksum SHA-256 | `data/kartu_data_D1.md`, `data/kartu_data_D2.md`, `data/kartu_data_D3.md`, `data/checksums.sha256` |
| **Bagian 5** | Alur Pelatihan Python, Konfigurasi, Metrik, & Confusion Matrix | `src/muat.py`, `src/praproses.py`, `src/latih.py`, `src/evaluasi.py`, `src/konfigurasi.yaml`, `hasil/metrik_P2.json`, `hasil/matriks_kerancuan.csv`, `hasil/lingkungan.txt` |
| **Bagian 6** | Manifes Uji Beku (`b06b067`) & Skor Lipatan Nested CV | `hasil/manifes_uji.json`, `hasil/manifes_uji.json.sha256`, `hasil/skor_per_lipatan.csv`, `hasil/kinerja_jarak_batch.csv`, `hasil/verifikasi_T-VAL-04.json` |
| **Bagian 7** | Bobot Rust `int8` & Benchmark `F-PC` vs `Q-PC` vs `Q-ESP` | `esp32/src/model_iot5.rs`, `hasil/dampak_kuantisasi.json`, `hasil/vektor_acuan.csv`, `hasil/uji_acuan_papan.csv`, `hasil/waktu_inferensi.csv`, `hasil/benchmark_fpc_qpc_qesp.json`, `hasil/perbandingan_100_vektor_fpc_qpc_qesp.csv` |
| **Bagian 8–10** | Mode `replay`, Klien MQTT/ThingsBoard, & 7 Log OTA | `hasil/replay_hasil.csv`, `esp32/src/iot/mqtt.rs`, `esp32/src/iot/ota_fsm.rs`, `hasil/ota_status_T-OTA-01..07.log`, `hasil/registri_firmware.csv` |
| **Bagian 11–12** | Ingestion V1–V8, Surat Mati, Dedup, Dasbor D1–D6, & 6 Statistik | `hasil/penghitung_penerimaan.csv`, `hasil/surat_mati_contoh.csv`, `hasil/bukti_dedup.log`, `laporan_otomatis/hasil/stat.json`, `laporan_otomatis/nilai.tex`, `laporan_otomatis/gbr/*.pdf` |

## 5. Daftar Butir Terbuka / Dikecualikan secara Jujur
- `T-LIV-01` (**Dikecualikan sesuai ruang lingkup**): Sistem difokuskan pada unggah otomatis arsip dataset `.zip`, pelatihan bebas kebocoran, *benchmark* `F-PC` vs `Q-PC` vs `Q-ESP`, serta telemetri mode `replay` dan OTA nirkabel tanpa merakit rangkaian sensor gas analog eksternal.
- `I4`–`I6` (**Terbuka untuk jadwal sidang lintas kelas**): Pengujian maraton 30 menit multi-papan secara langsung melalui daemon Mosquitto lokal dan penandatanganan berita acara fisik lintas kelas (`kontrak/berita_acara_integrasi_template.md`).

## 6. Catatan Verifikasi Visual Grafik
- Seluruh berkas `dok/gnuplot/*.gp` dan `laporan_otomatis/gnuplot/*.gp` disertakan sesuai standar `pdfcairo`, dan seluruh 10 berkas grafik vektor PDF (`dok/gbr/*.pdf` & `laporan_otomatis/gbr/*.pdf`) telah dirender langsung dari berkas `dat/*.dat` melalui `tools/render_grafik_vektor.py` serta tertanam di dalam ketiga PDF hasil kompilasi LaTeX.

## 7. Pernyataan Bebas Kredensial
Kode sumber dan riwayat Git publik (`main`) bebas dari kata sandi, token, maupun kunci privat (terverifikasi **0 temuan** oleh `tools/verifikasi_5c.py`). Kredensial perangkat dibaca murni dari variabel lingkungan (`.env` lokal yang diabaikan `.gitignore` dan Vercel Environment Variables; contoh kosong tersedia pada `.env.contoh`).
