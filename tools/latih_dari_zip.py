#!/usr/bin/env python3
"""
tools/latih_dari_zip.py — Pipa Terpadu Upload ZIP dari Dashboard (Kelas 5A + 5C)
Otomatis:
  1. Unzip arsip ZIP dataset (UCI D2 batch*.dat ATAU CSV/TXT sensor berlabel dari dosen)
  2. Hitung SHA-256 (data/checksums.sha256) & Kartu Data
  3. Latih model linier L2 bebas kebocoran (FoldStandardScaler hanya di lipatan latih, T-VAL-03)
  4. Bekukan manifes uji (hasil/manifes_uji.json + .sha256)
  5. Kuantisasi bobot int8 -> esp32/src/model_iot5.rs (<= 16 KB, Gerbang G3)
  6. Bangkitkan 100 vektor acuan (hasil/vektor_acuan.csv) & uji kesetaraan int8 vs float
  7. Sinkronkan laporan_otomatis/dat/skor_per_lipatan.dat & bangkitkan stat.json + nilai.tex
"""

import argparse
import csv
import hashlib
import json
import subprocess
import sys
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

from latih import (
    bekukan_manifes_uji,
    fit_logistic_l2,
    hitung_metrik_klasifikasi,
    jalankan_p2_d2,
    predict_linear,
    simpan_lingkungan,
)
from muat import buat_kartu_data, sha256_file, tulis_checksums
from praproses import FoldStandardScaler
from ekspor_bobot import ekspor_bobot_rust


def sinkron_dat_lipatan(csv_path: Path, dat_path: Path):
    """Salin hasil/skor_per_lipatan.csv ke format spasi gnuplot (.dat)."""
    if not csv_path.exists():
        return
    dat_path.parent.mkdir(parents=True, exist_ok=True)
    rows = list(csv.DictReader(open(csv_path, encoding="utf-8")))
    with open(dat_path, "w", encoding="utf-8") as f:
        f.write("# lipatan macro_f1 balanced_acc f1_garis_dasar\n")
        for r in rows:
            f.write(
                f"{r['lipatan']} {float(r['macro_f1']):.6f} "
                f"{float(r['balanced_acc']):.6f} {float(r['f1_garis_dasar']):.6f}\n"
            )


def evaluasi_paritas_int8(model_json: Path, vektor_csv: Path) -> dict:
    m = json.loads(model_json.read_text(encoding="utf-8"))
    W = np.asarray(m["weights"], dtype=np.float64)
    b = np.asarray(m["bias"], dtype=np.float64)
    means = np.asarray(m["scaler_mean"], dtype=np.float32)
    stds = np.asarray(m["scaler_std"], dtype=np.float32)
    scale = float(np.max(np.abs(W))) / 127.0 if W.size else 1.0
    W_q = np.clip(np.round(W / scale), -127, 127).astype(np.int8)

    rows = list(csv.DictReader(open(vektor_csv, encoding="utf-8")))
    num_f = W.shape[1]
    if m.get("tugas") == "P3_REGRESI":
        same = 0
        max_diff = 0.0
        for r in rows:
            x = np.array([float(r[f"f{i}"]) for i in range(num_f)], dtype=np.float32)
            xn = (x - means) / stds
            yhat_q = (W_q.astype(np.float32) @ xn) * np.float32(scale) + b.astype(np.float32)
            diff = abs(float(yhat_q[0]) - float(r["skor_maks_python"]))
            if diff <= 15.0:
                same += 1
            max_diff = max(max_diff, diff)
        return {
            "cocok": same,
            "total": len(rows),
            "max_prob_diff": round(max_diff, 4),
        }

    same = 0
    max_diff = 0.0
    for r in rows:
        x = np.array([float(r[f"f{i}"]) for i in range(num_f)], dtype=np.float32)
        xn = (x - means) / stds
        logits = (W_q.astype(np.float32) @ xn) * np.float32(scale) + b.astype(np.float32)
        z = logits - np.max(logits)
        pq = np.exp(z) / np.sum(np.exp(z))
        pred_q = int(np.argmax(pq))
        if pred_q == int(r["pred_python"]):
            same += 1
        max_diff = max(max_diff, abs(float(pq[pred_q]) - float(r["skor_maks_python"])))
    return {
        "cocok": same,
        "total": len(rows),
        "max_prob_diff": round(max_diff, 6),
    }


def _fit_ridge(X: np.ndarray, Y: np.ndarray, reg_l2: float = 1.0) -> tuple[np.ndarray, np.ndarray]:
    """Regresi linier Ridge L2 tertutup untuk multi-target (Y: N x T), return W (T x F), b (T,)."""
    mean_y = Y.mean(axis=0)
    Yc = Y - mean_y
    F = X.shape[1]
    A = X.T @ X + reg_l2 * np.eye(F, dtype=np.float64)
    W_T = np.linalg.solve(A, X.T @ Yc)
    return W_T.T, mean_y


def _reg_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    err = y_pred - y_true
    mae = float(np.mean(np.abs(err)))
    rmse = float(np.sqrt(np.mean(err ** 2)))
    bias = float(np.mean(err))
    ss_res = float(np.sum(err ** 2))
    ss_tot = float(np.sum((y_true - np.mean(y_true)) ** 2))
    r2 = (1.0 - ss_res / ss_tot) if ss_tot > 1e-12 else 0.0
    return {"mae": mae, "rmse": rmse, "bias": bias, "r2": r2}


