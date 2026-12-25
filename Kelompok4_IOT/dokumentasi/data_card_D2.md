# DATA CARD — DATASET D2

## 1. Identitas Dataset

- **Nama:** Gas Sensor Array Drift Dataset at Different Concentrations
- **Kode dataset:** D2
- **Sumber:** UCI Machine Learning Repository
- **DOI:** 10.24432/C5MK6D
- **URL:** https://archive.ics.uci.edu/dataset/270/gas+sensor+array+drift+dataset
- **Lisensi:** CC BY 4.0
- **Jenis tugas:** Klasifikasi (P2)

## 2. Karakteristik Dataset

| Karakteristik | Hasil |
|---|---:|
| Total sampel | 13.910 |
| Jumlah batch | 10 |
| Jumlah kode kelas | 6 |
| Jumlah fitur per sampel | 128 |
| Total nilai fitur | 1.780.480 |

Dataset disimpan dalam 10 file, yaitu `batch1.dat` sampai `batch10.dat`.

## 3. Struktur Data

Setiap baris data memiliki format:

`kode_kelas;konsentrasi fitur_1:nilai ... fitur_128:nilai`

Komponen data:
- Kode kelas: label kategori gas.
- Konsentrasi: nilai konsentrasi gas.
- Fitur 1–128: nilai hasil pengukuran sensor.

Pemetaan kode kelas ke nama gas perlu diverifikasi berdasarkan dokumentasi resmi dataset sebelum digunakan dalam laporan hasil klasifikasi.

## 4. Hasil Audit Kualitas Data

Pemeriksaan terhadap seluruh file menghasilkan:

| Pemeriksaan | Hasil |
|---|---:|
| Total baris diperiksa | 13.910 |
| Baris valid | 13.910 |
| Baris bermasalah | 0 |
| Batch terdeteksi | 10 |
| Kelas terdeteksi | 6 |
| Fitur per baris | 128 |
| Total nilai fitur | 1.780.480 |

Semua baris memiliki struktur fitur lengkap dengan indeks 1 sampai 128. Tidak ditemukan baris yang gagal dalam pemeriksaan struktur dan validitas numerik.

## 5. Statistik Nilai Fitur

Berdasarkan pemeriksaan awal seluruh fitur:

- Nilai minimum: -23.660,6348
- Nilai maksimum: 670.687,3477

Nilai negatif dan rentang nilai yang besar dipertahankan pada tahap audit. Keputusan mengenai transformasi, normalisasi, atau penanganan nilai ekstrem akan dilakukan pada tahap preprocessing dengan memperhatikan risiko data leakage.

## 6. Distribusi dan Pemeriksaan Tambahan

Distribusi kelas berdasarkan batch dianalisis dan disimpan pada:

`hasil/distribusi_kelas_per_batch.csv`

Distribusi konsentrasi disimpan pada:

`hasil/distribusi_konsentrasi.csv`

Statistik 128 fitur disimpan pada:

`hasil/statistik_fitur_sensor.csv`

Identifikasi fitur konstan dan fitur dengan proporsi nilai nol tinggi disimpan pada:

`hasil/identifikasi_fitur.csv`

## 7. Rencana Penggunaan

Dataset digunakan untuk pengembangan model klasifikasi gas menggunakan pendekatan P2.

Evaluasi direncanakan menggunakan Forward Leave-One-Batch-Out agar pengujian mempertimbangkan perubahan karakteristik sensor antarbatch (*sensor drift*).

Metrik utama:
- Macro-F1
- Balanced Accuracy

Metrik tambahan:
- Accuracy
- Precision per kelas
- Recall per kelas
- Confusion Matrix

## 8. Batasan Penggunaan

Dataset D2 merupakan data eksperimen yang telah direkam sebelumnya. Penggunaan dataset untuk pengujian ESP32-S3 melalui replay tidak boleh diklaim sebagai pengukuran langsung dari sensor gas fisik.

Hasil evaluasi model harus dibedakan antara pengujian offline di Python dan pengujian integrasi pada perangkat ESP32-S3.

## 9. Status

Audit struktur dasar dataset telah berhasil dilakukan. Tahap berikutnya adalah verifikasi pemetaan kelas, penetapan manifest pengujian, preprocessing, dan pelatihan model P2.