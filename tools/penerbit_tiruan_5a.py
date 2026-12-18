#!/usr/bin/env python3
"""
Penerbit Tiruan (Mock Publisher) Kelas 5A — Milestone M2
Menerbitkan muatan MQTT sesuai Kontrak v1.0 dengan penanda WAJIB `"synthetic": true`
untuk menguji platform 5C (ingestion, validasi skema V1-V8, deduplikasi QoS 1, dan LWT)
sebelum papan ESP32-S3 nyata tersedia.
"""

import argparse
import json
import os
import time
from datetime import datetime, timezone

import paho.mqtt.client as mqtt


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_base_payload(device_id: str, msg_id: str, fw_version: str, mode: str, uptime_ms: int) -> dict:
    return {
        "schema_version": "1.0",
        "device_id": device_id,
        "msg_id": msg_id,
        "ts": utc_now_iso(),
        "ts_sync": True,
        "uptime_ms": uptime_ms,
        "fw_version": fw_version,
        "mode": mode,
        "synthetic": True,  # WAJIB true untuk penerbit tiruan (Bagian 1.5)
    }


def main():
    parser = argparse.ArgumentParser(description="Penerbit Tiruan Kelas 5A (Kontrak MQTT v1.0)")
    parser.add_argument("--broker", default=os.getenv("MQTT_BROKER_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.getenv("MQTT_BROKER_PORT", "1883")))
    parser.add_argument("--tenant", default=os.getenv("IOT5_TENANT", "g01"))
    parser.add_argument("--device-id", default=os.getenv("IOT5_DEVICE_ID", "g01-b01"))
    parser.add_argument("--count", type=int, default=10, help="Jumlah pesan inferensi sintetis")
    parser.add_argument("--inject-faults", action="store_true", help="Kirim muatan rusak & duplikat untuk uji T-ING-01..05 & T-MQTT-04")
    args = parser.parse_args()

    prefix = f"iot5/{args.tenant}/{args.device_id}"
    will_payload = {
        **build_base_payload(args.device_id, f"{args.device_id}-will", "1.0.0", "replay", 0),
        "status": "offline",
        "alasan": "will",
        "slot_aktif": "A",
    }

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"stub-5a-{args.device_id}")
    if os.getenv("MQTT_USERNAME"):
        client.username_pw_set(os.getenv("MQTT_USERNAME"), os.getenv("MQTT_PASSWORD", ""))
    client.will_set(f"{prefix}/state/online", json.dumps(will_payload), qos=1, retain=True)
    client.connect(args.broker, args.port, keepalive=30)
    client.loop_start()

    # 1. Publikasi state/online retained
    online_payload = {
        **build_base_payload(args.device_id, f"{args.device_id}-state-0001", "1.0.0", "replay", 100),
        "status": "online",
        "alasan": "boot",
        "slot_aktif": "A",
    }
    client.publish(f"{prefix}/state/online", json.dumps(online_payload), qos=1, retain=True)

    # 2. Publikasi telemetri inferensi sintetis
    for i in range(1, args.count + 1):
        msg_id = f"{args.device_id}-syn-{i:06d}"
        inf_payload = {
            **build_base_payload(args.device_id, msg_id, "1.0.0", "replay", i * 1000),
            "model_id": "P2-v1-stub",
            "model_sha256": "0" * 64,
            "tugas": "klasifikasi",
            "label": "etanol",
            "label_idx": 0,
            "skor": [0.91, 0.03, 0.02, 0.02, 0.01, 0.01],
            "nilai": None,
            "nilai_satuan": None,
            "latensi_inferensi_us": 420,
            "sumber_cuplikan": f"D2:batch08:baris{i:05d}",
        }
        client.publish(f"{prefix}/telemetry/inference", json.dumps(inf_payload), qos=1)
        # Kirim duplikat sengaja untuk pesan pertama bila --inject-faults aktif (uji T-MQTT-04)
        if args.inject_faults and i == 1:
            client.publish(f"{prefix}/telemetry/inference", json.dumps(inf_payload), qos=1)
        time.sleep(0.2)

    # 3. Uji penolakan skema T-ING-01..05 (hanya bila --inject-faults)
    if args.inject_faults:
        client.publish(f"{prefix}/telemetry/inference", "{bukan-json-sah", qos=1)  # V1
        bad_ver = build_base_payload(args.device_id, f"{args.device_id}-badver", "1.0.0", "replay", 5000)
        bad_ver["schema_version"] = "9.9"
        client.publish(f"{prefix}/telemetry/inference", json.dumps(bad_ver), qos=1)  # V2
        missing_field = build_base_payload(args.device_id, f"{args.device_id}-miss", "1.0.0", "replay", 5100)
        del missing_field["mode"]
        client.publish(f"{prefix}/telemetry/inference", json.dumps(missing_field), qos=1)  # V3
        wrong_id = build_base_payload("device-lain", f"{args.device_id}-wrongid", "1.0.0", "replay", 5200)
        client.publish(f"{prefix}/telemetry/inference", json.dumps(wrong_id), qos=1)  # V5
        too_big = build_base_payload(args.device_id, f"{args.device_id}-big", "1.0.0", "replay", 5300)
        too_big["padding"] = "X" * 5000
        client.publish(f"{prefix}/telemetry/inference", json.dumps(too_big), qos=1)  # V6

    # 4. Graceful shutdown state/online
    off_payload = {
        **build_base_payload(args.device_id, f"{args.device_id}-state-0002", "1.0.0", "replay", (args.count + 2) * 1000),
        "status": "offline",
        "alasan": "shutdown",
        "slot_aktif": "A",
    }
    client.publish(f"{prefix}/state/online", json.dumps(off_payload), qos=1, retain=True)
    time.sleep(0.5)
    client.loop_stop()
    client.disconnect()
    print(f"Selesai mengirim {args.count} pesan sintetis (synthetic=true) ke {args.broker}:{args.port}/{prefix}")


if __name__ == "__main__":
    main()
