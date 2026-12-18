#!/usr/bin/env python3
"""
laporan_otomatis/tools/statistik.py — Tahap 3 Gambar 12.1
Menghitung KEENAM kelompok statistik wajib Tabel 12.1 dari dat/agregasi.json:
1. Kesehatan penerimaan (per perangkat & per jam, laju penolakan sebagai proporsi)
2. Ketersediaan perangkat (proporsi waktu daring, jumlah & lama episode luring + ketersediaan.dat)
3. Sebaran hasil inferensi (frekuensi tiap label per perangkat)
4. Kelatenan ujung ke ujung (median, p95, maksimum)
5. Kampanye OTA (sasaran, berhasil, gagal, rollback, lama rata-rata per keadaan)
6. Pembandingan antarperangkat pada firmware sama (Mann-Whitney U + Bonferroni + ukuran efek rank-biserial + bootstrap CI 95% deterministik)

CATATAN T-REP-02: `stat.json` TIDAK memuat timestamp waktu eksekusi (`waktu_bangkit`),
sehingga menjalankan 2x atas periode data yang sama menghasilkan SHA-256 `stat.json` 100% IDENTIK.
"""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from datetime import datetime
from itertools import combinations
from pathlib import Path
import numpy as np
from scipy import stats


def _parse_iso(ts_str: str) -> datetime | None:
    try:
        return datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
    except Exception:
        return None


def _rank_biserial(a: np.ndarray, b: np.ndarray) -> tuple[float, float]:
    u_stat, p_val = stats.mannwhitneyu(a, b, alternative="two-sided")
    r = 1.0 - (2.0 * float(u_stat)) / (len(a) * len(b))
    return float(p_val), float(r)


def _bootstrap_ci_rank_biserial(a: np.ndarray, b: np.ndarray, n_boot: int = 400, seed: int = 20262027) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    na, nb = len(a), len(b)
    vals = np.empty(n_boot, dtype=np.float64)
    for i in range(n_boot):
        sa = a[rng.integers(0, na, size=na)]
        sb = b[rng.integers(0, nb, size=nb)]
        _, r = _rank_biserial(sa, sb)
        vals[i] = r
    return float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))


