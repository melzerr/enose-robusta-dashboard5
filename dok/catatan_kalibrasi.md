# Catatan Kalibrasi & Perbedaan Larik Sensor Fisik vs UCI D2 (Bagian 8.3)

## 1. Konfigurasi Perangkat Keras Mode `live`
- **Mikrokontroler:** ESP32-S3 (`esp-hal` v1.2.1, 240 MHz, 16 MB Flash, partisi A/B `esp32/partisi.csv`).
- **Pengubah Analog ke Digital (ADC):** Dua modul `ADS1115` 16-bit melalui bus I2C (`SDA = GPIO8`, `SCL = GPIO9`, 400 kHz):
  - `ADS1` (`0x48`): `CH0 = MQ-6`, `CH1 = MQ-135`, `CH2 = MQ-3`, `CH3 = MQ-7`
  - `ADS2` (`0x49`): `CH0 = TGS-2611`, `CH1 = TGS-2602`, `CH2 = TGS-2600`, `CH3 = TGS-2620`
- **Sensor Suhu & Kelembapan:** `DHT22` Chamber (`GPIO5`) dan Exhaust (`GPIO11`).
- **Aktuator Siklus Pengukuran:** Pompa & katup Inlet/Outlet via driver MC33886 (Fase 1 Baseline 1–70s, Fase 2 Inlet 71–170s, Fase Sensing 171–230s, Fase 3 Outlet/Purge 231–360s).

## 2. Waktu Pemanasan & Garis Dasar
- **Waktu pemanasan sensor (*pre-heating*):** Minimum `70 detik` pada Fase 1 (baseline tanpa paparan) sebelum sampel dianggap stabil.
- **Rekaman garis dasar (`hasil/live_rekaman.csv`):** `[BELUM — menunggu perekaman sesi mode live tanpa paparan di ruang uji]`.

## 3. Batas Klaim: Perbedaan Larik Fisik vs Larik UCI D2 (Bagian 8.3)
- Himpunan data **UCI D2** (*Gas Sensor Array Drift Dataset*) direkam menggunakan **16 sensor Figaro TGS** (8 fitur per sensor = 128 fitur) di dalam kamar gas terkalibrasi selama 36 bulan.
- Perangkat keras fisik yang digunakan memakai **8 sensor gas campuran (4 MQ + 4 TGS)** pada ruang uji terbuka/kamar kopi tanpa sistem pengenceran gas standar laboratorium.
- **Konsekuensi ilmiah (wajib dinyatakan eksplisit):**
  1. Model yang dilatih pada UCI D2 (`esp32/src/model_iot5.rs`) **tidak dapat diharapkan langsung mengenali gas nyata pada larik fisik tanpa kalibrasi ulang**.
  2. Angka akurasi/Macro-F1 dari **mode `replay`** membuktikan kesetaraan komputasi model Python vs ESP32-S3, **bukan** akurasi pengenalan gas di ruangan nyata.
  3. Pembacaan **mode `live`** tanpa acuan gas standar dilaporkan sebagai pembacaan sensor & derau/hanyutan garis dasar, bukan klaim akurasi klasifikasi.
