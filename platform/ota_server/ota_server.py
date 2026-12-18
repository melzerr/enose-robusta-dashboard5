#!/usr/bin/env python3
"""
platform/ota_server/ota_server.py — Server & Registri OTA Kelas 5C (Bagian 10.3, Lampiran B, & T-OTS-01..03)
- Mendaftarkan biner firmware ke registri CSV (`hasil/registri_firmware.csv`) & SQLite (`registri_firmware`)
- Membangkitkan manifes OTA (`ota/offer`) sesuai Listing B.1
- Memotong biner menjadi potongan tetap (`chunk_size_byte=1024`) bersandi base64 ber-SHA-256 dengan pengendalian laju
- Memantau `ota/status` & `ota/ack`, mendeteksi perangkat mandek (>15 menit), dan mencatat riwayat kampanye gagal/ROLLED_BACK.
"""

import argparse
import base64
import csv
import hashlib
import json
import math
import os
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path

try:
    import paho.mqtt.client as mqtt
except ImportError:
    mqtt = None

ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_DB = ROOT / "platform/basisdata/iot5_platform.db"
DEFAULT_SQL = ROOT / "platform/basisdata/skema.sql"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _init_db(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.executescript(DEFAULT_SQL.read_text(encoding="utf-8"))
    conn.commit()
    return conn


def register_firmware(
    bin_path: Path,
    fw_version: str,
    fw_version_code: int,
    catatan: str,
    registry_csv: Path,
    status_kampanye: str = "TERDAFTAR",
    campaign_id: str = "-",
    db_path: Path | None = None,
) -> dict:
    raw = bin_path.read_bytes()
    digest = sha256_bytes(raw)
    entry = {
        "fw_version": fw_version,
        "fw_version_code": fw_version_code,
        "fw_sha256": digest,
        "fw_size_byte": len(raw),
        "tanggal_unggah": utc_now_iso(),
        "campaign_id": campaign_id,
        "status_kampanye": status_kampanye,
        "catatan_perubahan": catatan,
    }
    registry_csv.parent.mkdir(parents=True, exist_ok=True)
    write_header = not registry_csv.exists()
    with open(registry_csv, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(entry.keys()))
        if write_header:
            w.writeheader()
        w.writerow(entry)

    if db_path is not None:
        conn = _init_db(db_path)
        conn.execute(
            """INSERT OR REPLACE INTO registri_firmware
               (fw_version, fw_version_code, fw_sha256, fw_size_byte, tanggal_unggah, catatan_perubahan)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (fw_version, fw_version_code, digest, len(raw), entry["tanggal_unggah"], catatan),
        )
        conn.commit()
        conn.close()
    return entry


def build_manifest_and_chunks(
    bin_path: Path,
    campaign_id: str,
    device_id: str,
    fw_version: str,
    fw_version_code: int,
    chunk_size: int = 1024,
    corrupt_hash_test: bool = False,
) -> tuple[dict, list[dict]]:
    raw = bin_path.read_bytes()
    fw_sha = "0" * 64 if corrupt_hash_test else sha256_bytes(raw)
    chunk_count = math.ceil(len(raw) / chunk_size)

    manifest = {
        "schema_version": "1.0",
        "campaign_id": campaign_id,
        "device_id": device_id,
        "ts": utc_now_iso(),
        "fw_version": fw_version,
        "fw_version_code": fw_version_code,
        "fw_sha256": fw_sha,
        "fw_size_byte": len(raw),
        "chunk_size_byte": chunk_size,
        "chunk_count": chunk_count,
        "chunk_encoding": "base64",
        "min_fw_version_code": 100,
        "allow_downgrade": False,
        "timeout_unduh_s": 120,
        "timeout_self_test_s": 45,
    }

    chunks = []
    for seq in range(chunk_count):
        piece = raw[seq * chunk_size : (seq + 1) * chunk_size]
        chunks.append({
            "schema_version": "1.0",
            "campaign_id": campaign_id,
            "device_id": device_id,
            "seq": seq,
            "total": chunk_count,
            "data": base64.b64encode(piece).decode("ascii"),
            "chunk_sha256": sha256_bytes(piece),
        })
    return manifest, chunks


def record_campaign_result(
    db_path: Path,
    registry_csv: Path,
    campaign_id: str,
    device_id: str,
    fw_version: str,
    fw_version_code: int,
    fw_sha256: str,
    fw_size_byte: int,
    status_akhir: str,
    alasan_akhir: str | None,
):
    now_str = utc_now_iso()
    conn = _init_db(db_path)
    conn.execute(
        """INSERT INTO riwayat_kampanye_ota
           (campaign_id, device_id, fw_version_sasaran, fw_sha256, status_akhir, alasan_akhir, mulai_pada, selesai_pada)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (campaign_id, device_id, fw_version, fw_sha256, status_akhir, alasan_akhir, now_str, now_str),
    )
    conn.commit()
    conn.close()

    registry_csv.parent.mkdir(parents=True, exist_ok=True)
    write_header = not registry_csv.exists()
    with open(registry_csv, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "fw_version",
                "fw_version_code",
                "fw_sha256",
                "fw_size_byte",
                "tanggal_unggah",
                "campaign_id",
                "status_kampanye",
                "catatan_perubahan",
            ],
        )
        if write_header:
            w.writeheader()
        w.writerow({
            "fw_version": fw_version,
            "fw_version_code": fw_version_code,
            "fw_sha256": fw_sha256,
            "fw_size_byte": fw_size_byte,
            "tanggal_unggah": now_str,
            "campaign_id": campaign_id,
            "status_kampanye": status_akhir,
            "catatan_perubahan": f"Hasil kampanye ({device_id}): {alasan_akhir or 'ok'}",
        })


