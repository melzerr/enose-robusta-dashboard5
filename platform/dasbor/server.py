#!/usr/bin/env python3
"""
platform/dasbor/server.py — Dasbor Operasional Kelas 5C (Bagian 11.4, D1-D6, T-DSH-01..03)
Menyajikan API JSON `/api/d1-d6` dan halaman web pemantauan pada http://127.0.0.1:8050
langsung dari basis data SQLite 5C (`platform/basisdata/iot5_platform.db`).
"""

import argparse
import html
import json
import sqlite3
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_DB = ROOT / "platform/basisdata/iot5_platform.db"
STALLED_THRESHOLD_SEC = 15 * 60  # Bagian 10.3 & Pertanyaan C9: > 15 menit = mandek


def _parse_ts(ts_str: str | None) -> datetime | None:
    if not ts_str:
        return None
    try:
        return datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
    except Exception:
        return None


def query_d1_d6(db_path: Path, window_minutes: int = 60, now_dt: datetime | None = None) -> dict:
    now_dt = now_dt or datetime.now(timezone.utc)
    if not db_path.exists():
        return {
            "generated_at": now_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "d1_d2_devices": [],
            "d3_inference": [],
            "d4_ota": [],
            "d5_ingestion": {"diterima": 0, "ditolak": 0, "duplikat": 0, "laju_penolakan_persen": 0.0, "surat_mati": []},
            "d6_alarms": [],
        }

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row

    # D1 & D2: 3 keadaan perangkat (daring, luring dengan pemberitahuan, luring hilang kontak)
    #          + fw_version diambil dari telemetri (BUKAN dari registri unggahan!)
    state_rows = conn.execute(
        """SELECT s.device_id, s.ts_efektif, s.status, s.alasan, s.slot_aktif, s.fw_version
           FROM kejadian_state_online s
           INNER JOIN (
               SELECT device_id, MAX(id) AS max_id FROM kejadian_state_online GROUP BY device_id
           ) latest ON s.id = latest.max_id
           ORDER BY s.device_id"""
    ).fetchall()

    tel_fw = {}
    for r in conn.execute(
        """SELECT t.device_id, t.fw_version, t.ts_efektif, t.mode
           FROM telemetri_inference t
           INNER JOIN (
               SELECT device_id, MAX(id) AS max_id FROM telemetri_inference GROUP BY device_id
           ) latest ON t.id = latest.max_id"""
    ).fetchall():
        tel_fw[r["device_id"]] = dict(r)

    devices = []
    seen_devs = set()
    for r in state_rows:
        dev = r["device_id"]
        seen_devs.add(dev)
        if r["status"] == "online":
            keadaan = "daring"
        elif r["alasan"] == "shutdown":
            keadaan = "luring_pemberitahuan"
        else:
            keadaan = "luring_hilang_kontak"  # alasan == "will" atau putus tak terkendali
        # D2: fw_version wajib dari telemetri (fallback ke state bila belum ada telemetri)
        fw_from_tel = tel_fw.get(dev, {}).get("fw_version") or r["fw_version"]
        devices.append({
            "device_id": dev,
            "keadaan": keadaan,
            "status_raw": r["status"],
            "alasan": r["alasan"],
            "slot_aktif": r["slot_aktif"],
            "fw_version_telemetri": fw_from_tel,
            "sumber_fw": "telemetri_inference" if dev in tel_fw else "state_online",
            "mode_terakhir": tel_fw.get(dev, {}).get("mode", "-"),
            "ts_terakhir": tel_fw.get(dev, {}).get("ts_efektif") or r["ts_efektif"],
        })
    for dev, tinfo in tel_fw.items():
        if dev not in seen_devs:
            devices.append({
                "device_id": dev,
                "keadaan": "daring",
                "status_raw": "online",
                "alasan": "telemetri_aktif",
                "slot_aktif": "-",
                "fw_version_telemetri": tinfo["fw_version"],
                "sumber_fw": "telemetri_inference",
                "mode_terakhir": tinfo["mode"],
                "ts_terakhir": tinfo["ts_efektif"],
            })

    # D3: Deret waktu hasil inferensi terakhir per perangkat dengan penyaring rentang waktu
    d3_rows = [
        dict(r)
        for r in conn.execute(
            """SELECT device_id, ts_efektif, fw_version, mode, synthetic, label, label_idx, latensi_inferensi_us, latensi_ujung_ms
               FROM telemetri_inference
               ORDER BY id DESC LIMIT 100"""
        ).fetchall()
    ]
    if window_minutes > 0:
        filtered = []
        for r in d3_rows:
            dt = _parse_ts(r["ts_efektif"])
            if dt is None or (now_dt - dt).total_seconds() <= window_minutes * 60:
                filtered.append(r)
        d3_rows = filtered

    # D4: Kemajuan kampanye OTA per perangkat + deteksi perangkat mandek (> 15 menit)
    ota_rows = conn.execute(
        """SELECT o.*
           FROM kampanye_ota o
           INNER JOIN (
               SELECT device_id, MAX(id) AS max_id FROM kampanye_ota GROUP BY device_id
           ) latest ON o.id = latest.max_id
           ORDER BY o.device_id"""
    ).fetchall()
    d4_ota = []
    for r in ota_rows:
        dt = _parse_ts(r["ts_efektif"])
        elapsed_s = max(0, int((now_dt - dt).total_seconds())) if dt else 0
        in_progress = r["state"] in ("OFFERED", "DOWNLOADING", "VERIFYING", "READY_TO_BOOT", "REBOOTING", "SELF_TEST")
        mandek = bool(in_progress and elapsed_s > STALLED_THRESHOLD_SEC)
        d4_ota.append({
            "campaign_id": r["campaign_id"],
            "device_id": r["device_id"],
            "state": r["state"],
            "alasan": r["alasan"],
            "chunk_diterima": r["chunk_diterima"],
            "chunk_total": r["chunk_total"],
            "fw_version_berjalan": r["fw_version_berjalan"],
            "fw_version_sasaran": r["fw_version_sasaran"],
            "lama_di_keadaan_detik": elapsed_s,
            "mandek": mandek,
        })

    # D5: Penghitung kesehatan penerimaan & surat mati
    cnt = {"diterima": 0, "ditolak": 0, "duplikat": 0}
    for r in conn.execute("SELECT status_hasil, COUNT(*) AS c FROM log_penerimaan GROUP BY status_hasil").fetchall():
        cnt[r["status_hasil"]] = int(r["c"])
    total_masuk = cnt["diterima"] + cnt["ditolak"] + cnt["duplikat"]
    laju_tolak = round((cnt["ditolak"] / total_masuk * 100.0) if total_masuk > 0 else 0.0, 2)
    dead_letters = [
        dict(r)
        for r in conn.execute(
            "SELECT ts_terima, topik_asal, alasan_tolak, ukuran_byte FROM surat_mati ORDER BY id DESC LIMIT 20"
        ).fetchall()
    ]

    # D6: Daftar alarm aktif & riwayatnya (sudah tersanitasi)
    alarms = [
        dict(r)
        for r in conn.execute(
            "SELECT device_id, ts_efektif, jenis, tingkat, nilai_pemicu, ambang, pesan_bersih FROM kejadian_alarm ORDER BY id DESC LIMIT 30"
        ).fetchall()
    ]

    conn.close()
    return {
        "generated_at": now_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "d1_d2_devices": devices,
        "d3_inference": d3_rows,
        "d4_ota": d4_ota,
        "d5_ingestion": {**cnt, "laju_penolakan_persen": laju_tolak, "surat_mati": dead_letters},
        "d6_alarms": alarms,
    }


