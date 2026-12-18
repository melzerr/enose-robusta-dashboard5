-- Skema Basis Data Platform Kelas 5C (Bagian 11.3 & Tabel C.2: T-DB-01, T-DB-02, T-DB-03)
-- Batasan keunikan (device_id, msg_id) ditegakkan di tingkat basis data, bukan hanya di kode.

PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS telemetri_inference (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    schema_version TEXT NOT NULL,
    device_id TEXT NOT NULL,
    msg_id TEXT NOT NULL,
    ts_perangkat TEXT NOT NULL,
    ts_terima TEXT NOT NULL,
    ts_efektif TEXT NOT NULL,
    ts_sync INTEGER NOT NULL,
    uptime_ms INTEGER NOT NULL,
    fw_version TEXT NOT NULL,
    mode TEXT NOT NULL CHECK (mode IN ('replay', 'live')),
    synthetic INTEGER NOT NULL CHECK (synthetic IN (0, 1)),
    di_luar_rentang INTEGER NOT NULL DEFAULT 0 CHECK (di_luar_rentang IN (0, 1)),
    model_id TEXT NOT NULL,
    model_sha256 TEXT NOT NULL,
    tugas TEXT NOT NULL,
    label TEXT,
    label_idx INTEGER,
    skor_json TEXT,
    nilai_json TEXT,
    nilai_satuan TEXT,
    latensi_inferensi_us INTEGER NOT NULL,
    latensi_ujung_ms REAL,
    sumber_cuplikan TEXT,
    UNIQUE(device_id, msg_id)
);

CREATE INDEX IF NOT EXISTS idx_inf_device_ts ON telemetri_inference(device_id, ts_efektif);
CREATE INDEX IF NOT EXISTS idx_inf_filter ON telemetri_inference(synthetic, mode, di_luar_rentang, ts_efektif);

CREATE TABLE IF NOT EXISTS telemetri_raw (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    schema_version TEXT NOT NULL,
    device_id TEXT NOT NULL,
    msg_id TEXT NOT NULL,
    ts_efektif TEXT NOT NULL,
    ts_sync INTEGER NOT NULL,
    fw_version TEXT NOT NULL,
    mode TEXT NOT NULL,
    synthetic INTEGER NOT NULL,
    di_luar_rentang INTEGER NOT NULL DEFAULT 0,
    kanal_json TEXT NOT NULL,
    nilai_adc_json TEXT NOT NULL,
    resistansi_json TEXT,
    suhu_c REAL,
    kelembapan_rh REAL,
    UNIQUE(device_id, msg_id)
);

CREATE INDEX IF NOT EXISTS idx_raw_device_ts ON telemetri_raw(device_id, ts_efektif);

CREATE TABLE IF NOT EXISTS telemetri_health (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    schema_version TEXT NOT NULL,
    device_id TEXT NOT NULL,
    msg_id TEXT NOT NULL,
    ts_efektif TEXT NOT NULL,
    fw_version TEXT NOT NULL,
    mode TEXT NOT NULL,
    synthetic INTEGER NOT NULL DEFAULT 0,
    heap_bebas_byte INTEGER NOT NULL,
    rssi_dbm INTEGER NOT NULL,
    reconnect_count INTEGER DEFAULT 0,
    publish_gagal_count INTEGER DEFAULT 0,
    reset_reason TEXT,
    slot_aktif TEXT NOT NULL,
    UNIQUE(device_id, msg_id)
);

CREATE INDEX IF NOT EXISTS idx_health_device_ts ON telemetri_health(device_id, ts_efektif);

CREATE TABLE IF NOT EXISTS kejadian_state_online (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id TEXT NOT NULL,
    msg_id TEXT NOT NULL,
    ts_efektif TEXT NOT NULL,
    fw_version TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('online', 'offline')),
    alasan TEXT NOT NULL,
    slot_aktif TEXT NOT NULL,
    synthetic INTEGER NOT NULL DEFAULT 0,
    UNIQUE(device_id, msg_id)
);

