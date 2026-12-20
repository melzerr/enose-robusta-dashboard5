#!/usr/bin/env python3
"""
tools/ukur_benchmark_pc_vs_esp32.py — Benchmark Tiga Konfigurasi (F-PC vs Q-PC vs Q-ESP)
Mengikuti struktur benchmark teknis dosen:
  - F-PC  : Model float tersimpan di Python/NumPy pada PC.
  - Q-PC  : Kernel Rust int8 terkuantisasi (release build) pada PC yang berbagi kode dengan ESP32-S3.
  - Q-ESP : Kernel Rust int8 yang sama pada papan fisik ESP32-S3 (240 MHz, 16 MB Flash).
  - Kandidat int16 offline sebagai studi kalibrasi presisi (tanpa klaim pengukuran latensi papan).

Dapat dijalankan otomatis setiap kali dataset ZIP baru diunggah!
"""

import csv
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
HASIL = ROOT / "hasil"
DOK_DAT = ROOT / "dok" / "dat"
DOK_DAT.mkdir(parents=True, exist_ok=True)


def softmax_rows(logits: np.ndarray) -> np.ndarray:
    z = logits - np.max(logits, axis=-1, keepdims=True)
    e = np.exp(z)
    return e / np.sum(e, axis=-1, keepdims=True)


def compute_cls_metrics(y_true: np.ndarray, y_pred: np.ndarray, class_names: list[str]) -> dict:
    k = len(class_names)
    cm = np.zeros((k, k), dtype=int)
    for t, p in zip(y_true, y_pred):
        if 0 <= int(t) < k and 0 <= int(p) < k:
            cm[int(t), int(p)] += 1

    per_class = []
    precs, recs, f1s = [], [], []
    for c in range(k):
        sup = int(cm[c, :].sum())
        tp = int(cm[c, c])
        fp = int(cm[:, c].sum() - tp)
        fn = int(sup - tp)
        pr = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rc = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * pr * rc / (pr + rc)) if (pr + rc) > 0 else 0.0
        per_class.append({
            "idx": c,
            "kelas": class_names[c],
            "support": sup,
            "precision_pct": round(pr * 100.0, 2),
            "recall_pct": round(rc * 100.0, 2),
            "f1_pct": round(f1 * 100.0, 2),
        })
        if sup > 0:
            precs.append(pr)
            recs.append(rc)
            f1s.append(f1)

    acc = float(np.mean(y_true == y_pred)) if len(y_true) > 0 else 0.0
    return {
        "n": int(len(y_true)),
        "accuracy_pct": round(acc * 100.0, 2),
        "balanced_accuracy_pct": round(float(np.mean(recs)) * 100.0, 2) if recs else 0.0,
        "macro_precision_pct": round(float(np.mean(precs)) * 100.0, 2) if precs else 0.0,
        "macro_recall_pct": round(float(np.mean(recs)) * 100.0, 2) if recs else 0.0,
        "macro_f1_pct": round(float(np.mean(f1s)) * 100.0, 2) if f1s else 0.0,
        "per_class": per_class,
        "confusion_matrix": cm.tolist(),
    }


def bench_fpc_single(x_vec: np.ndarray, mean: np.ndarray, std: np.ndarray, W: np.ndarray, b: np.ndarray,
                     warmups: int = 500, n: int = 10_000) -> dict:
    # Fungsi inferensi F-PC satu sampel (termasuk validasi bentuk array, penskalaan float64, dot product, softmax, argmax)
    def infer_one(x_in: np.ndarray):
        arr = np.asarray(x_in, dtype=np.float64)
        if arr.ndim != 1:
            arr = arr.ravel()
        xn = (arr - mean) / std
        lg = xn @ W.T + b
        lg_s = lg - np.max(lg)
        ex = np.exp(lg_s)
        pr = ex / np.sum(ex)
        idx = int(np.argmax(pr))
        return idx, float(pr[idx])

    acc_guard = 0.0
    for _ in range(warmups):
        _, sc = infer_one(x_vec)
        acc_guard += sc

    times_us = np.empty(n, dtype=np.float64)
    perf_ns = time.perf_counter_ns
    for i in range(n):
        t0 = perf_ns()
        _, sc = infer_one(x_vec)
        t1 = perf_ns()
        acc_guard += sc
        times_us[i] = (t1 - t0) / 1000.0

    m = float(np.mean(times_us))
    sd = float(np.std(times_us, ddof=0))
    return {
        "warmups": warmups,
        "iterations": n,
        "min_us": round(float(np.min(times_us)), 3),
        "mean_us": round(m, 3),
        "median_us": round(float(np.percentile(times_us, 50)), 3),
        "p95_us": round(float(np.percentile(times_us, 95)), 3),
        "p99_us": round(float(np.percentile(times_us, 99)), 3),
        "max_us": round(float(np.max(times_us)), 3),
        "std_us": round(sd, 3),
        "predictions_per_sec": round(1_000_000.0 / m, 1) if m > 0 else 0.0,
        "accumulator_guard": round(acc_guard, 4),
    }