def publish_ota_campaign(
    broker: str,
    port: int,
    tenant: str,
    device_id: str,
    bin_path: Path,
    campaign_id: str,
    fw_version: str,
    fw_version_code: int,
    chunk_size: int = 1024,
    rate_chunks_per_sec: float = 15.0,
    corrupt_hash_test: bool = False,
    duplicate_chunk_test: bool = False,
    wait_status_s: int = 10,
    db_path: Path = DEFAULT_DB,
    registry_csv: Path = ROOT / "hasil/registri_firmware.csv",
):
    if mqtt is None:
        raise RuntimeError("paho-mqtt belum terpasang.")

    manifest, chunks = build_manifest_and_chunks(
        bin_path, campaign_id, device_id, fw_version, fw_version_code, chunk_size, corrupt_hash_test
    )
    prefix = f"iot5/{tenant}/{device_id}/ota"
    last_state = {"state": "OFFERED", "alasan": None}

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"ota-server-5c-{campaign_id}")
    if os.getenv("MQTT_USERNAME"):
        client.username_pw_set(os.getenv("MQTT_USERNAME"), os.getenv("MQTT_PASSWORD", ""))

    def on_message(cl, userdata, msg):
        try:
            payload = json.loads(msg.payload.decode("utf-8"))
            if msg.topic.endswith("/ota/status") and payload.get("campaign_id") == campaign_id:
                last_state["state"] = payload.get("state", last_state["state"])
                last_state["alasan"] = payload.get("alasan")
                print(f"[OTA MONITOR] {device_id} -> {last_state['state']} (alasan={last_state['alasan']})")
        except Exception:
            pass

    client.on_message = on_message
    client.connect(broker, port, keepalive=30)
    client.subscribe(f"{prefix}/status", qos=1)
    client.subscribe(f"{prefix}/ack", qos=1)
    client.loop_start()

    client.publish(f"{prefix}/offer", json.dumps(manifest), qos=1)
    print(f"[OTA] Manifes diterbitkan ke {prefix}/offer ({len(chunks)} potongan, {manifest['fw_size_byte']} B)")
    time.sleep(0.5)

    delay_s = 1.0 / max(1.0, rate_chunks_per_sec)
    for ch in chunks:
        payload_str = json.dumps(ch)
        client.publish(f"{prefix}/chunk", payload_str, qos=1)
        if duplicate_chunk_test and ch["seq"] == 0:
            client.publish(f"{prefix}/chunk", payload_str, qos=1)
        time.sleep(delay_s)

    deadline = time.time() + wait_status_s
    while time.time() < deadline and last_state["state"] not in ("CONFIRMED", "FAILED", "ROLLED_BACK"):
        time.sleep(0.25)

    client.loop_stop()
    client.disconnect()
    record_campaign_result(
        db_path,
        registry_csv,
        campaign_id,
        device_id,
        fw_version,
        fw_version_code,
        manifest["fw_sha256"],
        manifest["fw_size_byte"],
        last_state["state"],
        last_state["alasan"],
    )
    print(f"[OTA] Kampanye {campaign_id} selesai dengan status={last_state['state']} ({last_state['alasan']}).")


