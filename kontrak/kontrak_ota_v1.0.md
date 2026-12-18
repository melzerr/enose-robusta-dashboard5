# Kontrak Manifes dan Protokol OTA — Versi 1.0 (Milestone M2)

**Status:** Rancangan v1.0 siap dibekukan bersama antara Kelas 5A (Klien OTA) dan Kelas 5C (Server OTA).  
**Rujukan:** Bagian 10 & Lampiran B Dokumen Penugasan Kolaboratif Mata Kuliah Teknologi IoT.

## B.1 Prinsip Wajib OTA (O1–O5)

- **O1 (Dua Slot A/B):** Firmware baru ditulis ke partisi pasif (`ota_0` / `ota_1`), tidak pernah menimpa slot aktif.
- **O2 (Verifikasi SHA-256 sebelum Boot):** Hash SHA-256 seluruh biner diverifikasi terhadap `fw_sha256` di manifes sebelum menandai partisi dapat di-boot.
- **O3 (Uji Mandiri & Rollback Otomatis):** Setelah boot pertama, firmware baru menjalankan 3 pemeriksaan wajib sebelum mengirim `CONFIRMED`; bila gagal atau melewati `timeout_self_test_s`, watchdog / bootloader memulihkan slot lama dan menerbitkan `ROLLED_BACK`.
- **O4 (Anti-Downgrade):** `fw_version_code` wajib lebih besar dari versi aktif kecuali `allow_downgrade: true`.
- **O5 (Pelaporan Transisi Lengkap):** Setiap perubahan keadaan wajib diterbitkan ke `ota/status`.

## B.2 Nilai Parameter Disepakati pada Manifes (`ota/offer`)

- `schema_version`: `"1.0"`
- `chunk_size_byte`: `1024` byte (disandi `base64` pada `ota/chunk`)
- `timeout_unduh_s`: `120` detik
- `timeout_self_test_s`: `45` detik
- `min_fw_version_code`: `100`
- `allow_downgrade`: `false` (baku)

## B.3 Penulisan Potongan Idempoten (`ota/chunk`)

Perangkat **wajib** menulis setiap potongan ke offset `seq * chunk_size_byte` pada partisi pasif (bukan penulisan sekuensial), dan memverifikasi `chunk_sha256` per potongan sebelum mengirim `ota/ack`. Hal ini menjamin potongan ganda atau tidak berurutan (QoS 1, skenario `T-OTA-07`) tidak merusak biner.

## B.4 Sepuluh Keadaan Baku Mesin Keadaan OTA (`ota/status`)

`IDLE` → `OFFERED` → `DOWNLOADING` → `VERIFYING` → `READY_TO_BOOT` → `REBOOTING` → `SELF_TEST` → `CONFIRMED`  
Jalur kegagalan sebelum boot: `FAILED` (`manifes_tidak_sah`, `versi_turun`, `ukuran_melebihi_slot`, `unduh_tidak_lengkap`, `hash_tidak_cocok`, `tulis_flash_gagal`).  
Jalur kegagalan sesudah boot: `ROLLED_BACK` (`self_test_gagal`, `self_test_timeout`, `boot_gagal_watchdog`).

## B.5 Isi Minimum Uji Mandiri (`SELF_TEST`)

1. **Perangkat keras terbaca:** $\ge 1$ pembacaan ADS1115 I2C berhasil dalam rentang wajar.
2. **Inferensi benar:** 1 vektor acuan tertanam menghasilkan keluaran cocok dengan acuan tertanam.
3. **Jaringan terbentuk:** Wi-Fi & MQTT tersambung dan $\ge 1$ pesan berhasil diterbitkan.

## B.6 Riwayat Versi Kontrak

| Versi | Tanggal | Disetujui oleh | Perubahan |
| :--- | :--- | :--- | :--- |
| `1.0` | `[ISI TANGGAL M2]` | `[Perwakilan 5A]` / `[Perwakilan 5C]` | Versi awal dibekukan pada Milestone M2 |