CREATE INDEX IF NOT EXISTS idx_state_device_ts ON kejadian_state_online(device_id, ts_efektif);

CREATE TABLE IF NOT EXISTS kejadian_alarm (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id TEXT NOT NULL,
    msg_id TEXT NOT NULL,
    ts_efektif TEXT NOT NULL,
    jenis TEXT NOT NULL,
    tingkat TEXT NOT NULL CHECK (tingkat IN ('info', 'peringatan', 'kritis')),
    nilai_pemicu REAL,
    ambang REAL,
    pesan_bersih TEXT NOT NULL,
    synthetic INTEGER NOT NULL DEFAULT 0,
    UNIQUE(device_id, msg_id)
);

CREATE INDEX IF NOT EXISTS idx_alarm_device_ts ON kejadian_alarm(device_id, ts_efektif);

CREATE TABLE IF NOT EXISTS surat_mati (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts_terima TEXT NOT NULL,
    topik_asal TEXT NOT NULL,
    versi_diharapkan TEXT NOT NULL DEFAULT '1.0',
    alasan_tolak TEXT NOT NULL,
    ukuran_byte INTEGER NOT NULL,
    muatan_utuh TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_surat_mati_ts ON surat_mati(ts_terima);

CREATE TABLE IF NOT EXISTS log_penerimaan (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts_terima TEXT NOT NULL,
    device_id TEXT NOT NULL,
    subtopik TEXT NOT NULL,
    status_hasil TEXT NOT NULL CHECK (status_hasil IN ('diterima', 'ditolak', 'duplikat')),
    synthetic INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_log_penerimaan_ts ON log_penerimaan(ts_terima, device_id, status_hasil);

CREATE TABLE IF NOT EXISTS registri_firmware (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fw_version TEXT NOT NULL UNIQUE,
    fw_version_code INTEGER NOT NULL UNIQUE,
    fw_sha256 TEXT NOT NULL,
    fw_size_byte INTEGER NOT NULL,
    tanggal_unggah TEXT NOT NULL,
    catatan_perubahan TEXT
);

CREATE TABLE IF NOT EXISTS kampanye_ota (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id TEXT NOT NULL,
    device_id TEXT NOT NULL,
    msg_id TEXT NOT NULL,
    ts_efektif TEXT NOT NULL,
    state TEXT NOT NULL,
    state_sebelumnya TEXT,
    alasan TEXT,
    chunk_diterima INTEGER DEFAULT 0,
    chunk_total INTEGER DEFAULT 0,
    fw_version_berjalan TEXT,
    fw_version_sasaran TEXT,
    slot_aktif TEXT,
    slot_sasaran TEXT,
    synthetic INTEGER NOT NULL DEFAULT 0,
    UNIQUE(device_id, msg_id)
);

CREATE INDEX IF NOT EXISTS idx_ota_campaign_dev ON kampanye_ota(campaign_id, device_id, ts_efektif);

CREATE TABLE IF NOT EXISTS kejadian_ota_ack (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id TEXT NOT NULL,
    device_id TEXT NOT NULL,
    msg_id TEXT NOT NULL,
    ts_efektif TEXT NOT NULL,
    seq INTEGER NOT NULL,
    diterima INTEGER NOT NULL,
    chunk_hash_cocok INTEGER NOT NULL,
    synthetic INTEGER NOT NULL DEFAULT 0,
    UNIQUE(device_id, msg_id)
);

CREATE TABLE IF NOT EXISTS riwayat_kampanye_ota (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id TEXT NOT NULL,
    device_id TEXT NOT NULL,
    fw_version_sasaran TEXT NOT NULL,
    fw_sha256 TEXT NOT NULL,
    status_akhir TEXT NOT NULL,
    alasan_akhir TEXT,
    mulai_pada TEXT NOT NULL,
    selesai_pada TEXT
);