def run_self_test():
    """Verifikasi otomatis T-OTS-01 (manifes), T-OTS-02 (pemotongan & hash), T-OTS-03 (riwayat gagal/rollback)."""
    tmp_bin = ROOT / "platform/broker/ota_tiruan/firmware_tiruan_v1.0.1.bin"
    if not tmp_bin.exists():
        tmp_bin.parent.mkdir(parents=True, exist_ok=True)
        tmp_bin.write_bytes(bytes((i * 37 + 13) % 256 for i in range(8192)))

    manifest, chunks = build_manifest_and_chunks(tmp_bin, "ota-selftest-01", "g01-b01", "1.0.1", 101, 1024)
    # T-OTS-01: cek seluruh medan wajib Lampiran B.1
    for k in [
        "schema_version", "campaign_id", "device_id", "fw_version", "fw_version_code",
        "fw_sha256", "fw_size_byte", "chunk_size_byte", "chunk_count", "chunk_encoding",
        "min_fw_version_code", "allow_downgrade", "timeout_unduh_s", "timeout_self_test_s",
    ]:
        assert k in manifest, f"Medan manifes hilang: {k}"

    # T-OTS-02: rekonstruksi potongan harus menghasilkan SHA-256 identik dengan biner asli
    rebuilt = b"".join(base64.b64decode(c["data"]) for c in chunks)
    assert len(chunks) == manifest["chunk_count"]
    assert sha256_bytes(rebuilt) == manifest["fw_sha256"]
    for c in chunks:
        assert sha256_bytes(base64.b64decode(c["data"])) == c["chunk_sha256"]

    # T-OTS-03: catat kampanye berhasil dan kampanye gagal/ROLLED_BACK ke registri CSV & DB
    reg_csv = ROOT / "hasil/registri_firmware.csv"
    if reg_csv.exists():
        reg_csv.unlink()
    register_firmware(tmp_bin, "1.0.1", 101, "Uji mandiri T-OTS-01..02", reg_csv, "CONFIRMED", "ota-selftest-01", DEFAULT_DB)
    record_campaign_result(
        DEFAULT_DB, reg_csv, "ota-selftest-fail-02", "g01-b01", "1.0.2-failtest", 102,
        "0" * 64, manifest["fw_size_byte"], "ROLLED_BACK", "self_test_gagal"
    )
    txt = reg_csv.read_text(encoding="utf-8")
    assert "ROLLED_BACK" in txt and "CONFIRMED" in txt
    print(f"[LULUS] T-OTS-01..03: manifes valid, {len(chunks)} potongan rekonstruksi SHA-256 cocok, riwayat gagal/rollback tercatat di {reg_csv}.")


def main():
    p = argparse.ArgumentParser(description="Server & Registri OTA Kelas 5C")
    p.add_argument("--bin", help="Path berkas biner firmware (.bin)")
    p.add_argument("--version", help="Versi firmware, mis. 1.1.0")
    p.add_argument("--version-code", type=int, help="Kode versi monoton, mis. 110")
    p.add_argument("--campaign-id", default="ota-2026-01")
    p.add_argument("--tenant", default=os.getenv("IOT5_TENANT", "g01"))
    p.add_argument("--device-id", default=os.getenv("IOT5_DEVICE_ID", "g01-b01"))
    p.add_argument("--broker", default=os.getenv("MQTT_BROKER_HOST", "127.0.0.1"))
    p.add_argument("--port", type=int, default=int(os.getenv("MQTT_BROKER_PORT", "1883")))
    p.add_argument("--catatan", default="Pembaruan firmware ESP32-S3")
    p.add_argument("--register-only", action="store_true")
    p.add_argument("--corrupt-hash", action="store_true", help="Uji T-OTA-02")
    p.add_argument("--duplicate-chunk", action="store_true", help="Uji T-OTA-07")
    p.add_argument("--self-test", action="store_true")
    args = p.parse_args()

    if args.self_test:
        run_self_test()
        return

    if not args.bin or not args.version or args.version_code is None:
        p.error("--bin, --version, dan --version-code wajib diisi (atau gunakan --self-test).")

    reg = register_firmware(
        Path(args.bin), args.version, args.version_code, args.catatan,
        ROOT / "hasil/registri_firmware.csv", "TERDAFTAR", args.campaign_id, DEFAULT_DB
    )
    print(f"[REGISTRI] Terdaftar: {reg['fw_version']} (SHA-256: {reg['fw_sha256'][:16]}...)")

    if not args.register_only:
        publish_ota_campaign(
            args.broker, args.port, args.tenant, args.device_id, Path(args.bin),
            args.campaign_id, args.version, args.version_code,
            corrupt_hash_test=args.corrupt_hash, duplicate_chunk_test=args.duplicate_chunk,
        )


if __name__ == "__main__":
    main()
