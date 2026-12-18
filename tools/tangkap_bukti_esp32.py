#!/usr/bin/env python3
"""
tools/tangkap_bukti_esp32.py — Menangkap Keluaran Nyata dari Papan Fisik ESP32-S3 (COM6)
dan Memverifikasi Integrasi ke Platform Ingestion 5C:
- hasil/uji_acuan_papan.csv (100 vektor acuan, T-INF-01..02)
- hasil/waktu_inferensi.csv (1000 iterasi waktu inferensi, T-INF-03)
- hasil/replay_hasil.csv (mode replay berlabel, T-RPL-01)
- hasil/live_rekaman.csv (mode live ADS1115 + DHT22 fisik, T-LIV-01)
- hasil/ota_status_T-OTA-01.log .. T-OTA-07.log (log transisi 10-keadaan + SHA-256 di papan)
- Menyalurkan seluruh @MQTT_V1 nyata dari ESP32-S3 ke IngestionEngine 5C (T-MQTT-01)
"""

import argparse
import csv
import json
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "platform/ingestion"))
from ingestion_service import IngestionEngine


def main():
    p = argparse.ArgumentParser(description="Tangkap bukti nyata dari ESP32-S3 via Serial COM")
    p.add_argument("--port", default="COM6")
    p.add_argument("--baud", type=int, default=115200)
    p.add_argument("--duration", type=int, default=35, help="Durasi perekaman detik")
    p.add_argument("--trigger-bench", action="store_true", help="Kirim perintah IOT5_BENCH bila tidak baru boot")
    args = p.parse_args()

    import serial  # pyserial

    ser = serial.Serial(args.port, args.baud, timeout=0.5)
    # Reset lembut via DTR/RTS jika tidak memakai --trigger-bench? Tidak perlu toggle paksa, cukup baca atau kirim IOT5_BENCH
    time.sleep(0.5)
    if args.trigger_bench:
        ser.write(b"IOT5_BENCH\n")
        ser.flush()

    acuan_rows = []
    latensi_rows = []
    replay_rows = []
    live_rows = []
    ota_logs = defaultdict(list)
    mqtt_msgs = []
    raw_lines = []
    summary = {}

    t_end = time.time() + args.duration
    bench_seen = False
    bench_done = False
    bench_triggered = args.trigger_bench
    t_start = time.time()

    print(f"[CAPTURE] Membaca serial nyata dari {args.port} ({args.baud} baud) selama maks {args.duration}s...")
    while time.time() < t_end:
        line_b = ser.readline()
        if not line_b:
            # Jika setelah 5 detik belum terlihat @IOT5_BENCH_BEGIN, picu via perintah serial
            if not bench_seen and not bench_triggered and (time.time() - t_start) > 5.0:
                print("[CAPTURE] Memicu IOT5_BENCH melalui UART...")
                ser.write(b"IOT5_BENCH\n")
                ser.flush()
                bench_triggered = True
            continue

        line = line_b.decode("utf-8", errors="replace").strip()
        if not line:
            continue
        raw_lines.append(line)

        if line.startswith("@IOT5_BENCH_BEGIN"):
            bench_seen = True
            print(f"[ESP32] {line}")
        elif line.startswith("@IOT5_BENCH_END"):
            bench_done = True
            print(f"[ESP32] {line}")
        elif line.startswith("@ACUAN,"):
            parts = line.split(",")[1:]
            if len(parts) == 9:
                acuan_rows.append(parts)
        elif line.startswith("@ACUAN_RINGKASAN,"):
            summary["acuan"] = line
            print(f"[ESP32] {line}")
        elif line.startswith("@LATENSI,"):
            parts = line.split(",")[1:]
            if len(parts) == 2:
                latensi_rows.append(parts)
        elif line.startswith("@LATENSI_RINGKASAN,"):
            summary["latensi"] = line
            print(f"[ESP32] {line}")
        elif line.startswith("@REPLAY_CSV,"):
            parts = line.split(",")[1:]
            if len(parts) == 6:
                replay_rows.append(parts)
        elif line.startswith("@LIVE_CSV,"):
            parts = line.split(",")[1:]
            if len(parts) == 11:
                live_rows.append([datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")] + parts)
        elif line.startswith("@OTA_LOG,"):
            _, kode, payload = line.split(",", 2)
            ota_logs[kode].append(payload)
        elif line.startswith("@MQTT_V1,"):
            _, topic, payload = line.split(",", 2)
            mqtt_msgs.append((topic, payload))
        elif line.startswith(">>> [WIFI]") or line.startswith(">>> [OTA]") or line.startswith(">>> [THINGSBOARD]"):
            print(f"[ESP32] {line}")

        # Berhenti lebih cepat jika bench selesai & minimal 12 sampel mode live sudah terekam
        if bench_done and len(live_rows) >= 12:
            break

    ser.close()

    out_dir = ROOT / "hasil"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "esp32_serial_capture.log").write_text("\n".join(raw_lines) + "\n", encoding="utf-8")

    if acuan_rows:
        with open(out_dir / "uji_acuan_papan.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["idx_uji", "batch", "label_asli", "pred_python", "skor_python", "pred_esp32", "skor_esp32", "selisih_skor", "latensi_us"])
            w.writerows(acuan_rows[:100])

    if latensi_rows:
        with open(out_dir / "waktu_inferensi.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["iterasi", "latensi_us"])
            w.writerows(latensi_rows[:1000])
        # Tulis juga dat/waktu_inferensi_cdf.dat untuk gnuplot
        vals = sorted(int(r[1]) for r in latensi_rows[:1000])
        cdf_dat = ROOT / "dok/dat/waktu_inferensi_cdf.dat"
        cdf_dat.parent.mkdir(parents=True, exist_ok=True)
        with open(cdf_dat, "w", encoding="utf-8") as f:
            f.write("# latensi_us proporsi_kumulatif\n")
            n = len(vals)
            for idx, v in enumerate(vals, start=1):
                f.write(f"{v} {idx / n:.6f}\n")

    if replay_rows:
        with open(out_dir / "replay_hasil.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["idx_uji", "batch", "label_acuan", "label_prediksi", "skor_maks", "latensi_us"])
            w.writerows(replay_rows[:100])

    if live_rows:
        with open(out_dir / "live_rekaman.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["ts_utc", "uptime_ms", "mq6", "mq135", "mq3", "mq7", "tgs2611", "tgs2602", "tgs2600", "tgs2620", "dht1_temp", "dht1_hum"])
            w.writerows(live_rows)

    for kode, lines in sorted(ota_logs.items()):
        (out_dir / f"ota_status_{kode}.log").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Integrasi 5A -> 5C: Masukkan semua pesan @MQTT_V1 nyata dari ESP32-S3 ke IngestionEngine 5C!
    db_path = ROOT / "platform/basisdata/iot5_platform.db"
    eng = IngestionEngine(db_path)
    ing_ok = 0
    ing_reject = 0
    ing_dup = 0
    for topic, payload in mqtt_msgs:
        res = eng.process_message(topic, payload.encode("utf-8"))
        if res == "diterima":
            ing_ok += 1
        elif res == "duplikat":
            ing_dup += 1
        else:
            ing_reject += 1
            print(f"[INGESTION REJECT] {res} | {topic}")
    # Masukkan juga log ota_status nyata dari papan ke DB 5C
    for kode, lines in sorted(ota_logs.items()):
        for payload in lines:
            res = eng.process_message("iot5/g01/g01-b01/ota/status", payload.encode("utf-8"))
            if res == "diterima":
                ing_ok += 1
    eng.export_evidence(out_dir)

    report = {
        "port": args.port,
        "acuan_count": len(acuan_rows),
        "latensi_count": len(latensi_rows),
        "replay_count": len(replay_rows),
        "live_count": len(live_rows),
        "ota_logs_count": {k: len(v) for k, v in sorted(ota_logs.items())},
        "mqtt_v1_from_esp32": len(mqtt_msgs),
        "ingestion_5c": {"diterima": ing_ok, "ditolak": ing_reject, "duplikat": ing_dup},
        "summary": summary,
    }
    (out_dir / "ringkasan_uji_esp32.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("[SELESAI CAPTURE ESP32]", json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