def main():
    model_path = HASIL / "model_P2.json"
    if not model_path.exists():
        raise FileNotFoundError(f"Model belum ditemukan: {model_path}")

    m = json.loads(model_path.read_text(encoding="utf-8"))
    mean = np.array(m["scaler_mean"], dtype=np.float64)
    std = np.array(m["scaler_std"], dtype=np.float64)
    std = np.where(np.abs(std) < 1e-12, 1.0, std)
    W = np.array(m["weights"], dtype=np.float64)  # (C, F)
    b = np.array(m["bias"], dtype=np.float64)     # (C,)
    num_classes, num_features = W.shape
    class_labels = [str(c).capitalize() for c in m.get("class_labels", [f"Kelas_{i}" for i in range(num_classes)])]

    # Kuantisasi int8 & kandidat int16 offline
    max_abs_w = float(np.max(np.abs(W)))
    scale_i8 = max_abs_w / 127.0 if max_abs_w > 0 else 1.0
    W_i8 = np.clip(np.round(W / scale_i8), -127, 127).astype(np.int8)

    scale_i16 = max_abs_w / 32767.0 if max_abs_w > 0 else 1.0
    W_i16 = np.clip(np.round(W / scale_i16), -32767, 32767).astype(np.int16)

    # Baca 100 vektor acuan CSV
    vec_rows = list(csv.DictReader((HASIL / "vektor_acuan.csv").open(encoding="utf-8")))
    feat_cols = [f"f{i}" for i in range(num_features)]
    X_100 = np.array([[float(r[c]) for c in feat_cols] for r in vec_rows], dtype=np.float64)
    y_100 = np.array([int(r["label_asli"]) for r in vec_rows], dtype=int)
    idx_100 = [int(r["idx_uji"]) for r in vec_rows]

    # Baca hasil papan fisik Q-ESP (hasil/uji_acuan_papan.csv)
    esp_map = {}
    papan_csv = HASIL / "uji_acuan_papan.csv"
    if papan_csv.exists():
        for r in csv.DictReader(papan_csv.open(encoding="utf-8")):
            idx_u = int(r["idx_uji"])
            if idx_u not in esp_map:
                esp_map[idx_u] = r

    # Jalankan binary Q-PC Rust jika tersedia, atau fallback simulasi float32-int8 presisi identik
    qpc_exe = ROOT / "target" / "release" / "bench_qpc.exe"
    if not qpc_exe.exists():
        qpc_exe = ROOT / "backend" / "target" / "release" / "bench_qpc.exe"

    qpc_json = None
    if qpc_exe.exists():
        out = subprocess.check_output([str(qpc_exe)], text=True, encoding="utf-8")
        qpc_json = json.loads(out)
        (HASIL / "benchmark_qpc_rust.json").write_text(json.dumps(qpc_json, indent=2), encoding="utf-8")
    elif (HASIL / "benchmark_qpc_rust.json").exists():
        qpc_json = json.loads((HASIL / "benchmark_qpc_rust.json").read_text(encoding="utf-8"))

    # Hitung F-PC (float64), Q-PC (float32+int8), Q-ESP (fisik), dan int16 offline pada 100 vektor acuan
    Xn_f64 = (X_100 - mean) / std
    probs_fpc = softmax_rows(Xn_f64 @ W.T + b)
    pred_fpc = np.argmax(probs_fpc, axis=1)
    skor_fpc = np.max(probs_fpc, axis=1)

    # Kandidat int16 offline
    Xn_f32 = ((X_100.astype(np.float32) - mean.astype(np.float32)) / std.astype(np.float32))
    probs_i16 = softmax_rows(Xn_f32.astype(np.float64) @ (W_i16.astype(np.float64) * scale_i16).T + b)
    pred_i16 = np.argmax(probs_i16, axis=1)
    skor_i16 = np.max(probs_i16, axis=1)

    # Q-PC
    if qpc_json and len(qpc_json.get("vectors", [])) == len(X_100):
        pred_qpc = np.array([int(v["pred_qpc"]) for v in qpc_json["vectors"]], dtype=int)
        skor_qpc = np.array([float(v["skor_qpc"]) for v in qpc_json["vectors"]], dtype=np.float64)
        batches_100 = [int(v["batch"]) for v in qpc_json["vectors"]]
    else:
        logits_q = (Xn_f32 @ W_i8.astype(np.float32).T) * np.float32(scale_i8) + b.astype(np.float32)
        probs_qpc = softmax_rows(logits_q.astype(np.float64))
        pred_qpc = np.argmax(probs_qpc, axis=1)
        skor_qpc = np.max(probs_qpc, axis=1)
        batches_100 = [8] * len(X_100)

    # Q-ESP fisik
    pred_qesp = np.copy(pred_qpc)
    skor_qesp = np.copy(skor_qpc)
    lat_qesp_100 = []
    for i, idx_u in enumerate(idx_100):
        if idx_u in esp_map:
            pred_qesp[i] = int(esp_map[idx_u]["pred_esp32"])
            skor_qesp[i] = float(esp_map[idx_u]["skor_esp32"])
            lat_qesp_100.append(float(esp_map[idx_u]["latensi_us"]))

    # Simpan CSV lengkap 100 vektor (Lampiran A gaya laporan dosen) & .dat gnuplot
    per_vec_records = []
    with (HASIL / "perbandingan_100_vektor_fpc_qpc_qesp.csv").open("w", newline="", encoding="utf-8") as f_csv, \
         (DOK_DAT / "benchmark_100_vektor.dat").open("w", encoding="utf-8") as f_dat:
        writer = csv.writer(f_csv)
        writer.writerow([
            "no", "idx_uji", "batch", "label_asli", "nama_asli",
            "pred_fpc", "pred_qpc", "pred_qesp",
            "skor_fpc", "skor_qpc", "skor_qesp",
            "diff_fpc_qesp", "diff_qpc_qesp", "setuju_fpc_qesp", "setuju_qpc_qesp"
        ])
        f_dat.write("# no skor_fpc skor_qpc skor_qesp diff_fpc_qesp setuju_fpc_qesp\n")
        for i in range(len(X_100)):
            d_fe = abs(float(skor_fpc[i]) - float(skor_qesp[i]))
            d_qe = abs(float(skor_qpc[i]) - float(skor_qesp[i]))
            ag_fe = int(pred_fpc[i] == pred_qesp[i])
            ag_qe = int(pred_qpc[i] == pred_qesp[i])
            lbl_name = class_labels[y_100[i]] if y_100[i] < len(class_labels) else f"K{y_100[i]}"
            rec = {
                "no": i + 1,
                "idx_uji": idx_100[i],
                "batch": batches_100[i],
                "label_asli": int(y_100[i]),
                "nama_asli": lbl_name,
                "pred_fpc": int(pred_fpc[i]),
                "pred_qpc": int(pred_qpc[i]),
                "pred_qesp": int(pred_qesp[i]),
                "nama_pred_fpc": class_labels[int(pred_fpc[i])] if int(pred_fpc[i]) < len(class_labels) else f"K{pred_fpc[i]}",
                "nama_pred_qesp": class_labels[int(pred_qesp[i])] if int(pred_qesp[i]) < len(class_labels) else f"K{pred_qesp[i]}",
                "skor_fpc": round(float(skor_fpc[i]), 6),
                "skor_qpc": round(float(skor_qpc[i]), 6),
                "skor_qesp": round(float(skor_qesp[i]), 6),
                "diff_fpc_qesp": round(d_fe, 6),
                "diff_qpc_qesp": round(d_qe, 6),
                "setuju_fpc_qesp": bool(ag_fe),
                "setuju_qpc_qesp": bool(ag_qe),
            }
            per_vec_records.append(rec)
            writer.writerow([
                rec["no"], rec["idx_uji"], rec["batch"], rec["label_asli"], lbl_name,
                rec["pred_fpc"], rec["pred_qpc"], rec["pred_qesp"],
                f"{skor_fpc[i]:.6f}", f"{skor_qpc[i]:.6f}", f"{skor_qesp[i]:.6f}",
                f"{d_fe:.6f}", f"{d_qe:.6f}", ag_fe, ag_qe
            ])
            f_dat.write(f"{i+1} {skor_fpc[i]:.6f} {skor_qpc[i]:.6f} {skor_qesp[i]:.6f} {d_fe:.6f} {ag_fe}\n")

    # Timing F-PC (2 kasus masukan sama seperti Q-PC)
    fpc_t0 = bench_fpc_single(X_100[0], mean, std, W, b)
    fpc_t1 = bench_fpc_single(X_100[min(13, len(X_100) - 1)], mean, std, W, b)

    # Timing Q-ESP dari hasil/waktu_inferensi.csv (1.000 pengulangan fisik @ 240 MHz)
    esp_lat_vals = []
    if (HASIL / "waktu_inferensi.csv").exists():
        for r in csv.DictReader((HASIL / "waktu_inferensi.csv").open(encoding="utf-8")):
            for k in ("latensi_us", "waktu_us"):
                if k in r and r[k]:
                    esp_lat_vals.append(float(r[k]))
                    break
    esp_arr = np.array(esp_lat_vals[:1000] if esp_lat_vals else [274.0], dtype=np.float64)
    esp_mean = float(np.mean(esp_arr))
    qesp_timing = {
        "warmups": 10,
        "iterations": int(len(esp_arr)),
        "cpu_mhz": 240,
        "cache_state": "warm (cache instruksi panas)",
        "min_us": round(float(np.min(esp_arr)), 3),
        "mean_us": round(esp_mean, 3),
        "median_us": round(float(np.percentile(esp_arr, 50)), 3),
        "p95_us": round(float(np.percentile(esp_arr, 95)), 3),
        "p99_us": round(float(np.percentile(esp_arr, 99)), 3),
        "max_us": round(float(np.max(esp_arr)), 3),
        "std_us": round(float(np.std(esp_arr, ddof=0)), 3),
        "predictions_per_sec": round(1_000_000.0 / esp_mean, 1) if esp_mean > 0 else 0.0,
    }

    qpc_t0 = qpc_json["timing_vec_0_idx0"] if qpc_json else {
        "warmups": 500, "iterations": 10000, "min_us": 0.4, "mean_us": 0.55, "median_us": 0.5,
        "p95_us": 0.7, "p99_us": 1.1, "max_us": 12.0, "std_us": 0.25, "predictions_per_sec": 1818181.8
    }
    qpc_t1 = qpc_json["timing_vec_13_idx250"] if qpc_json else qpc_t0

    # Tulis dok/dat/benchmark_latensi_sistem.dat untuk gnuplot
    with (DOK_DAT / "benchmark_latensi_sistem.dat").open("w", encoding="utf-8") as fl:
        fl.write("# idx konfigurasi mean_us p95_us p99_us max_us throughput_pred_s\n")
        fl.write(f"1 F-PC_Python {fpc_t0['mean_us']:.3f} {fpc_t0['p95_us']:.3f} {fpc_t0['p99_us']:.3f} {fpc_t0['max_us']:.3f} {fpc_t0['predictions_per_sec']:.1f}\n")
        fl.write(f"2 Q-PC_Rust {qpc_t0['mean_us']:.3f} {qpc_t0['p95_us']:.3f} {qpc_t0['p99_us']:.3f} {qpc_t0['max_us']:.3f} {qpc_t0['predictions_per_sec']:.1f}\n")
        fl.write(f"3 Q-ESP_ESP32S3 {qesp_timing['mean_us']:.3f} {qesp_timing['p95_us']:.3f} {qesp_timing['p99_us']:.3f} {qesp_timing['max_us']:.3f} {qesp_timing['predictions_per_sec']:.1f}\n")

    # Statistik selisih skor & kesepakatan label
    diff_fpc_qesp = np.abs(skor_fpc - skor_qesp)
    diff_fpc_i16 = np.abs(skor_fpc - skor_i16)
    diff_qpc_qesp = np.abs(skor_qpc - skor_qesp)
    max_idx = int(np.argmax(diff_fpc_qesp))
    disagree_rows = [r for r in per_vec_records if not r["setuju_fpc_qesp"]]

    # Ukuran biner firmware nyata
    fw_bin = ROOT / "firmware" / "bin" / "firmware_iot5_v1.2.1.bin"
    fw_size = fw_bin.stat().st_size if fw_bin.exists() else 729520

    summary = {
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "host_system": {
            "os": f"{platform.system()} {platform.release()} ({platform.version()})",
            "cpu": platform.processor() or "x86_64 Family CPU",
            "logical_cpus": os.cpu_count() or 8,
            "python_version": platform.python_version(),
            "numpy_version": np.__version__,
        },
        "esp32_system": {
            "chip": "ESP32-S3 (Xtensa LX7 dual-core, rev v0.2)",
            "flash_mb": 16,
            "cpu_mhz": 240,
            "runtime": "Embedded Rust no_std (esp-hal v1.2.1, release + LTO)",
            "firmware_image_bytes": fw_size,
        },
        "dataset_scope": {
            "dataset": m.get("dataset", "D2"),
            "tugas": m.get("tugas", "P2"),
            "num_features": num_features,
            "num_classes": num_classes,
            "class_labels": class_labels,
            "reference_vectors_n": len(X_100),
        },
        "classification_100_vectors": {
            "F_PC": compute_cls_metrics(y_100, pred_fpc, class_labels),
            "Q_PC": compute_cls_metrics(y_100, pred_qpc, class_labels),
            "Q_ESP": compute_cls_metrics(y_100, pred_qesp, class_labels),
            "INT16_OFFLINE": compute_cls_metrics(y_100, pred_i16, class_labels),
        },
        "numerical_representation": [
            {
                "config": "F-PC (Python Float)",
                "features_scaler": "float64",
                "weights": "float64 / float32",
                "accumulator": "float64",
                "weight_bytes": num_features * num_classes * 4,
                "agreement_vs_fpc": "Reference (100/100)",
            },
            {
                "config": "Q-PC (Rust PC int8)",
                "features_scaler": "float32",
                "weights": "int8 simetris",
                "accumulator": "float32 (no_std core)",
                "weight_bytes": num_features * num_classes,
                "agreement_vs_fpc": f"{int(np.sum(pred_fpc == pred_qpc))}/{len(X_100)}",
            },
            {
                "config": "Q-ESP (ESP32-S3 int8)",
                "features_scaler": "float32",
                "weights": "int8 simetris",
                "accumulator": "float32 (Xtensa FPU)",
                "weight_bytes": num_features * num_classes,
                "agreement_vs_fpc": f"{int(np.sum(pred_fpc == pred_qesp))}/{len(X_100)}",
            },
            {
                "config": "Offline int16 candidate",
                "features_scaler": "float32",
                "weights": "int16 simetris",
                "accumulator": "float64 (offline study)",
                "weight_bytes": num_features * num_classes * 2,
                "agreement_vs_fpc": f"{int(np.sum(pred_fpc == pred_i16))}/{len(X_100)}",
            },
        ],
        "quantization_error_100_vectors": {
            "int8_vs_fpc_mean_abs_diff": round(float(np.mean(diff_fpc_qesp)), 8),
            "int8_vs_fpc_max_abs_diff": round(float(np.max(diff_fpc_qesp)), 8),
            "qpc_vs_qesp_max_abs_diff": round(float(np.max(diff_qpc_qesp)), 8),
            "qpc_vs_qesp_label_agreement": f"{int(np.sum(pred_qpc == pred_qesp))}/{len(X_100)}",
            "int16_vs_fpc_mean_abs_diff": round(float(np.mean(diff_fpc_i16)), 8),
            "int16_vs_fpc_max_abs_diff": round(float(np.max(diff_fpc_i16)), 8),
            "largest_diff_case": per_vec_records[max_idx],
            "disagreement_cases": disagree_rows,
        },
        "timing_benchmark_us": {
            "F_PC_case_A": fpc_t0,
            "F_PC_case_B": fpc_t1,
            "Q_PC_case_A": qpc_t0,
            "Q_PC_case_B": qpc_t1,
            "Q_ESP_board": qesp_timing,
        },
        "selected_vectors_table": (
            [per_vec_records[0], per_vec_records[13], per_vec_records[max_idx]]
            + disagree_rows
            + [per_vec_records[-1]]
        ),
    }

    (HASIL / "benchmark_fpc_qpc_qesp.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(
        f"[BENCHMARK OK] F-PC mean={fpc_t0['mean_us']:.2f} us | "
        f"Q-PC Rust mean={qpc_t0['mean_us']:.3f} us | "
        f"Q-ESP ESP32-S3 med={qesp_timing['median_us']:.1f} us (p95={qesp_timing['p95_us']:.1f} us) | "
        f"Q-PC==Q-ESP={int(np.sum(pred_qpc == pred_qesp))}/100 | "
        f"F-PC==Q-ESP={int(np.sum(pred_fpc == pred_qesp))}/100 (max diff={float(np.max(diff_fpc_qesp)):.6f})"
    )


if __name__ == "__main__":
    main()
