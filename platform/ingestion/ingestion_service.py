#!/usr/bin/env python3
"""
platform/ingestion/ingestion_service.py — Layanan Penerimaan Data Platform Kelas 5C
Memenuhi Bagian 11.2, 11.3, 11.5, Lampiran A.4 (V1-V8), dan Matriks C.2:
- Validasi deklaratif terhadap platform/skema/muatan_v1.0.json
- Penyimpanan surat mati (surat_mati) untuk semua muatan ditolak beserta alasan lengkap
- Penyimpanan penuh seluruh 7 subtopik kontrak (inference, raw, health, alarm, state/online, ota/status, ota/ack)
- Deduplikasi di tingkat basis data (UNIQUE(device_id, msg_id))
- Pencatatan penghitung kesehatan penerimaan (log_penerimaan) per perangkat & per jam
- Pembersihan teks berbasis allowlist (pencegahan penyuntikan LaTeX/gnuplot/shell)
"""

import argparse
import csv
import json
import os
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

try:
    import paho.mqtt.client as mqtt
except ImportError:
    mqtt = None

ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_SCHEMA = ROOT / "platform/skema/muatan_v1.0.json"
DEFAULT_SQL = ROOT / "platform/basisdata/skema.sql"
DEFAULT_DB = ROOT / "platform/basisdata/iot5_platform.db"


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def sanitize_text_whitelist(text: str, max_len: int = 160) -> str:
    """Bagian 11.5: bersihkan terhadap daftar karakter yang diizinkan (allowlist), bukan blacklist."""
    cleaned = re.sub(r"[^A-Za-z0-9 _.,:;()/-]", "", str(text))
    return cleaned[:max_len].strip()


def parse_iso_utc(ts_str: str) -> datetime | None:
    try:
        return datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
    except Exception:
        return None


def check_type(val, expected: str) -> bool:
    if expected == "string":
        return isinstance(val, str)
    if expected == "boolean":
        return isinstance(val, bool)
    if expected == "integer":
        return isinstance(val, int) and not isinstance(val, bool)
    return True


def _extract_topic_info(topik: str) -> tuple[str, str]:
    parts = topik.split("/")
    dev = parts[2] if len(parts) >= 3 else "unknown"
    sub = f"{parts[3]}/{parts[4]}" if len(parts) >= 5 else "unknown"
    return sanitize_text_whitelist(dev, 48) or "unknown", sanitize_text_whitelist(sub, 48) or "unknown"


