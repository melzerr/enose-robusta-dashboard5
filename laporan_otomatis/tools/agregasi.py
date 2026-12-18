#!/usr/bin/env python3
"""
laporan_otomatis/tools/agregasi.py — Tahap 1 & 2 Gambar 12.1
Membaca dan mengeksekusi kueri tersimpan di `laporan_otomatis/query/agregasi_periode.sql`
(menyaring synthetic = 0 dan di_luar_rentang = 0), lalu menulis berkas .dat numerik untuk gnuplot.
"""

import argparse
import json
import sqlite3
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SQL_QUERY = ROOT / "query/agregasi_periode.sql"

OTA_STATE_CODE = {
    "DOWNLOADING": 1,
    "VERIFYING": 2,
    "SELF_TEST": 3,
    "CONFIRMED": 4,
    "FAILED": 5,
    "ROLLED_BACK": 6,
}


def load_named_queries(sql_path: Path) -> dict[str, str]:
    queries = {}
    current_name = None
    buf = []
    for line in sql_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith("-- @query:"):
            if current_name and buf:
                queries[current_name] = "\n".join(buf).strip()
            current_name = stripped.split(":", 1)[1].strip()
            buf = []
        elif not stripped.startswith("--"):
            buf.append(line)
    if current_name and buf:
        queries[current_name] = "\n".join(buf).strip()
    return queries


def _parse_iso(ts_str: str) -> datetime | None:
    try:
        return datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
    except Exception:
        return None


def main():
    p = argparse.ArgumentParser(description="Agregasi data periode laporan otomatis 5C")
    p.add_argument("--db", default="platform/basisdata/iot5_platform.db")
    p.add_argument("--sql", default=str(DEFAULT_SQL_QUERY))
    p.add_argument("--awal", required=True, help="Tanggal/waktu awal ISO, mis. 2026-12-01")
    p.add_argument("--akhir", required=True, help="Tanggal/waktu akhir ISO, mis. 2026-12-31T23:59:59Z")
    p.add_argument("--keluar", default="laporan_otomatis/dat")
    args = p.parse_args()

    out_dir = Path(args.keluar)
    out_dir.mkdir(parents=True, exist_ok=True)
    db_path = Path(args.db)
    queries = load_named_queries(Path(args.sql))
    params = {"awal": args.awal, "akhir": args.akhir}

    inf_rows, excluded_count, log_rows, dead_rows, state_rows, ota_rows = [], 0, [], [], [], []
    if db_path.exists():
        conn = sqlite3.connect(str(db_path))
        inf_rows = conn.execute(queries["inference_sah"], params).fetchall()
        excluded_count = int(conn.execute(queries["baris_dikecualikan"], params).fetchone()[0])
        try:
            log_rows = conn.execute(queries["log_penerimaan"], params).fetchall()
        except sqlite3.OperationalError:
            log_rows = []
        dead_rows = conn.execute(queries["surat_mati"], params).fetchall()
        state_rows = conn.execute(queries["state_online"], params).fetchall()
        ota_rows = conn.execute(queries["ota_status"], params).fetchall()
        conn.close()

    bundle = {
        "periode_awal": args.awal,
        "periode_akhir": args.akhir,
        "baris_dipakai": len(inf_rows),
        "baris_dikecualikan": excluded_count,
        "inference_rows": inf_rows,
        "log_penerimaan": log_rows,
        "surat_mati_rows": dead_rows,
        "state_rows": state_rows,
        "ota_rows": ota_rows,
    }
    (out_dir / "agregasi.json").write_text(json.dumps(bundle, indent=2), encoding="utf-8")

    # 1. dat/latensi_cdf.dat (kolom angka murni: latensi_ms proporsi_kumulatif)
    lats = sorted([float(r[6]) for r in inf_rows if r[6] is not None])
    with open(out_dir / "latensi_cdf.dat", "w", encoding="utf-8") as f:
        f.write("# latensi_ms proporsi_kumulatif\n")
        if lats:
            n = len(lats)
            for i, val in enumerate(lats, start=1):
                f.write(f"{val:.4f} {i / n:.6f}\n")
        else:
            f.write("0.0 0.0\n")

    # 2. dat/penerimaan_per_jam.dat (indeks_jam diterima ditolak duplikat)
    by_hour = defaultdict(lambda: {"diterima": 0, "ditolak": 0, "duplikat": 0})
    for ts, _dev, _sub, st in log_rows:
        hr = ts[:13]
        if st in by_hour[hr]:
            by_hour[hr][st] += 1
    with open(out_dir / "penerimaan_per_jam.dat", "w", encoding="utf-8") as f:
        f.write("# jam_idx diterima ditolak duplikat\n")
        if by_hour:
            for idx, hr in enumerate(sorted(by_hour.keys()), start=1):
                c = by_hour[hr]
                f.write(f"{idx} {c['diterima']} {c['ditolak']} {c['duplikat']}\n")
        else:
            f.write("1 0 0 0\n")

    # 3. dat/sebaran_label.dat (indeks_label jumlah)
    lbl_cnt = Counter(r[4] for r in inf_rows if r[4] is not None)
    with open(out_dir / "sebaran_label.dat", "w", encoding="utf-8") as f:
        f.write("# kelas_idx jumlah\n")
        if lbl_cnt:
            for idx, (_lbl, cnt) in enumerate(sorted(lbl_cnt.items()), start=1):
                f.write(f"{idx} {cnt}\n")
        else:
            f.write("1 0\n")

    # 4. dat/ota_timeline.dat (sesuai Listing D.6: indeks_perangkat t_mulai_s t_selesai_s kode_keadaan)
    with open(out_dir / "ota_timeline.dat", "w", encoding="utf-8") as f:
        f.write("# indeks_perangkat t_mulai_s t_selesai_s kode_keadaan\n")
        dev_order = {}
        by_camp_dev = defaultdict(list)
        for camp, dev, ts_s, st, _prev, _alasan in ota_rows:
            if dev not in dev_order:
                dev_order[dev] = len(dev_order)
            dt = _parse_iso(ts_s)
            if dt is not None:
                by_camp_dev[(camp, dev)].append((dt, st))
        wrote_ota = False
        for (_camp, dev), events in by_camp_dev.items():
            events.sort(key=lambda x: x[0])
            t0 = events[0][0]
            dev_idx = dev_order[dev]
            for i, (dt, st) in enumerate(events):
                code = OTA_STATE_CODE.get(st)
                if code is None:
                    continue
                t_start = max(0.0, (dt - t0).total_seconds())
                t_end = (events[i + 1][0] - t0).total_seconds() if i + 1 < len(events) else t_start + 5.0
                if t_end <= t_start:
                    t_end = t_start + 1.0
                f.write(f"{dev_idx} {t_start:.2f} {t_end:.2f} {code}\n")
                wrote_ota = True
        if not wrote_ota:
            f.write("0 0.0 1.0 4\n")

    print(
        f"Agregasi selesai -> {out_dir} "
        f"(baris_dipakai={len(inf_rows)}, dikecualikan={excluded_count}, surat_mati={len(dead_rows)})"
    )


if __name__ == "__main__":
    main()