def main():
    p = argparse.ArgumentParser(description="Hitung 6 kelompok statistik wajib (Tabel 12.1)")
    p.add_argument("--masukan", default="laporan_otomatis/dat")
    p.add_argument("--keluar", default="laporan_otomatis/hasil/stat.json")
    args = p.parse_args()

    in_dir = Path(args.masukan)
    out_path = Path(args.keluar)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    agg = json.loads((in_dir / "agregasi.json").read_text(encoding="utf-8"))
    rows = agg["inference_rows"]
    log_rows = agg.get("log_penerimaan", [])
    dead_rows = agg.get("surat_mati_rows", [])
    state_rows = agg.get("state_rows", [])
    ota_rows = agg.get("ota_rows", [])

    # 1. Kesehatan penerimaan (per perangkat & per jam)
    penerimaan_per_dev = defaultdict(lambda: {"diterima": 0, "ditolak": 0, "duplikat": 0})
    penerimaan_per_jam = defaultdict(lambda: {"diterima": 0, "ditolak": 0, "duplikat": 0})
    if log_rows:
        for ts, dev, _sub, st in log_rows:
            if st in penerimaan_per_dev[dev]:
                penerimaan_per_dev[dev][st] += 1
                penerimaan_per_jam[ts[:13]][st] += 1
        diterima = sum(v["diterima"] for v in penerimaan_per_dev.values())
        ditolak = sum(v["ditolak"] for v in penerimaan_per_dev.values())
        duplikat = sum(v["duplikat"] for v in penerimaan_per_dev.values())
    else:
        diterima = len(rows)
        ditolak = len(dead_rows)
        duplikat = 0

    total_masuk = diterima + ditolak + duplikat
    laju_tolak_proporsi = (ditolak / total_masuk) if total_masuk > 0 else 0.0
    alasan_tolak = dict(sorted(Counter(r[2] for r in dead_rows).items()))

    # 2. Ketersediaan perangkat (proporsi waktu daring, jumlah & lama episode luring)
    states_by_dev = defaultdict(list)
    for dev, ts_s, st, alasan in state_rows:
        dt = _parse_iso(ts_s)
        if dt is not None:
            states_by_dev[dev].append((dt, st, alasan))

    ketersediaan = {}
    with open(in_dir / "ketersediaan_perangkat.dat", "w", encoding="utf-8") as fk:
        fk.write("# indeks_perangkat proporsi_daring_persen episode_luring\n")
        for idx, dev in enumerate(sorted(states_by_dev.keys()), start=1):
            ev = sorted(states_by_dev[dev], key=lambda x: x[0])
            online_s = 0.0
            offline_s = 0.0
            off_episodes = 0
            for i, (dt, st, _al) in enumerate(ev):
                dur = (ev[i + 1][0] - dt).total_seconds() if i + 1 < len(ev) else 60.0
                dur = max(0.0, dur)
                if st == "online":
                    online_s += dur
                else:
                    offline_s += dur
                    off_episodes += 1
            tot_s = online_s + offline_s
            prop = (online_s / tot_s) if tot_s > 0 else 0.0
            ketersediaan[dev] = {
                "proporsi_daring": round(prop, 6),
                "jumlah_episode_luring": off_episodes,
                "total_detik_luring": round(offline_s, 2),
            }
            fk.write(f"{idx} {prop * 100.0:.2f} {off_episodes}\n")
        if not states_by_dev:
            fk.write("1 0.00 0\n")

    # 3. Sebaran hasil inferensi per perangkat
    sebaran_global = dict(sorted(Counter(r[4] for r in rows if r[4] is not None).items()))
    sebaran_per_dev = {}
    for dev in sorted(set(r[0] for r in rows)):
        sebaran_per_dev[dev] = dict(sorted(Counter(r[4] for r in rows if r[0] == dev and r[4] is not None).items()))

    # 4. Kelatenan ujung ke ujung (ms)
    lats = np.asarray([float(r[6]) for r in rows if r[6] is not None], dtype=np.float64)
    if lats.size > 0:
        lat_med = float(np.median(lats))
        lat_p95 = float(np.percentile(lats, 95))
        lat_max = float(np.max(lats))
    else:
        lat_med = lat_p95 = lat_max = 0.0

    # 5. Kampanye OTA: sasaran, berhasil, gagal, rollback, lama rata-rata per keadaan
    by_camp = defaultdict(lambda: defaultdict(list))
    for camp, dev, ts_s, st, _prev, _al in ota_rows:
        dt = _parse_iso(ts_s)
        if dt is not None:
            by_camp[camp][dev].append((dt, st))

    ringkasan_ota = {}
    state_durs = defaultdict(list)
    total_berhasil = total_rollback = total_gagal = 0
    for camp in sorted(by_camp.keys()):
        devs = by_camp[camp]
        c_ok = c_rb = c_fail = 0
        for dev, ev in devs.items():
            ev.sort(key=lambda x: x[0])
            states_seen = [s for _, s in ev]
            if "CONFIRMED" in states_seen:
                c_ok += 1
            elif "ROLLED_BACK" in states_seen:
                c_rb += 1
            elif "FAILED" in states_seen:
                c_fail += 1
            for i in range(len(ev) - 1):
                dur = max(0.0, (ev[i + 1][0] - ev[i][0]).total_seconds())
                state_durs[ev[i][1]].append(dur)
        total_berhasil += c_ok
        total_rollback += c_rb
        total_gagal += c_fail
        ringkasan_ota[camp] = {
            "jumlah_sasaran": len(devs),
            "berhasil": c_ok,
            "gagal": c_fail,
            "rollback": c_rb,
        }
    lama_rerata_keadaan_s = {k: round(float(np.mean(v)), 3) for k, v in sorted(state_durs.items())}

    # 6. Pembandingan antarperangkat pada firmware sama (Mann-Whitney U + Bonferroni + rank-biserial + bootstrap CI 95%)
    by_fw_dev = defaultdict(lambda: defaultdict(list))
    for r in rows:
        if r[5] is not None:
            by_fw_dev[r[3]][r[0]].append(float(r[5]))

    pasangan_uji = []
    for fw in sorted(by_fw_dev.keys()):
        devs = sorted(d for d, vals in by_fw_dev[fw].items() if len(vals) >= 3)
        for d1, d2 in combinations(devs, 2):
            a = np.asarray(by_fw_dev[fw][d1], dtype=np.float64)
            b = np.asarray(by_fw_dev[fw][d2], dtype=np.float64)
            p_val, r_eff = _rank_biserial(a, b)
            ci_lo, ci_hi = _bootstrap_ci_rank_biserial(a, b)
            pasangan_uji.append({
                "fw_version": fw,
                "perangkat": [d1, d2],
                "n": [int(len(a)), int(len(b))],
                "nilai_p": round(p_val, 6),
                "ukuran_efek_rank_biserial": round(r_eff, 6),
                "ci95_ukuran_efek": [round(ci_lo, 6), round(ci_hi, 6)],
            })

    m_comp = len(pasangan_uji)
    for item in pasangan_uji:
        item["nilai_p_bonferroni"] = round(min(1.0, item["nilai_p"] * max(1, m_comp)), 6)

    uji_antar = {
        "h0": "Tidak terdapat perbedaan lokasi distribusi waktu inferensi antarperangkat yang menjalankan versi firmware sama.",
        "h1": "Terdapat perbedaan lokasi distribusi waktu inferensi antarperangkat yang menjalankan versi firmware sama.",
        "metode": "Mann-Whitney U dua sisi dengan koreksi Bonferroni, ukuran efek rank-biserial r, dan bootstrap CI 95% (400 resampling, seed=20262027).",
        "asumsi_dan_keterbatasan": "Uji non-parametrik tidak mensyaratkan normalitas, namun mengasumsikan kemandirian antarpengamatan; deret waktu sensor berpotensi memiliki autokorelasi sehingga nilai p ditafsirkan secara hati-hati bersama ukuran efek dan CI 95%.",
        "jumlah_pembandingan": m_comp,
        "status": "DIJALANKAN" if m_comp > 0 else "BELUM_CUKUP_PERANGKAT (< 2 perangkat aktif pada firmware sama)",
        "hasil_pasangan": pasangan_uji,
    }

    devices_all = sorted(set([r[0] for r in rows] + list(states_by_dev.keys())))
    stat_obj = {
        "versi_pembangkit": "iot5-5c-report-1.0",
        "periode_awal": agg["periode_awal"],
        "periode_akhir": agg["periode_akhir"],
        "jumlah_perangkat": len(devices_all),
        "baris_dipakai": len(rows),
        "baris_dikecualikan": int(agg["baris_dikecualikan"]),
        "kelompok_1_kesehatan_penerimaan": {
            "pesan_diterima": diterima,
            "pesan_ditolak": ditolak,
            "pesan_duplikat": duplikat,
            "laju_penolakan_proporsi": round(laju_tolak_proporsi, 6),
            "laju_penolakan_persen": round(laju_tolak_proporsi * 100.0, 2),
            "alasan_penolakan": alasan_tolak,
            "per_perangkat": dict(sorted(penerimaan_per_dev.items())),
            "per_jam": dict(sorted(penerimaan_per_jam.items())),
        },
        "kelompok_2_ketersediaan_perangkat": ketersediaan,
        "kelompok_3_sebaran_hasil_inferensi": {
            "global": sebaran_global,
            "per_perangkat": sebaran_per_dev,
        },
        "kelompok_4_kelatenan_ujung_ke_ujung_ms": {
            "median": round(lat_med, 3),
            "p95": round(lat_p95, 3),
            "maksimum": round(lat_max, 3),
        },
        "kelompok_5_kampanye_ota": {
            "total_berhasil": total_berhasil,
            "total_rollback": total_rollback,
            "total_gagal": total_gagal,
            "per_kampanye": ringkasan_ota,
            "lama_rerata_per_keadaan_s": lama_rerata_keadaan_s,
        },
        "kelompok_6_pembandingan_antarperangkat": uji_antar,
        # Field datar untuk kompatibilitas mundur bangkit_nilai.py
        "pesan_diterima": diterima,
        "pesan_ditolak": ditolak,
        "pesan_duplikat": duplikat,
        "laju_penolakan_persen": round(laju_tolak_proporsi * 100.0, 2),
        "latensi_median_ms": round(lat_med, 3),
        "latensi_p95_ms": round(lat_p95, 3),
        "latensi_maks_ms": round(lat_max, 3),
        "kampanye_ota_berhasil": total_berhasil,
        "kampanye_ota_rollback": total_rollback,
        "kampanye_ota_gagal": total_gagal,
    }

    raw = json.dumps(stat_obj, indent=2, sort_keys=False).encode("utf-8")
    out_path.write_bytes(raw)
    digest = hashlib.sha256(raw).hexdigest()
    Path(str(out_path) + ".sha256").write_text(f"{digest}  {out_path.name}\n", encoding="utf-8")
    print(f"Statistik 6 kelompok selesai -> {out_path} (SHA-256 deterministik: {digest[:16]}...)")


if __name__ == "__main__":
    main()
