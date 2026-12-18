# Kontrak Topik dan Muatan MQTT — Versi 1.0 (Milestone M2)

**Status:** Rancangan v1.0 siap dibekukan bersama antara Kelas 5A (Edge) dan Kelas 5C (Platform).  
**Rujukan:** Lampiran A Dokumen Penugasan Kolaboratif Mata Kuliah Teknologi IoT (Departemen Teknik Instrumentasi ITS).

## A.1 Pola Topik Baku

```text
iot5/{tenant}/{device_id}/{kategori}/{subtopik}
```

| Komponen | Bentuk | Nilai Disepakati |
| :--- | :--- | :--- |
| `iot5` | Tetap | `iot5` |
| `{tenant}` | Huruf kecil, angka, `-` | `[ISI: mis. g01]` |
| `{device_id}` | Unik per papan, tetap | `[ISI: mis. g01-b01]` |
| `{kategori}` | `telemetry`, `event`, `ota`, `state` | Baku, tidak boleh ditambah tanpa usulan perubahan |
| `{subtopik}` | Sesuai tabel di bawah | Tetap per kategori |

### Daftar Topik Lengkap & Pembatasan Laju

| Subtopik | Penerbit | QoS | Retained | Laju Maksimum | Hak Akses ACL Broker |
| :--- | :---: | :---: | :---: | :--- | :--- |
| `telemetry/inference` | 5A | 1 | tidak | `1/detik` | 5A: write, 5C: read |
| `telemetry/raw` | 5A | 0 | tidak | `10/detik` | 5A: write, 5C: read |
| `telemetry/health` | 5A | 1 | tidak | `1/menit` | 5A: write, 5C: read |
| `event/alarm` | 5A | 1 | tidak | Jeda min `5 detik` | 5A: write, 5C: read |
| `ota/status` | 5A | 1 | tidak | Dipicu transisi | 5A: write, 5C: read |
| `ota/ack` | 5A | 1 | tidak | 1 per potongan | 5A: write, 5C: read |
| `ota/offer` | 5C | 1 | tidak | Dipicu kampanye | **5C: write saja** (perangkat dilarang publish) |
| `ota/chunk` | 5C | 1 | tidak | `20/detik` | **5C: write saja** (perangkat dilarang publish) |
| `state/online` | 5A | 1 | **ya** | Sambung/putus + LWT | 5A: write, 5C: read |

## A.2 Medan Muatan Wajib Bersama (JSON UTF-8, Maks 4096 Byte)

Setiap muatan wajib memuat 9 medan berikut:
1. `schema_version` (`string`): `"1.0"`
2. `device_id` (`string`): Harus sama persis dengan `{device_id}` di topik.
3. `msg_id` (`string`): Unik per perangkat (kunci deduplikasi di basis data).
4. `ts` (`string`): UTC ISO 8601 dengan zona eksplisit (`YYYY-MM-DDTHH:MM:SSZ`).
5. `ts_sync` (`boolean`): `false` bila jam perangkat belum sinkron NTP; platform memakai waktu terima.
6. `uptime_ms` (`integer`): Waktu hidup perangkat dalam milidetik.
7. `fw_version` (`string`): Versi firmware berjalan (sumber kebenaran dasbor).
8. `mode` (`string`): `"replay"` atau `"live"`.
9. `synthetic` (`boolean`): `true` **hanya** untuk penerbit tiruan/uji beban; wajib disaring keluar dari statistik laporan akhir.

## A.3 Aturan Validasi Platform (V1–V8)

| Kode | Kondisi | Aksi Platform | Alasan Tercatat |
| :--- | :--- | :--- | :--- |
| **V1** | Bukan JSON sah | Tolak ke `surat_mati` | `json_tidak_sah` |
| **V2** | `schema_version` tidak dikenal | Tolak ke `surat_mati` | `versi_tidak_dikenal` |
| **V3** | Medan wajib hilang | Tolak ke `surat_mati` | `medan_hilang:<nama>` |
| **V4** | Tipe data salah | Tolak ke `surat_mati` | `tipe_salah:<nama>` |
| **V5** | `device_id` muatan $\neq$ topik | Tolak ke `surat_mati` | `id_tidak_cocok` |
| **V6** | Ukuran > `4096` byte | Tolak ke `surat_mati` tanpa diproses sebagian | `terlalu_besar` |
| **V7** | `(device_id, msg_id)` sudah ada | Buang sebagai duplikat (UNIQUE DB constraint) | Penghitung duplikat |
| **V8** | Nilai numerik di luar rentang | Simpan dengan tanda `di_luar_rentang = true` | Dikecualikan dari statistik |

