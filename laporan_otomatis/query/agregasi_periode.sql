-- Kueri Agregasi Periode Laporan Otomatis Kelas 5C (Bagian 11.3, 12.1 & T-DB-02)
-- WAJIB menyaring data sintetis (synthetic = 0) dan nilai di luar rentang (di_luar_rentang = 0).

-- @query: inference_sah
SELECT
    device_id,
    ts_efektif,
    mode,
    fw_version,
    label,
    latensi_inferensi_us,
    latensi_ujung_ms
FROM telemetri_inference
WHERE synthetic = 0
  AND di_luar_rentang = 0
  AND ts_efektif >= :awal
  AND ts_efektif <= :akhir
ORDER BY ts_efektif ASC;

-- @query: baris_dikecualikan
SELECT COUNT(*)
FROM telemetri_inference
WHERE (synthetic = 1 OR di_luar_rentang = 1)
  AND ts_efektif >= :awal
  AND ts_efektif <= :akhir;

-- @query: log_penerimaan
SELECT ts_terima, device_id, subtopik, status_hasil
FROM log_penerimaan
WHERE synthetic = 0
  AND ts_terima >= :awal
  AND ts_terima <= :akhir
ORDER BY ts_terima ASC;

-- @query: surat_mati
SELECT ts_terima, topik_asal, alasan_tolak
FROM surat_mati
WHERE ts_terima >= :awal
  AND ts_terima <= :akhir
ORDER BY ts_terima ASC;

-- @query: state_online
SELECT device_id, ts_efektif, status, alasan
FROM kejadian_state_online
WHERE synthetic = 0
  AND ts_efektif >= :awal
  AND ts_efektif <= :akhir
ORDER BY device_id ASC, ts_efektif ASC, id ASC;

-- @query: ota_status
SELECT campaign_id, device_id, ts_efektif, state, state_sebelumnya, alasan
FROM kampanye_ota
WHERE synthetic = 0
  AND ts_efektif >= :awal
  AND ts_efektif <= :akhir
ORDER BY campaign_id ASC, device_id ASC, ts_efektif ASC, id ASC;
