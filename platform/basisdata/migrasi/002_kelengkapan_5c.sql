-- Migrasi 002: Penambahan tabel telemetri_health, kejadian_ota_ack, log_penerimaan, dan riwayat_kampanye_ota
-- Menjamin seluruh 7 subtopik Kontrak MQTT v1.0 & penghitung kesehatan per perangkat/jam tersimpan.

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

CREATE TABLE IF NOT EXISTS log_penerimaan (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts_terima TEXT NOT NULL,
    device_id TEXT NOT NULL,
    subtopik TEXT NOT NULL,
    status_hasil TEXT NOT NULL CHECK (status_hasil IN ('diterima', 'ditolak', 'duplikat')),
    synthetic INTEGER NOT NULL DEFAULT 0
);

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