## A.4 Tiga Keadaan Perangkat (`state/online` + LWT Will)

- **Daring**: `{"status": "online", "alasan": "boot", "slot_aktif": "A"}` (retained).
- **Luring terkendali**: `{"status": "offline", "alasan": "shutdown", "slot_aktif": "A"}` (diterbitkan sebelum putus).
- **Luring hilang kontak**: LWT broker otomatis menerbitkan `{"status": "offline", "alasan": "will", ...}`.

## A.5 Pemetaan Topik ThingsBoard Cloud (Panduan Bagian 9.5)

Sesuai Bagian 9.5 panduan (*"Bila platform yang dipakai adalah ThingsBoard, susunan topiknya sudah baku [15]; kontrak di dokumen ini diterapkan sebagai struktur muatan, dan pemetaan topiknya dicatat di lampiran laporan"*), berikut pemetaan resmi antara kontrak topik `iot5` dan API/topik baku ThingsBoard Cloud (`thingsboard.cloud`):

| Topik Kontrak `iot5/{tenant}/{device_id}/...` | Topik / Endpoint Baku ThingsBoard Cloud | Arah | Catatan Muatan & Keamanan |
| :--- | :--- | :---: | :--- |
| `telemetry/inference` & `telemetry/raw` | `v1/devices/me/telemetry` (MQTT) / `POST /api/v1/{TOKEN}/telemetry` | 5A $\rightarrow$ Cloud | Memuat 9 medan wajib JSON v1.0 (`schema_version`, `device_id`, `msg_id`, `ts`, `ts_sync`, `uptime_ms`, `fw_version`, `mode`, `synthetic`) |
| `telemetry/health` & `state/online` | `v1/devices/me/attributes` (client attributes) | 5A $\rightarrow$ Cloud | Menyimpan `live_telemetry`, `status`, `fw_version`, `slot_aktif` |
| `ota/offer` (metadata versi & ukuran) | `v1/devices/me/attributes` (shared attributes: `fw_title`, `fw_version`, `fw_size`, `fw_checksum`, `fw_checksum_algorithm`) | Cloud $\rightarrow$ 5A | Dibaca via `GET /api/v1/{TOKEN}/attributes?sharedKeys=...` atau subscribe `v1/devices/me/attributes` |
| `ota/chunk` (unduh potongan biner) | `v2/fw/request/{reqId}/chunk/{chunkIndex}` $\leftrightarrow$ `v2/fw/response/{reqId}/chunk/{chunkIndex}` (atau HTTP `GET /api/v1/{TOKEN}/firmware`) | Cloud $\leftrightarrow$ 5A | Verifikasi SHA-256 wajib di ESP32 sebelum aktivasi partisi A/B |
| `ota/status` & `ota/ack` | `v1/devices/me/telemetry` (`fw_state`: `DOWNLOADING`, `DOWNLOADED`, `VERIFIED`, `UPDATING`, `UPDATED`, `FAILED`) | 5A $\rightarrow$ Cloud | Dipetakan ke 10 keadaan FSM `esp32/src/iot/ota_fsm.rs` |
| Perintah kendali (`START`/`STOP`/`PURGE`/`OTA`) | `v1/devices/me/attributes` (`cloud_cmd`, `cmd_seq`, `ota_trigger`) | Dasbor $\rightarrow$ Backend $\rightarrow$ Cloud $\rightarrow$ 5A | Token perangkat **wajib** disimpan di `.env` (`THINGSBOARD_TOKEN`), tidak pernah ditulis di kode sumber atau frontend JS |

## A.6 Riwayat Versi Kontrak

| Versi | Tanggal | Disetujui oleh | Perubahan |
| :--- | :--- | :--- | :--- |
| `1.0` | `[ISI TANGGAL M2]` | `[Perwakilan 5A]` / `[Perwakilan 5C]` | Versi awal dibekukan pada Milestone M2 + pemetaan ThingsBoard (Bagian 9.5) |