def render_html(data: dict) -> str:
    dev_rows = "".join(
        f"<tr><td>{html.escape(d['device_id'])}</td><td><b>{html.escape(d['keadaan'])}</b> ({html.escape(d['alasan'])})</td>"
        f"<td>{html.escape(d['fw_version_telemetri'])} <small>({html.escape(d['sumber_fw'])})</small></td>"
        f"<td>{html.escape(d['slot_aktif'])}</td><td>{html.escape(d['mode_terakhir'])}</td></tr>"
        for d in data["d1_d2_devices"]
    ) or "<tr><td colspan='5'>Belum ada perangkat terdaftar.</td></tr>"

    ota_rows = "".join(
        f"<tr><td>{html.escape(o['campaign_id'])}</td><td>{html.escape(o['device_id'])}</td>"
        f"<td>{html.escape(o['state'])}</td><td>{o['chunk_diterima']}/{o['chunk_total']}</td>"
        f"<td>{o['lama_di_keadaan_detik']}s {'<b>[MANDEK >15m]</b>' if o['mandek'] else ''}</td></tr>"
        for o in data["d4_ota"]
    ) or "<tr><td colspan='5'>Belum ada kampanye OTA.</td></tr>"

    alarm_rows = "".join(
        f"<tr><td>{html.escape(a['ts_efektif'])}</td><td>{html.escape(a['device_id'])}</td>"
        f"<td>{html.escape(a['tingkat'])}</td><td>{html.escape(a['jenis'])}</td><td>{html.escape(a['pesan_bersih'])}</td></tr>"
        for a in data["d6_alarms"]
    ) or "<tr><td colspan='5'>Tidak ada alarm.</td></tr>"

    ing = data["d5_ingestion"]
    return f"""<!doctype html>
<html lang="id"><head><meta charset="utf-8"><title>Dasbor Operasional Platform 5C (D1-D6)</title>
<style>
body{{font-family:system-ui,sans-serif;background:#0f172a;color:#e2e8f0;margin:20px}}
h1,h2{{color:#38bdf8}} table{{border-collapse:collapse;width:100%;margin-bottom:18px;background:#1e293b}}
th,td{{border:1px solid #334155;padding:8px;text-align:left;font-size:13px}} th{{background:#0f172a}}
.kpi{{display:flex;gap:12px;margin-bottom:16px}} .card{{background:#1e293b;padding:12px 16px;border-radius:8px;border:1px solid #334155}}
</style></head><body>
<h1>Dasbor Pemantauan Platform IoT5 — Kelas 5C (D1–D6)</h1>
<p>Pembaruan UTC: {html.escape(data['generated_at'])} | Sumber: SQLite Platform 5C | API: <a style="color:#38bdf8" href="/api/d1-d6">/api/d1-d6</a></p>
<div class="kpi">
  <div class="card"><b>D5 Diterima:</b> {ing['diterima']}</div>
  <div class="card"><b>D5 Ditolak (Surat Mati):</b> {ing['ditolak']} ({ing['laju_penolakan_persen']}%)</div>
  <div class="card"><b>D5 Duplikat Dibuang:</b> {ing['duplikat']}</div>
</div>
<h2>D1 & D2 — Daftar Perangkat (3 Keadaan) & Versi Firmware dari Telemetri</h2>
<table><thead><tr><th>Device ID</th><th>Keadaan (D1)</th><th>FW Version (D2)</th><th>Slot</th><th>Mode</th></tr></thead><tbody>{dev_rows}</tbody></table>
<h2>D4 — Kemajuan Kampanye OTA & Deteksi Perangkat Mandek (&gt;15 menit)</h2>
<table><thead><tr><th>Campaign</th><th>Device</th><th>Keadaan</th><th>Potongan</th><th>Lama / Status</th></tr></thead><tbody>{ota_rows}</tbody></table>
<h2>D6 — Daftar Alarm Tersanitasi</h2>
<table><thead><tr><th>Waktu</th><th>Device</th><th>Tingkat</th><th>Jenis</th><th>Pesan</th></tr></thead><tbody>{alarm_rows}</tbody></table>
</body></html>"""


def make_handler(db_path: Path):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            parsed = urlparse(self.path)
            qs = parse_qs(parsed.query)
            win = int(qs.get("window_min", ["0"])[0])
            data = query_d1_d6(db_path, window_minutes=win)
            if parsed.path == "/api/d1-d6":
                body = json.dumps(data, indent=2).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.end_headers()
                self.wfile.write(body)
            else:
                body = render_html(data).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(body)

        def log_message(self, fmt, *args):
            pass

    return Handler


def main():
    p = argparse.ArgumentParser(description="Server Dasbor Operasional Kelas 5C (D1-D6)")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8050)
    p.add_argument("--db", default=str(DEFAULT_DB))
    args = p.parse_args()

    srv = ThreadingHTTPServer((args.host, args.port), make_handler(Path(args.db)))
    print(f"[DASBOR 5C] Berjalan di http://{args.host}:{args.port} (DB: {args.db})")
    srv.serve_forever()


if __name__ == "__main__":
    main()