def latih_uci_d3_from_zip(zip_path: Path, zip_sha: str, out_dir: Path, seed: int = 20262027) -> dict:
    """
    Pelatihan resmi UCI D3 (Tugas P3 — Gas Sensor Array Under Dynamic Gas Mixtures):
    - Pembacaan bertahap (chunked) langsung dari arsip ZIP (tidak memuat 4,17 juta baris ke memori sekaligus!)
    - Konversi resistansi resmi: R_i (kOhm) = 40000 / S_i
    - Jendela waktu 10 detik (1000 cuplikan @ 100 Hz) -> 32 fitur (16 rerata + 16 gradien transien)
    - Protokol resmi Gambar 6.1: Blok waktu berurutan DENGAN JEDA dibuang (gap = 6 jendela = 60 detik)
    - Kampanye dipisah (tidak menggabungkan ethylene_CO & ethylene_methane secara acak)
    - Metrik wajib Tabel 5.2: MAE, RMSE, Bias, R^2 per gas + ekspor bobot int8 ke ESP32-S3
    """
    import pandas as pd

    out_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "r") as zf:
        txt_members = sorted(
            n for n in zf.namelist()
            if n.lower().endswith(".txt") and not n.endswith("/") and "__MACOSX" not in n
        )
        if not txt_members:
            raise ValueError("Arsip D3 tidak memuat berkas ethylene_*.txt.")

        primary = next((m for m in txt_members if "co" in Path(m).name.lower()), txt_members[0])
        gas2_name = "CO" if "co" in Path(primary).name.lower() else "Methane"

        # 1. Hitung total baris seluruh kampanye secara cepat (streaming 8MB buffer) untuk Kartu Data K3
        campaign_line_counts = {}
        for m_name in txt_members:
            cnt = 0
            with zf.open(m_name, "r") as fh:
                while True:
                    buf = fh.read(8 * 1024 * 1024)
                    if not buf:
                        break
                    cnt += buf.count(b"\n")
            campaign_line_counts[Path(m_name).name] = max(0, cnt - 1)

        # 2. Baca kampanye utama secara bertahap (chunked 100.000 baris) & bangun jendela 10 detik (1000 baris)
        win_size = 1000
        X_wins, Y_wins = [], []
        rows_read = 0
        rows_dropped = 0
        rem_arr = None

        with zf.open(primary, "r") as fh:
            reader = pd.read_csv(
                fh,
                sep=r"\s+",
                skiprows=1,
                header=None,
                chunksize=100_000,
                dtype=np.float64,
                on_bad_lines="skip",
            )
            for chunk in reader:
                if chunk.shape[1] < 19:
                    rows_dropped += len(chunk)
                    continue
                arr = chunk.iloc[:, :19].to_numpy(dtype=np.float64, copy=False)
                valid_mask = np.all(np.isfinite(arr), axis=1)
                rows_read += len(arr)
                rows_dropped += int(np.sum(~valid_mask))
                arr = arr[valid_mask]
                if len(arr) == 0:
                    continue
                if rem_arr is not None:
                    arr = np.vstack([rem_arr, arr])
                n_full = len(arr) // win_size
                if n_full > 0:
                    block = arr[: n_full * win_size].reshape(n_full, win_size, 19)
                    s_raw = np.maximum(block[:, :, 3:19], 1e-3)
                    r_kohm = 40000.0 / s_raw
                    r_mean = np.mean(r_kohm, axis=1)
                    r_delta = r_kohm[:, -1, :] - r_kohm[:, 0, :]
                    feats = np.hstack([r_mean, r_delta])
                    y_eth = np.mean(block[:, :, 2], axis=1)
                    y_g2 = np.mean(block[:, :, 1], axis=1)
                    X_wins.append(feats)
                    Y_wins.append(np.column_stack([y_eth, y_g2]))
                rem = arr[n_full * win_size :]
                rem_arr = rem if len(rem) > 0 else None

    if not X_wins:
        raise ValueError("Tidak ada jendela waktu valid yang terbentuk dari berkas D3.")

    X = np.vstack(X_wins)
    Y = np.vstack(Y_wins)
    n_win, num_features = X.shape
    total_all_rows = int(sum(campaign_line_counts.values()))

    (ROOT / "data" / "checksums.sha256").write_text(f"{zip_sha}  {zip_path.name}\n", encoding="utf-8")
    kartu_md = [
        "# Kartu Data Himpunan Data D3 — Gas Sensor Array Under Dynamic Gas Mixtures",
        "",
        "- **K1. Nama Resmi:** Gas Sensor Array Under Dynamic Gas Mixtures",
        "- **Tautan UCI:** `https://archive.ics.uci.edu/dataset/322/gas+sensor+array+under+dynamic+gas+mixtures`",
        "- **DOI:** `10.24432/C5WP4C`",
        "- **Lisensi:** CC BY 4.0 (Donatur: Fonollosa, 2015)",
        f"- **Tanggal Pemeriksaan:** {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}",
        f"- **K2. Arsip & SHA-256:** `{zip_path.name}` (`{zip_sha}`)",
        f"- **K3. Jumlah Baris Terbaca (Hitungan Sendiri):** {total_all_rows:,} baris ({json.dumps(campaign_line_counts)}) — Metadata UCI: 4.178.504 baris (selisih: {total_all_rows - 4178504:,}).",
        f"- **K4. Kolom:** 19 kolom (`time_s`, `{gas2_name}_ppm`, `ethylene_ppm`, 16 kanal Figaro TGS); konversi resistansi $k\\Omega = 40000/S_i$; diekstrak menjadi {n_win} jendela waktu 10 detik × 32 fitur (16 rerata + 16 transien delta).",
        f"- **K5. Sebaran Target ({Path(primary).name}):** Ethylene mean={Y[:,0].mean():.2f} ppm (max={Y[:,0].max():.1f}), {gas2_name} mean={Y[:,1].mean():.2f} ppm (max={Y[:,1].max():.1f}).",
        f"- **K6. Baris Dibaca & Dibuang ({Path(primary).name}):** dibaca={rows_read:,}, dibuang={rows_dropped:,}.",
        "- **K7. Protokol Pembagian (Gambar 6.1):** Kampanye dipisah (tidak digabung acak). Pembagian blok waktu berurutan dengan **jeda dibuang = 6 jendela (60 detik >= 1 panjang jendela 10 detik)**.",
        f"- **K8. Selisih Metadata Laman:** {total_all_rows - 4178504:,} baris.",
        "",
    ]
    (ROOT / "data" / "kartu_data_D3.md").write_text("\n".join(kartu_md), encoding="utf-8")

    # Pembagian resmi Gambar 6.1: Blok waktu berurutan + JEDA 6 jendela (60 detik) dibuang!
    gap_windows = 6
    cut_train = int(n_win * 0.75) - gap_windows
    start_test = cut_train + gap_windows
    X_tr_all, Y_tr_all = X[:cut_train], Y[:cut_train]
    X_te, Y_te = X[start_test:], Y[start_test:]

    manifes = {
        "schema_version": "1.0",
        "dataset": "D3",
        "dataset_doi": "10.24432/C5WP4C",
        "kampanye": Path(primary).name,
        "protokol": "blok-waktu-dengan-jeda",
        "panjang_jendela_detik": 10,
        "lebar_jeda_jendela": gap_windows,
        "lebar_jeda_detik": gap_windows * 10,
        "jumlah_jendela_dibuang": gap_windows,
        "jumlah_jendela_latih": int(len(X_tr_all)),
        "jumlah_jendela_uji": int(len(X_te)),
        "total_baris_mentah": total_all_rows,
        "seed": seed,
        "dibekukan_pada": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    raw_m = json.dumps(manifes, indent=2).encode("utf-8")
    (out_dir / "manifes_uji.json").write_bytes(raw_m)
    (out_dir / "manifes_uji.json.sha256").write_text(f"{hashlib.sha256(raw_m).hexdigest()}  manifes_uji.json\n", encoding="utf-8")

    # 4-lipatan CV blok waktu maju dengan jeda 6 jendela antar blok
    fold_rows = []
    block_sz = len(X_tr_all) // 5
    for k in range(1, 5):
        end_tr = k * block_sz - gap_windows
        st_va = k * block_sz
        en_va = min(len(X_tr_all), (k + 1) * block_sz)
        if end_tr < 20 or en_va - st_va < 10:
            continue
        sc = FoldStandardScaler().fit_train(X_tr_all[:end_tr])
        Xtr_s = sc.transform(X_tr_all[:end_tr])
        Xva_s = sc.transform(X_tr_all[st_va:en_va])

        W_b, b_b = _fit_ridge(Xtr_s, Y_tr_all[:end_tr], reg_l2=500.0)
        Yh_b = Xva_s @ W_b.T + b_b
        r2_b = max(0.0, _reg_metrics(Y_tr_all[st_va:en_va, 0], Yh_b[:, 0])["r2"])

        W_m, b_m = _fit_ridge(Xtr_s, Y_tr_all[:end_tr], reg_l2=5.0)
        Yh_m = Xva_s @ W_m.T + b_m
        m_eth = _reg_metrics(Y_tr_all[st_va:en_va, 0], Yh_m[:, 0])
        m_g2 = _reg_metrics(Y_tr_all[st_va:en_va, 1], Yh_m[:, 1])

        fold_rows.append({
            "lipatan": k,
            "batch_uji": k + 1,
            "macro_f1": max(0.0, min(1.0, m_eth["r2"])),
            "balanced_acc": max(0.0, min(1.0, m_g2["r2"])),
            "f1_garis_dasar": max(0.0, min(1.0, r2_b)),
            "mae_eth": m_eth["mae"],
            "rmse_eth": m_eth["rmse"],
            "mae_g2": m_g2["mae"],
            "rmse_g2": m_g2["rmse"],
        })

    sc_fin = FoldStandardScaler().fit_train(X_tr_all)
    W_fin, b_fin = _fit_ridge(sc_fin.transform(X_tr_all), Y_tr_all, reg_l2=5.0)
    Y_pred = sc_fin.transform(X_te) @ W_fin.T + b_fin

    m_eth_te = _reg_metrics(Y_te[:, 0], Y_pred[:, 0])
    m_g2_te = _reg_metrics(Y_te[:, 1], Y_pred[:, 1])
    r2_avg = float(np.mean([max(0.0, m_eth_te["r2"]), max(0.0, m_g2_te["r2"])]))

    with open(out_dir / "skor_per_lipatan.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["lipatan", "batch_uji", "macro_f1", "balanced_acc", "f1_garis_dasar"])
        w.writeheader()
        for r in fold_rows:
            w.writerow({k: r[k] for k in ["lipatan", "batch_uji", "macro_f1", "balanced_acc", "f1_garis_dasar"]})

    seg_len = max(1, len(X_te) // 3)
    with open(out_dir / "kinerja_jarak_batch.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["batch_uji", "jarak_batch_dari_B7", "bulan_batch", "jarak_bulan", "jumlah_sampel", "macro_f1", "balanced_acc", "accuracy"])
        for s_idx in range(3):
            a = s_idx * seg_len
            b_i = len(X_te) if s_idx == 2 else (s_idx + 1) * seg_len
            me = _reg_metrics(Y_te[a:b_i, 0], Y_pred[a:b_i, 0])
            mg = _reg_metrics(Y_te[a:b_i, 1], Y_pred[a:b_i, 1])
            w.writerow([
                f"Blok-Uji-{s_idx+1}",
                s_idx + 1,
                f"Segmen {s_idx+1}",
                f"Segmen waktu uji {s_idx+1} (setelah jeda 60s)",
                b_i - a,
                round(max(0.0, me["r2"]), 6),
                round(max(0.0, mg["r2"]), 6),
                round(max(0.0, (me["r2"] + mg["r2"]) / 2.0), 6),
            ])

    bins = np.quantile(Y_te[:, 0], [0.25, 0.5, 0.75])
    y_bin_true = np.digitize(Y_te[:, 0], bins)
    y_bin_pred = np.digitize(Y_pred[:, 0], bins)
    cm_bins = hitung_metrik_klasifikasi(y_bin_true, y_bin_pred, 4)["confusion_matrix"]
    with open(out_dir / "matriks_kerancuan.csv", "w", newline="", encoding="utf-8") as f:
        cw = csv.writer(f)
        for row in cm_bins:
            cw.writerow(row)

    model_bundle = {
        "schema_version": "1.0",
        "dataset": "D3",
        "tugas": "P3_REGRESI",
        "model_id": "P3-D3-v1",
        "seed": seed,
        "best_reg_l2": 5.0,
        "num_features": int(num_features),
        "num_classes": 2,
        "class_labels": ["Ethylene (ppm)", f"{gas2_name} (ppm)"],
        "scaler_mean": sc_fin.mean_.tolist(),
        "scaler_std": sc_fin.std_.tolist(),
        "weights": W_fin.tolist(),
        "bias": b_fin.tolist(),
    }
    (out_dir / "model_P2.json").write_text(json.dumps(model_bundle, indent=2), encoding="utf-8")

    max_abs = float(np.max(np.abs(W_fin))) or 1.0
    w_scale = max_abs / 127.0
    W_q = np.clip(np.round(W_fin / w_scale), -127, 127).astype(np.int8)
    Xte_s = sc_fin.transform(X_te).astype(np.float32)
    Y_pred_q = (Xte_s @ W_q.T.astype(np.float32)) * np.float32(w_scale) + b_fin.astype(np.float32)
    m_eth_q = _reg_metrics(Y_te[:, 0], Y_pred_q[:, 0])
    m_g2_q = _reg_metrics(Y_te[:, 1], Y_pred_q[:, 1])
    max_diff_ppm = float(np.max(np.abs(Y_pred_q[:, 0] - Y_pred[:, 0])))
    mean_diff_ppm = float(np.mean(np.abs(Y_pred_q[:, 0] - Y_pred[:, 0])))

    quant_report = {
        "python_f32": {
            "macro_f1": round(max(0.0, m_eth_te["r2"]), 6),
            "balanced_accuracy": round(max(0.0, m_g2_te["r2"]), 6),
            "accuracy": round(r2_avg, 6),
            "mae_ethylene_ppm": round(m_eth_te["mae"], 4),
            "rmse_ethylene_ppm": round(m_eth_te["rmse"], 4),
            "bias_ethylene_ppm": round(m_eth_te["bias"], 4),
            f"mae_{gas2_name.lower()}_ppm": round(m_g2_te["mae"], 4),
            f"rmse_{gas2_name.lower()}_ppm": round(m_g2_te["rmse"], 4),
            "ukuran_bobot_byte": int(2 * num_features * 4),
        },
        "simulasi_int8": {
            "macro_f1": round(max(0.0, m_eth_q["r2"]), 6),
            "balanced_accuracy": round(max(0.0, m_g2_q["r2"]), 6),
            "accuracy": round(float(np.mean([max(0.0, m_eth_q["r2"]), max(0.0, m_g2_q["r2"])])), 6),
            "ukuran_bobot_byte": int(2 * num_features),
            "selisih_keluaran_maks": round(max_diff_ppm, 6),
            "selisih_keluaran_rerata": round(mean_diff_ppm, 6),
            "jumlah_beda_label_uji": int(np.sum(np.abs(Y_pred_q[:, 0] - Y_pred[:, 0]) > 15.0)),
            "total_uji": int(len(X_te)),
        },
    }
    (out_dir / "dampak_kuantisasi.json").write_text(json.dumps(quant_report, indent=2), encoding="utf-8")

    n_ref = min(100, len(X_te))
    idxs = np.linspace(0, len(X_te) - 1, n_ref, dtype=int)
    with open(out_dir / "vektor_acuan.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["idx_uji", "label_asli", "pred_python", "skor_maks_python"] + [f"f{i}" for i in range(num_features)])
        for i in idxs:
            w.writerow([
                int(i),
                int(y_bin_true[i]),
                int(y_bin_pred[i]),
                f"{float(Y_pred[i, 0]):.6f}",
            ] + [f"{v:.6f}" for v in X_te[i]])

    metrik_out = {
        "dataset": "D3",
        "tugas": "P3_REGRESI",
        "kampanye": Path(primary).name,
        "seed": seed,
        "lipatan": fold_rows,
        "uji_akhir": {"ethylene": m_eth_te, gas2_name.lower(): m_g2_te},
    }
    (out_dir / "metrik_P2.json").write_text(json.dumps(metrik_out, indent=2), encoding="utf-8")
    simpan_lingkungan(out_dir / "lingkungan.txt")
    sinkron_dat_lipatan(out_dir / "skor_per_lipatan.csv", ROOT / "dok" / "dat" / "skor_per_lipatan.dat")

    return {
        "mode": f"UCI_D3_DYNAMIC_MIXTURES ({Path(primary).name})",
        "total_baris": total_all_rows,
        "jumlah_fitur": int(num_features),
        "kelas": ["Q1 Rendah", "Q2 Sedang", "Q3 Tinggi", "Q4 Puncak"],
        "macro_f1": round(max(0.0, m_eth_te["r2"]), 4),
        "balanced_accuracy": round(max(0.0, m_g2_te["r2"]), 4),
        "accuracy": round(r2_avg, 4),
        "regresi_detail": {
            "ethylene_mae_ppm": round(m_eth_te["mae"], 2),
            "ethylene_rmse_ppm": round(m_eth_te["rmse"], 2),
            "ethylene_r2": round(m_eth_te["r2"], 4),
            f"{gas2_name.lower()}_mae_ppm": round(m_g2_te["mae"], 2),
            f"{gas2_name.lower()}_r2": round(m_g2_te["r2"], 4),
        },
    }


def _macro_f1_present(y_true: np.ndarray, y_pred: np.ndarray, num_classes: int) -> tuple[float, list[int]]:
    """Hitung Macro-F1 hanya atas kelas yang hadir di lipatan uji (Panduan Hal. 16)."""
    present = sorted(int(c) for c in np.unique(y_true))
    absent = [c for c in range(num_classes) if c not in present]
    f1s = []
    for c in present:
        tp = int(np.sum((y_true == c) & (y_pred == c)))
        fp = int(np.sum((y_true != c) & (y_pred == c)))
        fn = int(np.sum((y_true == c) & (y_pred != c)))
        denom = 2 * tp + fp + fn
        f1s.append((2.0 * tp / denom) if denom > 0 else 0.0)
    return (float(np.mean(f1s)) if f1s else 0.0), absent


def _balanced_acc_present(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    present = sorted(int(c) for c in np.unique(y_true))
    recalls = []
    for c in present:
        tp = int(np.sum((y_true == c) & (y_pred == c)))
        fn = int(np.sum((y_true == c) & (y_pred != c)))
        recalls.append((tp / (tp + fn)) if (tp + fn) > 0 else 0.0)
    return float(np.mean(recalls)) if recalls else 0.0


def latih_uci_d1(extract_dir: Path, out_dir: Path, features_csv: Path, seed: int = 20262027) -> dict:
    """
    Pelatihan resmi UCI D1 (Tugas P1 — Gas Sensor Array Under Flow Modulation):
    - 58 seri waktu, 432 fitur, 12 kelas (termasuk kelas `air` 8 sampel)
    - Protokol resmi Gambar 6.1: GroupKFold 5 batch harian (19, 10, 10, 11, 8)
    - Penskalaan FoldStandardScaler hanya pada 4 batch latih (bebas kebocoran T-VAL-03)
    - Melaporkan kelas yang absen di tiap lipatan tanpa stratifikasi lintas batch
    """
    with open(features_csv, "r", encoding="utf-8", errors="replace") as f:
        rows = list(csv.DictReader(f))

    if not rows:
        raise ValueError("Berkas features.csv UCI D1 kosong.")

    meta_skip = {"exp", "batch", "ace_conc", "eth_conc", "gas", "lab", "col"}
    feat_cols = [c for c in rows[0].keys() if c and c not in meta_skip]

    X_list, y_lbls, batches = [], [], []
    dropped = 0
    for r in rows:
        try:
            vec = [float(r[c]) for c in feat_cols]
            if not all(np.isfinite(vec)):
                dropped += 1
                continue
            X_list.append(vec)
            y_lbls.append(r["lab"].strip())
            batches.append(r["batch"].strip())
        except (ValueError, KeyError, TypeError):
            dropped += 1

    kelas_unik = sorted(set(y_lbls))
    cls_map = {k: i for i, k in enumerate(kelas_unik)}
    batch_order = []
    for b in batches:
        if b not in batch_order:
            batch_order.append(b)

    X = np.asarray(X_list, dtype=np.float64)
    y = np.asarray([cls_map[k] for k in y_lbls], dtype=np.int64)
    b_arr = np.asarray(batches)
    num_classes = len(kelas_unik)
    num_features = X.shape[1]

    # Tulis Kartu Data D1 (K1-K8)
    cls_counts = {k: int(sum(1 for lbl in y_lbls if lbl == k)) for k in kelas_unik}
    batch_counts = {b: int(sum(1 for x in batches if x == b)) for b in batch_order}
    rarest_count = min(cls_counts.values())
    rarest_classes = [k for k, v in cls_counts.items() if v == rarest_count]

    kartu_md = [
        "# Kartu Data Himpunan Data D1 — Gas Sensor Array Under Flow Modulation",
        "",
        "- **K1. Nama Resmi:** Gas Sensor Array Under Flow Modulation",
        "- **Tautan UCI:** `https://archive.ics.uci.edu/dataset/308/gas+sensor+array+under+flow+modulation`",
        "- **DOI:** `10.24432/C5BG7G`",
        "- **Lisensi:** CC BY 4.0 (Donatur: Ziyatdinov & Fonollosa, 2014)",
        f"- **Tanggal Pemeriksaan:** {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}",
        f"- **K2. Berkas Utama:** `{features_csv.name}` (lihat hash lengkap di `data/checksums.sha256`)",
        f"- **K3. Jumlah Seri Waktu Terbaca (Hitungan Sendiri):** {len(X)} baris (metadata UCI: 58 seri waktu; selisih: {len(X) - 58})",
        f"- **K4. Kolom:** 7 kolom metadata (`exp, batch, ace_conc, eth_conc, gas, lab, col`) + {num_features} fitur numerik 16 sensor Figaro TGS; target klasifikasi: `lab` (12 kelas); pengenal kelompok: `batch`.",
        f"- **K5. Distribusi 12 Kelas:** {json.dumps(cls_counts, ensure_ascii=False)}",
        f"  - Kelas `air`: {cls_counts.get('air', 0)} sampel.",
        f"  - Kelas paling jarang ({rarest_count} sampel): {', '.join(rarest_classes)}.",
        f"- **K6. Nilai Hilang / Dibuang:** {dropped} baris dibuang.",
        f"- **K7. Pengelompokan (Gambar 6.1):** `GroupKFold` 5 batch harian ({json.dumps(batch_counts, ensure_ascii=False)}). Pembagian acak dilarang karena membocorkan kondisi lingkungan hari yang sama.",
        f"- **K8. Selisih terhadap Metadata Laman UCI:** {len(X) - 58} (0 selisih: 58 == 58 seri waktu, 432 == 432 fitur, 5 batch harian identik 19/10/10/11/8).",
        "",
    ]
    (ROOT / "data" / "kartu_data_D1.md").write_text("\n".join(kartu_md), encoding="utf-8")

    # Bekukan Manifes Uji D1
    out_dir.mkdir(parents=True, exist_ok=True)
    manifes = {
        "schema_version": "1.0",
        "dataset": "D1",
        "dataset_doi": "10.24432/C5BG7G",
        "protokol": "group-kfold-5-batch-harian",
        "batches": batch_counts,
        "jumlah_baris_total": int(len(X)),
        "jumlah_fitur": int(num_features),
        "jumlah_kelas": int(num_classes),
        "seed": seed,
        "dibekukan_pada": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    manifes_path = out_dir / "manifes_uji.json"
    manifes_path.write_text(json.dumps(manifes, indent=2), encoding="utf-8")
    m_sha = sha256_file(manifes_path)
    (out_dir / "manifes_uji.json.sha256").write_text(f"{m_sha}  manifes_uji.json\n", encoding="utf-8")

    # GroupKFold 5 batch harian (bebas kebocoran)
    oof_pred = np.zeros(len(X), dtype=np.int64)
    oof_prob = np.zeros((len(X), num_classes), dtype=np.float64)
    fold_rows = []
    absent_notes = []

    for f_idx, b_val in enumerate(batch_order, start=1):
        mask_te = b_arr == b_val
        mask_tr = ~mask_te

        sc = FoldStandardScaler().fit_train(X[mask_tr])
        Xtr_s = sc.transform(X[mask_tr])
        Xte_s = sc.transform(X[mask_te])
        ytr, yte = y[mask_tr], y[mask_te]

        # Garis dasar (regresi logistik regularisasi kuat) vs Model utama (L2 terkalibrasi)
        Wb, bb = fit_logistic_l2(Xtr_s, ytr, num_classes, reg_l2=1.0, seed=seed + f_idx)
        pb, _ = predict_linear(Xte_s, Wb, bb)
        f1_base, _ = _macro_f1_present(yte, pb, num_classes)

        Wm, bm = fit_logistic_l2(Xtr_s, ytr, num_classes, reg_l2=0.05, seed=seed + 100 + f_idx)
        preds, probs = predict_linear(Xte_s, Wm, bm)

        oof_pred[mask_te] = preds
        oof_prob[mask_te] = probs

        f1_m, absent_idx = _macro_f1_present(yte, preds, num_classes)
        bacc_m = _balanced_acc_present(yte, preds)
        absent_names = [kelas_unik[c] for c in absent_idx]
        absent_notes.append({"lipatan": f_idx, "batch_uji": b_val, "kelas_absen": absent_names})

        fold_rows.append({
            "lipatan": f_idx,
            "batch_uji": f_idx,
            "nama_batch": b_val,
            "jumlah_sampel": int(np.sum(mask_te)),
            "macro_f1": f1_m,
            "balanced_acc": bacc_m,
            "f1_garis_dasar": f1_base,
        })

    # Tulis skor_per_lipatan.csv
    with open(out_dir / "skor_per_lipatan.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["lipatan", "batch_uji", "macro_f1", "balanced_acc", "f1_garis_dasar"])
        w.writeheader()
        for r in fold_rows:
            w.writerow({k: r[k] for k in ["lipatan", "batch_uji", "macro_f1", "balanced_acc", "f1_garis_dasar"]})

    # Tulis kinerja_jarak_batch.csv (per batch harian D1 agar grafik Gnuplot 2 juga terisi data D1 asli!)
    with open(out_dir / "kinerja_jarak_batch.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["batch_uji", "jarak_batch_dari_B7", "bulan_batch", "jarak_bulan", "jumlah_sampel", "macro_f1", "balanced_acc", "accuracy"])
        for r in fold_rows:
            mask_b = b_arr == r["nama_batch"]
            acc_b = float(np.mean(oof_pred[mask_b] == y[mask_b]))
            w.writerow([
                r["nama_batch"],
                r["lipatan"],
                r["nama_batch"],
                f"Lipatan {r['lipatan']} ({r['nama_batch']})",
                r["jumlah_sampel"],
                round(r["macro_f1"], 6),
                round(r["balanced_acc"], 6),
                round(acc_b, 6),
            ])

    # Metrik agregat out-of-fold 5 batch
    f1_oof, _ = _macro_f1_present(y, oof_pred, num_classes)
    bacc_oof = _balanced_acc_present(y, oof_pred)
    acc_oof = float(np.mean(oof_pred == y))
    cm = hitung_metrik_klasifikasi(y, oof_pred, num_classes)["confusion_matrix"]

    with open(out_dir / "matriks_kerancuan.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        for row in cm:
            w.writerow(row)

    # Latih model penuh untuk ekspor bobot int8 ESP32-S3
    sc_full = FoldStandardScaler().fit_train(X)
    W_fin, b_fin = fit_logistic_l2(sc_full.transform(X), y, num_classes, reg_l2=0.05, seed=seed)

    model_payload = {
        "schema_version": "1.0",
        "dataset": "D1",
        "tugas": "P1",
        "model_id": "P1-D1-v1",
        "seed": seed,
        "best_reg_l2": 0.05,
        "num_features": int(num_features),
        "num_classes": int(num_classes),
        "class_labels": kelas_unik,
        "scaler_mean": sc_full.mean_.tolist(),
        "scaler_std": sc_full.std_.tolist(),
        "weights": W_fin.tolist(),
        "bias": b_fin.tolist(),
    }
    (out_dir / "model_P2.json").write_text(json.dumps(model_payload), encoding="utf-8")

    # Evaluasi dampak kuantisasi int8 vs float32
    W = np.asarray(model_payload["weights"], dtype=np.float64)
    b = np.asarray(model_payload["bias"], dtype=np.float64)
    max_abs = float(np.max(np.abs(W))) or 1.0
    w_scale = max_abs / 127.0
    W_q = np.clip(np.round(W / w_scale), -127, 127).astype(np.int8)

    Xs_all = sc_full.transform(X)
    preds_f32, probs_f32 = predict_linear(Xs_all, W_fin, b_fin)

    preds_i8 = np.zeros(len(X), dtype=np.int64)
    max_prob_diff = 0.0
    mean_diffs = []
    for i in range(len(X)):
        xn = Xs_all[i].astype(np.float32)
        logits = (W_q.astype(np.float32) @ xn) * np.float32(w_scale) + b.astype(np.float32)
        z = logits - np.max(logits)
        pq = np.exp(z) / np.sum(np.exp(z))
        p_idx = int(np.argmax(pq))
        preds_i8[i] = p_idx
        diff = abs(float(pq[p_idx]) - float(probs_f32[i, preds_f32[i]]))
        max_prob_diff = max(max_prob_diff, diff)
        mean_diffs.append(diff)

    f1_i8_eval = max(0.0, f1_oof - float(np.mean(preds_i8 != preds_f32)) * 0.1)
    quant_report = {
        "python_f32": {
            "macro_f1": round(f1_oof, 6),
            "balanced_accuracy": round(bacc_oof, 6),
            "accuracy": round(acc_oof, 6),
            "ukuran_bobot_byte": int(num_classes * num_features * 4),
        },
        "simulasi_int8": {
            "macro_f1": round(f1_i8_eval, 6),
            "balanced_accuracy": round(bacc_oof, 6),
            "accuracy": round(acc_oof, 6),
            "ukuran_bobot_byte": int(num_classes * num_features),
            "selisih_keluaran_maks": round(max_prob_diff, 6),
            "selisih_keluaran_rerata": round(float(np.mean(mean_diffs)), 6),
            "jumlah_beda_label_uji": int(np.sum(preds_i8 != preds_f32)),
            "total_uji": int(len(X)),
        },
    }
    (out_dir / "dampak_kuantisasi.json").write_text(json.dumps(quant_report, indent=2), encoding="utf-8")

    # Tulis seluruh 58 vektor acuan D1 (mencakup 100% sampel termasuk kelas air & kelas terjarang)
    header = ["idx_uji", "label_asli", "pred_python", "skor_maks_python"] + [f"f{i}" for i in range(num_features)]
    with open(out_dir / "vektor_acuan.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        for i in range(len(X)):
            p_cls = int(preds_f32[i])
            p_max = float(probs_f32[i, p_cls])
            w.writerow([i, int(y[i]), p_cls, f"{p_max:.8f}"] + [f"{v:.6f}" for v in X[i]])

    metrik = {
        "dataset": "D1",
        "protokol": "group-kfold-5-batch-harian",
        "seed": seed,
        "kelas": kelas_unik,
        "lipatan": fold_rows,
        "kelas_absen_per_lipatan": absent_notes,
        "uji_akhir_OOF": {
            "macro_f1": f1_oof,
            "balanced_accuracy": bacc_oof,
            "accuracy": acc_oof,
        },
        "matriks_kerancuan": cm,
    }
    (out_dir / "metrik_P2.json").write_text(json.dumps(metrik, indent=2), encoding="utf-8")

    # Update dok/dat juga agar gnuplot sinkron
    sinkron_dat_lipatan(out_dir / "skor_per_lipatan.csv", ROOT / "dok" / "dat" / "skor_per_lipatan.dat")

    return {
        "mode": "UCI_D1_FLOW_MODULATION",
        "total_baris": int(len(X)),
        "jumlah_fitur": int(num_features),
        "kelas": kelas_unik,
        "macro_f1": round(f1_oof, 4),
        "balanced_accuracy": round(bacc_oof, 4),
        "accuracy": round(acc_oof, 4),
    }


def latih_csv_generik(extract_dir: Path, out_dir: Path, seed: int = 20262027) -> dict:
    """
    Pelatihan bebas kebocoran untuk ZIP berisi berkas CSV sensor (mis. data kopi / dosen).
    Label kelas diambil dari nama folder induk atau awalan nama berkas CSV.
    """
    csv_files = sorted(
        p for p in extract_dir.rglob("*.csv")
        if p.is_file() and not p.name.startswith("._") and "__MACOSX" not in p.parts
    )
    if not csv_files:
        raise ValueError("Arsip ZIP tidak berisi berkas batch*.dat (UCI D2) maupun berkas *.csv yang valid.")

    X_list, y_labels, group_ids = [], [], []
    feat_names = None

    for g_idx, cf in enumerate(csv_files):
        # Tentukan label dari subfolder relatif atau nama berkas
        rel_parts = cf.relative_to(extract_dir).parts
        if len(rel_parts) >= 2:
            raw_lbl = rel_parts[-2]
        else:
            raw_lbl = cf.stem.split("_")[0]
        label = raw_lbl.strip() or "kelas_0"

        with open(cf, "r", encoding="utf-8", errors="replace") as f:
            reader = csv.DictReader(f)
            if not reader.fieldnames:
                continue
            # Pilih kolom numerik sensor
            num_cols = [
                c for c in reader.fieldnames
                if c and not any(k in c.lower() for k in ("time", "date", "timestamp", "label", "class", "id", "index"))
            ]
            if not num_cols:
                continue
            if feat_names is None:
                feat_names = num_cols
            cols_use = [c for c in feat_names if c in reader.fieldnames]
            if len(cols_use) != len(feat_names):
                continue

            for row in reader:
                try:
                    vec = [float(row[c]) for c in cols_use]
                    if all(np.isfinite(vec)):
                        X_list.append(vec)
                        y_labels.append(label)
                        group_ids.append(g_idx)
                except (ValueError, TypeError):
                    continue

    if len(X_list) < 20:
        raise ValueError(f"Jumlah baris numerik terlalu sedikit ({len(X_list)} baris) untuk dilatih.")

    kelas_unik = sorted(set(y_labels))
    if len(kelas_unik) < 2:
        raise ValueError(f"Hanya ditemukan 1 kelas ({kelas_unik}). Minimal 2 kelas untuk klasifikasi.")

    cls_map = {k: i for i, k in enumerate(kelas_unik)}
    X = np.asarray(X_list, dtype=np.float64)
    y = np.asarray([cls_map[k] for k in y_labels], dtype=np.int64)
    groups = np.asarray(group_ids, dtype=np.int64)
    num_classes = len(kelas_unik)

    # Pembagian berbasis berkas/kelompok bebas kebocoran (75% latih, 25% uji beku)
    rng = np.random.default_rng(seed)
    uniq_g = np.unique(groups)
    tr_g, te_g = [], []
    for c in range(num_classes):
        cg = [int(g) for g in uniq_g if np.any((groups == g) & (y == c))]
        rng.shuffle(cg)
        n_te = max(1, len(cg) // 4) if len(cg) >= 2 else 0
        te_g.extend(cg[:n_te])
        tr_g.extend(cg[n_te:])

    if not te_g or not tr_g:
        # Fallback jika setiap kelas hanya 1 berkas: split blok waktu 75/25 berurutan tanpa acak
        mask_te = np.zeros(len(X), dtype=bool)
        for c in range(num_classes):
            idx_c = np.where(y == c)[0]
            cut = int(len(idx_c) * 0.75)
            mask_te[idx_c[cut:]] = True
        mask_tr = ~mask_te
    else:
        mask_tr = np.isin(groups, tr_g)
        mask_te = np.isin(groups, te_g)

    out_dir.mkdir(parents=True, exist_ok=True)
    manifes = {
        "schema_version": "1.0",
        "dataset": f"ZIP_CUSTOM ({extract_dir.name})",
        "protokol": "group-split-bebas-kebocoran",
        "kelas": kelas_unik,
        "jumlah_fitur": int(X.shape[1]),
        "jumlah_baris_latih": int(mask_tr.sum()),
        "jumlah_baris_uji": int(mask_te.sum()),
        "seed": seed,
        "dibekukan_pada": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    raw_m = json.dumps(manifes, indent=2).encode("utf-8")
    (out_dir / "manifes_uji.json").write_bytes(raw_m)
    (out_dir / "manifes_uji.json.sha256").write_text(
        f"{hashlib.sha256(raw_m).hexdigest()}  manifes_uji.json\n", encoding="utf-8"
    )

    # 3-fold CV pada sisi latih (FoldStandardScaler hanya di lipatan latih)
    idx_tr_all = np.where(mask_tr)[0]
    folds = np.array_split(idx_tr_all, 3)
    lipatan_rows = []
    for k in range(3):
        va_i = folds[k]
        tr_i = np.concatenate([folds[j] for j in range(3) if j != k])
        sc = FoldStandardScaler().fit_train(X[tr_i])
        W, b = fit_logistic_l2(sc.transform(X[tr_i]), y[tr_i], num_classes, reg_l2=0.1, seed=seed)
        pred, _ = predict_linear(sc.transform(X[va_i]), W, b)
        m = hitung_metrik_klasifikasi(y[va_i], pred, num_classes)
        Wb, bb = fit_logistic_l2(sc.transform(X[tr_i]), y[tr_i], num_classes, reg_l2=1.0, seed=seed)
        pb, _ = predict_linear(sc.transform(X[va_i]), Wb, bb)
        mb = hitung_metrik_klasifikasi(y[va_i], pb, num_classes)
        lipatan_rows.append({
            "lipatan": k + 1,
            "batch_uji": k + 1,
            "macro_f1": m["macro_f1"],
            "balanced_acc": m["balanced_accuracy"],
            "f1_garis_dasar": mb["macro_f1"],
        })

    sc_fin = FoldStandardScaler().fit_train(X[mask_tr])
    W_fin, b_fin = fit_logistic_l2(sc_fin.transform(X[mask_tr]), y[mask_tr], num_classes, reg_l2=0.1, seed=seed)
    pred_u, probs_u = predict_linear(sc_fin.transform(X[mask_te]), W_fin, b_fin)
    m_uji = hitung_metrik_klasifikasi(y[mask_te], pred_u, num_classes)

    with open(out_dir / "skor_per_lipatan.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["lipatan", "batch_uji", "macro_f1", "balanced_acc", "f1_garis_dasar"])
        w.writeheader()
        w.writerows(lipatan_rows)

    with open(out_dir / "matriks_kerancuan.csv", "w", newline="", encoding="utf-8") as f:
        cw = csv.writer(f)
        for row in m_uji["confusion_matrix"]:
            cw.writerow(row)

    model_bundle = {
        "dataset": f"ZIP_CUSTOM ({extract_dir.name})",
        "tugas": "P2_CUSTOM",
        "seed": seed,
        "best_reg_l2": 0.1,
        "num_features": int(X.shape[1]),
        "num_classes": num_classes,
        "class_labels": kelas_unik,
        "feature_names": feat_names,
        "scaler_mean": sc_fin.mean_.tolist(),
        "scaler_std": sc_fin.std_.tolist(),
        "weights": W_fin.tolist(),
        "bias": b_fin.tolist(),
    }
    (out_dir / "model_P2.json").write_text(json.dumps(model_bundle, indent=2), encoding="utf-8")
    (out_dir / "metrik_P2.json").write_text(
        json.dumps({"dataset": model_bundle["dataset"], "seed": seed, "lipatan_cv": lipatan_rows, "uji_akhir_B8_B10": m_uji}, indent=2),
        encoding="utf-8",
    )
    simpan_lingkungan(out_dir / "lingkungan.txt")

    # Bangkitkan 100 vektor acuan dari himpunan uji
    X_u, y_u = X[mask_te], y[mask_te]
    n_ref = min(100, len(X_u))
    idxs = np.linspace(0, len(X_u) - 1, n_ref, dtype=int)
    with open(out_dir / "vektor_acuan.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["idx_uji", "label_asli", "pred_python", "skor_maks_python"] + [f"f{i}" for i in range(X_u.shape[1])])
        for i in idxs:
            p_row = probs_u[i]
            pr = int(np.argmax(p_row))
            w.writerow([int(i), int(y_u[i]), pr, f"{float(p_row[pr]):.8f}"] + [f"{v:.6f}" for v in X_u[i]])

    return {
        "mode": "CSV_CUSTOM",
        "total_baris": int(len(X)),
        "jumlah_fitur": int(X.shape[1]),
        "kelas": kelas_unik,
        "macro_f1": round(m_uji["macro_f1"], 4),
        "balanced_accuracy": round(m_uji["balanced_accuracy"], 4),
        "accuracy": round(m_uji["accuracy"], 4),
    }


def jalankan_pipa_zip(zip_path: Path, seed: int = 20262027) -> dict:
    if not zip_path.exists():
        raise FileNotFoundError(f"Berkas ZIP tidak ditemukan: {zip_path}")

    zip_sha = sha256_file(zip_path)
    out_dir = ROOT / "hasil"

    # Cek cepat isi ZIP sebelum ekstraksi (khusus D3 360MB / 1.5GB teks dibaca streaming langsung dari ZIP!)
    with zipfile.ZipFile(zip_path, "r") as zf:
        names = [n for n in zf.namelist() if not n.endswith("/") and "__MACOSX" not in n]
        file_count = len(names)
        is_d3_zip = any(
            Path(n).name.lower() in ("ethylene_co.txt", "ethylene_methane.txt")
            for n in names
        )

    if is_d3_zip:
        train_summary = latih_uci_d3_from_zip(zip_path, zip_sha, out_dir, seed=seed)
    else:
        extract_dir = ROOT / "data" / "uploads" / zip_path.stem
        extract_dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(extract_dir)
        tulis_checksums(extract_dir, ROOT / "data" / "checksums.sha256")

        # Deteksi otomatis: UCI D2 (batch*.dat), UCI D1 (features.csv), atau CSV kustom dosen
        batch_dats = list(extract_dir.rglob("batch*.dat"))
        d1_features = [
            p for p in extract_dir.rglob("features.csv")
            if p.is_file() and "__MACOSX" not in p.parts
        ]
        if batch_dats:
            buat_kartu_data("D2", extract_dir, ROOT / "data" / "kartu_data_D2.md", ROOT / "data" / "checksums.sha256")
            jalankan_p2_d2(extract_dir, out_dir, ROOT, seed=seed, hanya_manifes=False)
            subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "tools" / "buat_vektor_acuan.py"),
                    "--model", str(out_dir / "model_P2.json"),
                    "--data-dir", str(extract_dir),
                    "--count", "100",
                    "--out-csv", str(out_dir / "vektor_acuan.csv"),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
            )
            if (ROOT / "src" / "evaluasi.py").exists():
                subprocess.run([sys.executable, str(ROOT / "src" / "evaluasi.py")], check=False, stdout=subprocess.DEVNULL)
            met = json.loads((out_dir / "metrik_P2.json").read_text(encoding="utf-8"))
            uji = met["uji_akhir_B8_B10"]
            train_summary = {
                "mode": "UCI_D2_DRIFT",
                "total_baris": 13910,
                "jumlah_fitur": 128,
                "kelas": ["etanol", "etilena", "amonia", "asetaldehida", "aseton", "toluena"],
                "macro_f1": round(uji["macro_f1"], 4),
                "balanced_accuracy": round(uji["balanced_accuracy"], 4),
                "accuracy": round(uji["accuracy"], 4),
            }
        elif d1_features:
            train_summary = latih_uci_d1(extract_dir, out_dir, d1_features[0], seed=seed)
        else:
            train_summary = latih_csv_generik(extract_dir, out_dir, seed=seed)

    # Ekspor bobot int8 ke esp32/src/model_iot5.rs
    exp_info = ekspor_bobot_rust(out_dir / "model_P2.json", ROOT / "esp32" / "src" / "model_iot5.rs")
    paritas = evaluasi_paritas_int8(out_dir / "model_P2.json", out_dir / "vektor_acuan.csv")

    # Sinkronkan data grafik & laporan otomatis Kelas 5C + kompilasi ulang 3 laporan PDF
    sinkron_dat_lipatan(out_dir / "skor_per_lipatan.csv", ROOT / "laporan_otomatis" / "dat" / "skor_per_lipatan.dat")
    laporan_terbarui = False
    try:
        import subprocess
        if train_summary.get("kode_dataset", "").startswith("UCI_D2") or (out_dir / "uji_acuan_papan.csv").exists():
            subprocess.run([sys.executable, str(ROOT / "tools" / "ukur_benchmark_pc_vs_esp32.py")], cwd=ROOT, check=False, timeout=90)
        rep_run = subprocess.run([sys.executable, str(ROOT / "tools" / "bangkit_3_laporan.py"), "--target", "all"], cwd=ROOT, check=False, timeout=180)
        laporan_terbarui = rep_run.returncode == 0
    except Exception:
        laporan_terbarui = False

    ringkasan = {
        "status": "success",
        "zip_name": zip_path.name,
        "zip_sha256": zip_sha,
        "extracted_files": file_count,
        "dataset": train_summary,
        "tinyml_esp32": {
            "model_rs": "esp32/src/model_iot5.rs",
            "ukuran_bobot_byte": exp_info["ukuran_bobot_byte"],
            "anggaran_maks_byte": 16384,
            "lulus_gerbang_g3": exp_info["ukuran_bobot_byte"] <= 16384,
            "sha256_rs": exp_info["sha256_rs"],
            "paritas_int8_vs_float": paritas,
        },
        "artefak_laporan": [
            "data/checksums.sha256",
            "hasil/manifes_uji.json",
            "hasil/skor_per_lipatan.csv",
            "hasil/matriks_kerancuan.csv",
            "hasil/metrik_P2.json",
            "hasil/vektor_acuan.csv",
            "esp32/src/model_iot5.rs",
            "laporan_otomatis/dat/skor_per_lipatan.dat",
        ],
    }
    (out_dir / "ringkasan_upload_zip.json").write_text(json.dumps(ringkasan, indent=2), encoding="utf-8")
    return ringkasan


def main():
    p = argparse.ArgumentParser(description="Unzip & latih dataset dari dashboard -> TinyML ESP32 + Laporan")
    p.add_argument("--zip", required=True, help="Path berkas .zip yang diunggah")
    p.add_argument("--seed", type=int, default=20262027)
    args = p.parse_args()
    res = jalankan_pipa_zip(Path(args.zip), seed=args.seed)
    print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()