class IngestionEngine:
    def __init__(self, db_path: Path, schema_path: Path = DEFAULT_SCHEMA):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.schema = json.loads(schema_path.read_text(encoding="utf-8"))
        self.conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self.conn.executescript(DEFAULT_SQL.read_text(encoding="utf-8"))
        self.conn.commit()
        self.counters = {"diterima": 0, "ditolak": 0, "duplikat": 0}

    def _catat_log(self, ts_str: str, dev_id: str, subtopik: str, status_hasil: str, synthetic: int = 0):
        self.conn.execute(
            "INSERT INTO log_penerimaan (ts_terima, device_id, subtopik, status_hasil, synthetic) VALUES (?, ?, ?, ?, ?)",
            (ts_str, dev_id, subtopik, status_hasil, synthetic),
        )

    def _catat_surat_mati(self, topik: str, alasan: str, raw_bytes: bytes, ts_override: str | None = None):
        ts_str = ts_override or utc_now().strftime("%Y-%m-%dT%H:%M:%SZ")
        dev_id, sub = _extract_topic_info(topik)
        self.counters["ditolak"] += 1
        self.conn.execute(
            "INSERT INTO surat_mati (ts_terima, topik_asal, versi_diharapkan, alasan_tolak, ukuran_byte, muatan_utuh) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                ts_str,
                topik,
                self.schema["schema_version_allowed"][0],
                alasan,
                len(raw_bytes),
                raw_bytes[:8192].decode("utf-8", errors="replace"),
            ),
        )
        self._catat_log(ts_str, dev_id, sub, "ditolak", 0)
        self.conn.commit()

    def process_message(self, topik: str, raw_bytes: bytes, ts_terima_override: datetime | None = None) -> str:
        now_dt = ts_terima_override or utc_now()
        ts_terima_str = now_dt.strftime("%Y-%m-%dT%H:%M:%SZ")

        # V6: Batas ukuran muatan maksimum sebelum parsing sebagian
        max_bytes = int(self.schema["max_payload_bytes"])
        if len(raw_bytes) > max_bytes:
            self._catat_surat_mati(topik, "terlalu_besar", raw_bytes, ts_terima_str)
            return "ditolak:terlalu_besar"

        # V1: Validasi JSON sah
        try:
            data = json.loads(raw_bytes.decode("utf-8"))
            if not isinstance(data, dict):
                raise ValueError("bukan objek JSON")
        except Exception:
            self._catat_surat_mati(topik, "json_tidak_sah", raw_bytes, ts_terima_str)
            return "ditolak:json_tidak_sah"

        # V2: Validasi schema_version
        sv = data.get("schema_version")
        if sv not in self.schema["schema_version_allowed"]:
            self._catat_surat_mati(topik, "versi_tidak_dikenal", raw_bytes, ts_terima_str)
            return "ditolak:versi_tidak_dikenal"

        # V3 & V4: Medan wajib bersama & tipe data
        for field, ftype in self.schema["required_common"].items():
            if field not in data or data[field] is None:
                self._catat_surat_mati(topik, f"medan_hilang:{field}", raw_bytes, ts_terima_str)
                return f"ditolak:medan_hilang:{field}"
            if not check_type(data[field], ftype):
                self._catat_surat_mati(topik, f"tipe_salah:{field}", raw_bytes, ts_terima_str)
                return f"ditolak:tipe_salah:{field}"

        if data["mode"] not in self.schema["allowed_modes"]:
            self._catat_surat_mati(topik, "tipe_salah:mode", raw_bytes, ts_terima_str)
            return "ditolak:tipe_salah:mode"

        # V5: device_id muatan harus sama dengan komponen topik iot5/{tenant}/{device_id}/{kat}/{sub}
        parts = topik.split("/")
        if len(parts) < 5 or parts[0] != "iot5":
            self._catat_surat_mati(topik, "topik_tidak_sah", raw_bytes, ts_terima_str)
            return "ditolak:topik_tidak_sah"
        topic_dev_id = parts[2]
        subtopik = f"{parts[3]}/{parts[4]}"
        if data["device_id"] != topic_dev_id or not re.match(self.schema["allowed_device_id_regex"], data["device_id"]):
            self._catat_surat_mati(topik, "id_tidak_cocok", raw_bytes, ts_terima_str)
            return "ditolak:id_tidak_cocok"

        topic_spec = self.schema["topics"].get(subtopik)
        if topic_spec:
            for req in topic_spec["required"]:
                if req not in data:
                    self._catat_surat_mati(topik, f"medan_hilang:{req}", raw_bytes, ts_terima_str)
                    return f"ditolak:medan_hilang:{req}"

        ts_dev_dt = parse_iso_utc(data["ts"]) if data["ts_sync"] else None
        ts_efektif = data["ts"] if (data["ts_sync"] and ts_dev_dt is not None) else ts_terima_str
        latensi_ujung_ms = (
            max(0.0, (now_dt - ts_dev_dt).total_seconds() * 1000.0)
            if (data["ts_sync"] and ts_dev_dt is not None)
            else None
        )
        syn_int = int(data["synthetic"])

        # Simpan ke tabel sesuai subtopik dengan deduplikasi UNIQUE(device_id, msg_id) (V7)
        try:
            if subtopik == "telemetry/inference":
                try:
                    lat_us = int(data["latensi_inferensi_us"])
                except (ValueError, TypeError):
                    self._catat_surat_mati(topik, "tipe_salah:latensi_inferensi_us", raw_bytes, ts_terima_str)
                    return "ditolak:tipe_salah:latensi_inferensi_us"
                lo, hi = self.schema["numeric_ranges"]["latensi_inferensi_us"]
                out_range = 1 if (lat_us < lo or lat_us > hi) else 0
                self.conn.execute(
                    """INSERT INTO telemetri_inference (
                        schema_version, device_id, msg_id, ts_perangkat, ts_terima, ts_efektif,
                        ts_sync, uptime_ms, fw_version, mode, synthetic, di_luar_rentang,
                        model_id, model_sha256, tugas, label, label_idx, skor_json, nilai_json,
                        nilai_satuan, latensi_inferensi_us, latensi_ujung_ms, sumber_cuplikan
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        sv, data["device_id"], data["msg_id"], data["ts"], ts_terima_str, ts_efektif,
                        int(data["ts_sync"]), int(data["uptime_ms"]), sanitize_text_whitelist(data["fw_version"], 32),
                        data["mode"], syn_int, out_range,
                        sanitize_text_whitelist(data["model_id"], 64), sanitize_text_whitelist(data["model_sha256"], 64),
                        sanitize_text_whitelist(data["tugas"], 32),
                        sanitize_text_whitelist(data["label"], 32) if data.get("label") is not None else None,
                        data.get("label_idx"), json.dumps(data.get("skor")), json.dumps(data.get("nilai")),
                        sanitize_text_whitelist(data["nilai_satuan"], 16) if data.get("nilai_satuan") is not None else None,
                        lat_us, latensi_ujung_ms,
                        sanitize_text_whitelist(data.get("sumber_cuplikan", ""), 80),
                    ),
                )
            elif subtopik == "telemetry/raw":
                suhu = float(data["suhu_c"]) if data.get("suhu_c") is not None else None
                rh = float(data["kelembapan_rh"]) if data.get("kelembapan_rh") is not None else None
                out_range = 0
                s_lo, s_hi = self.schema["numeric_ranges"]["suhu_c"]
                r_lo, r_hi = self.schema["numeric_ranges"]["kelembapan_rh"]
                if (suhu is not None and (suhu < s_lo or suhu > s_hi)) or (rh is not None and (rh < r_lo or rh > r_hi)):
                    out_range = 1
                self.conn.execute(
                    """INSERT INTO telemetri_raw (
                        schema_version, device_id, msg_id, ts_efektif, ts_sync, fw_version, mode,
                        synthetic, di_luar_rentang, kanal_json, nilai_adc_json, resistansi_json, suhu_c, kelembapan_rh
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        sv, data["device_id"], data["msg_id"], ts_efektif, int(data["ts_sync"]),
                        sanitize_text_whitelist(data["fw_version"], 32), data["mode"], syn_int, out_range,
                        json.dumps(data["kanal"]), json.dumps(data["nilai_adc"]),
                        json.dumps(data.get("resistansi_kohm")), suhu, rh,
                    ),
                )
            elif subtopik == "telemetry/health":
                self.conn.execute(
                    """INSERT INTO telemetri_health (
                        schema_version, device_id, msg_id, ts_efektif, fw_version, mode, synthetic,
                        heap_bebas_byte, rssi_dbm, reconnect_count, publish_gagal_count, reset_reason, slot_aktif
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        sv, data["device_id"], data["msg_id"], ts_efektif,
                        sanitize_text_whitelist(data["fw_version"], 32), data["mode"], syn_int,
                        int(data["heap_bebas_byte"]), int(data["rssi_dbm"]),
                        int(data.get("reconnect_count", 0)), int(data.get("publish_gagal_count", 0)),
                        sanitize_text_whitelist(data.get("reset_reason", ""), 48),
                        sanitize_text_whitelist(data["slot_aktif"], 8),
                    ),
                )
            elif subtopik == "state/online":
                self.conn.execute(
                    """INSERT INTO kejadian_state_online
                       (device_id, msg_id, ts_efektif, fw_version, status, alasan, slot_aktif, synthetic)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        data["device_id"], data["msg_id"], ts_efektif,
                        sanitize_text_whitelist(data["fw_version"], 32),
                        data["status"], sanitize_text_whitelist(data["alasan"], 32),
                        sanitize_text_whitelist(data["slot_aktif"], 8), syn_int,
                    ),
                )
            elif subtopik == "event/alarm":
                self.conn.execute(
                    """INSERT INTO kejadian_alarm
                       (device_id, msg_id, ts_efektif, jenis, tingkat, nilai_pemicu, ambang, pesan_bersih, synthetic)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        data["device_id"], data["msg_id"], ts_efektif,
                        sanitize_text_whitelist(data["jenis"], 32), data["tingkat"],
                        float(data["nilai_pemicu"]), float(data["ambang"]),
                        sanitize_text_whitelist(data["pesan"], 160), syn_int,
                    ),
                )
            elif subtopik == "ota/status":
                self.conn.execute(
                    """INSERT INTO kampanye_ota
                       (campaign_id, device_id, msg_id, ts_efektif, state, state_sebelumnya, alasan,
                        chunk_diterima, chunk_total, fw_version_berjalan, fw_version_sasaran, slot_aktif, slot_sasaran, synthetic)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        sanitize_text_whitelist(data["campaign_id"], 64), data["device_id"], data["msg_id"], ts_efektif,
                        sanitize_text_whitelist(data["state"], 24),
                        sanitize_text_whitelist(data.get("state_sebelumnya", ""), 24),
                        sanitize_text_whitelist(data.get("alasan", ""), 48) if data.get("alasan") else None,
                        int(data.get("chunk_diterima", 0)), int(data.get("chunk_total", 0)),
                        sanitize_text_whitelist(data.get("fw_version_berjalan", ""), 32),
                        sanitize_text_whitelist(data.get("fw_version_sasaran", ""), 32),
                        sanitize_text_whitelist(data.get("slot_aktif", ""), 8),
                        sanitize_text_whitelist(data.get("slot_sasaran", ""), 8), syn_int,
                    ),
                )
            elif subtopik == "ota/ack":
                self.conn.execute(
                    """INSERT INTO kejadian_ota_ack
                       (campaign_id, device_id, msg_id, ts_efektif, seq, diterima, chunk_hash_cocok, synthetic)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        sanitize_text_whitelist(data["campaign_id"], 64), data["device_id"], data["msg_id"], ts_efektif,
                        int(data["seq"]), int(bool(data["diterima"])), int(bool(data["chunk_hash_cocok"])), syn_int,
                    ),
                )
            else:
                self._catat_surat_mati(topik, f"subtopik_tidak_dikenal:{subtopik}", raw_bytes, ts_terima_str)
                return f"ditolak:subtopik_tidak_dikenal:{subtopik}"

            self._catat_log(ts_terima_str, data["device_id"], subtopik, "diterima", syn_int)
            self.conn.commit()
            self.counters["diterima"] += 1
            return "diterima"
        except sqlite3.IntegrityError:
            self._catat_log(ts_terima_str, data["device_id"], subtopik, "duplikat", syn_int)
            self.conn.commit()
            self.counters["duplikat"] += 1
            return "duplikat"
        except (ValueError, TypeError) as exc:
            self._catat_surat_mati(topik, f"tipe_salah:{type(exc).__name__}", raw_bytes, ts_terima_str)
            return "ditolak:tipe_salah"

    def export_evidence(self, out_dir: Path):
        out_dir.mkdir(parents=True, exist_ok=True)
        with open(out_dir / "penghitung_penerimaan.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["ts_utc", "diterima", "ditolak", "duplikat"])
            w.writerow([utc_now().strftime("%Y-%m-%dT%H:%M:%SZ"), self.counters["diterima"], self.counters["ditolak"], self.counters["duplikat"]])

        rows = self.conn.execute(
            "SELECT ts_terima, topik_asal, versi_diharapkan, alasan_tolak, ukuran_byte, muatan_utuh FROM surat_mati ORDER BY id"
        ).fetchall()
        with open(out_dir / "surat_mati_contoh.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["ts_terima", "topik_asal", "versi_diharapkan", "alasan_tolak", "ukuran_byte", "muatan_utuh"])
            w.writerows(rows)


def run_self_test():
    """Verifikasi otomatis T-ING-01..05, T-MQTT-04 (dedup DB), T-DB-01, T-SEC-01 & T-SEC-02."""
    test_db = ROOT / "hasil/test_ingestion_verify.db"
    if test_db.exists():
        test_db.unlink()
    eng = IngestionEngine(test_db)
    topic = "iot5/g01/g01-b01/telemetry/inference"

    base = {
        "schema_version": "1.0",
        "device_id": "g01-b01",
        "msg_id": "g01-b01-test-001",
        "ts": "2027-01-15T08:30:00Z",
        "ts_sync": True,
        "uptime_ms": 1000,
        "fw_version": "1.0.0",
        "mode": "replay",
        "synthetic": True,
        "model_id": "P2-v1",
        "model_sha256": "a" * 64,
        "tugas": "klasifikasi",
        "label": "etanol & \\input{/etc/passwd} $(rm -rf)",
        "label_idx": 0,
        "skor": [0.9, 0.1],
        "latensi_inferensi_us": 420,
    }

    assert eng.process_message(topic, json.dumps(base).encode()) == "diterima"
    assert eng.process_message(topic, json.dumps(base).encode()) == "duplikat"  # T-MQTT-04 & T-DB-01
    assert eng.process_message(topic, b"{bukan-json") == "ditolak:json_tidak_sah"  # T-ING-01
    bad_v = {**base, "msg_id": "m2", "schema_version": "9.9"}
    assert eng.process_message(topic, json.dumps(bad_v).encode()) == "ditolak:versi_tidak_dikenal"  # T-ING-02
    miss = {k: v for k, v in base.items() if k != "mode"}
    assert eng.process_message(topic, json.dumps(miss).encode()) == "ditolak:medan_hilang:mode"  # T-ING-03
    wrong_id = {**base, "msg_id": "m4", "device_id": "g01-b99"}
    assert eng.process_message(topic, json.dumps(wrong_id).encode()) == "ditolak:id_tidak_cocok"  # T-ING-04
    huge = {**base, "msg_id": "m5", "pad": "A" * 5000}
    assert eng.process_message(topic, json.dumps(huge).encode()) == "ditolak:terlalu_besar"  # T-ING-05

    # Uji V8 (nilai di luar rentang disimpan & ditandai di_luar_rentang=1)
    oob = {**base, "msg_id": "m6-oob", "latensi_inferensi_us": 999_000_000}
    assert eng.process_message(topic, json.dumps(oob).encode()) == "diterima"
    oob_flag = eng.conn.execute("SELECT di_luar_rentang FROM telemetri_inference WHERE msg_id='m6-oob'").fetchone()[0]
    assert oob_flag == 1

    # Cek sanitasi T-SEC-01 & T-SEC-02
    saved_label = eng.conn.execute("SELECT label FROM telemetri_inference WHERE msg_id='g01-b01-test-001'").fetchone()[0]
    assert "\\" not in saved_label and "$" not in saved_label and "&" not in saved_label

    eng.export_evidence(ROOT / "hasil")
    print(f"[LULUS] T-ING-01..05, V8, T-MQTT-04, T-DB-01, T-SEC-01..02 | Counters={eng.counters} | Sanitasi label='{saved_label}'")


def main():
    p = argparse.ArgumentParser(description="Layanan Ingestion Platform 5C")
    p.add_argument("--broker", default=os.getenv("MQTT_BROKER_HOST", "127.0.0.1"))
    p.add_argument("--port", type=int, default=int(os.getenv("MQTT_BROKER_PORT", "1883")))
    p.add_argument("--db", default=str(DEFAULT_DB))
    p.add_argument("--self-test", action="store_true")
    args = p.parse_args()

    if args.self_test:
        run_self_test()
        return

    if mqtt is None:
        raise RuntimeError("paho-mqtt belum terpasang. Jalankan: pip install -r requirements.txt")

    eng = IngestionEngine(Path(args.db))
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="platform-5c-ingestion")
    if os.getenv("MQTT_USERNAME"):
        client.username_pw_set(os.getenv("MQTT_USERNAME"), os.getenv("MQTT_PASSWORD", ""))

    def on_connect(cl, userdata, flags, rc, props=None):
        print(f"Ingestion 5C terhubung ke broker {args.broker}:{args.port} -> subscribe iot5/+/+/+/#")
        cl.subscribe("iot5/+/+/+/#", qos=1)

    def on_message(cl, userdata, msg):
        res = eng.process_message(msg.topic, msg.payload)
        if res != "diterima":
            print(f"[{res}] topic={msg.topic}")
        eng.export_evidence(ROOT / "hasil")

    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(args.broker, args.port, keepalive=30)
    client.loop_forever()


if __name__ == "__main__":
    main()
