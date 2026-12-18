# Kartu Data D2 — Gas Sensor Array Drift Dataset at Different Concentrations

- **K1. Identitas & Lisensi:** Gas Sensor Array Drift Dataset at Different Concentrations | Tautan: https://archive.ics.uci.edu/dataset/270/gas+sensor+array+drift+dataset | DOI: `10.24432/C5MK6M` | Donatur: A. Vergara | Lisensi: CC BY 4.0 | Tanggal pemeriksaan: 2026-12-18
- **K2. Daftar Berkas & SHA-256 (`data/checksums.sha256`):**

| Berkas | Ukuran (byte) | SHA-256 |
| :--- | ---: | :--- |
| `batch1.dat` | 757,889 | `6b62f3e71b90f95dd9c2157fa91ffce32571faa7f474dd52f29a4ae769144625` |
| `batch10.dat` | 6,086,679 | `b8309e8ff205b9d0350761989809f31f8feaefb8582aecb05f1d0f694b91184e` |
| `batch2.dat` | 2,134,300 | `4ea9490068457badf9efd0c22f359fbfce12c208cdd440526b97ac91d31b9002` |
| `batch3.dat` | 2,725,224 | `aabf06bf8b8200740156235dc59458e06d99aa8faba4d6764a22c6b6c2674ff4` |
| `batch4.dat` | 278,400 | `ffc87c5146001bbe8ce90c4b2f7dad5b390ca3079f51b559032df53ffe5ff0af` |
| `batch5.dat` | 341,379 | `dcad4939c300a6c7d9f41b9470a9253eecc0ebc5c2c4e940d8ae20b8fc4240d0` |
| `batch6.dat` | 3,928,247 | `297d3a8b594dee4e2f4d7d2c4f5c485939fa708c10b5a11ed5cce95e05049afb` |
| `batch7.dat` | 6,159,116 | `eb5801d38a59beaae4a2412195d8ded790175ed1611159e083649ee9fe03d150` |
| `batch8.dat` | 495,298 | `58146b3e2dd68b125b2d5432cdd4968ec1fff47464ceb04282382181932d49be` |
| `batch9.dat` | 791,293 | `51f368ae8dee5d285be7f2029770e10eb12f342578830bc40ea852db19d19c9b` |

- **K3. Jumlah Baris/Seri Waktu Hasil Hitungan Sendiri:** `13,910` baris terbaca (baris dibuang: `0`).
- **K4. Kolom, Satuan, & Peran:** 128 fitur (16 sensor x 8 fitur format libsvm), target kelas (1..6) + konsentrasi (ppmv), pengelompokan batch B1..B10.
- **K5. Distribusi Kelas / Target:**
- Kelas 1 (etanol): 2565 sampel
- Kelas 2 (etilena): 2926 sampel
- Kelas 3 (amonia): 1641 sampel
- Kelas 4 (asetaldehida): 1936 sampel
- Kelas 5 (aseton): 3009 sampel
- Kelas 6 (toluena): 1833 sampel
- **K6. Nilai Hilang & Baris Dibuang:** `0` baris dibuang karena format tidak lengkap atau nilai non-finit/non-positif.
- **K7. Variabel Pengelompokan:** batch bulanan (B1..B10, bulan ke-1 s.d. ke-36) -> Leave-One-Batch-Out arah maju.
- **K8. Pemeriksaan Selisih terhadap Metadata Laman UCI:** Cocok tepat (13910 == 13910).
