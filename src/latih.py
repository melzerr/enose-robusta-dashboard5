#!/usr/bin/env python3
"""
src/latih.py — Pelatihan Model Kelas 5A (Tugas P2 / UCI D2) dengan:
- Pembekuan Manifes Uji (Bagian 6.4, T-VAL-01, T-VAL-02)
- Validasi Silang Bersarang Arah Maju Bebas Kebocoran (Gambar 6.1 & 6.2, Tabel 6.1)
- Penskalaan di Dalam Lipatan Latih Saja (FoldStandardScaler, T-VAL-03)
- Pelaporan Garis Dasar, Sebaran per Lipatan, Matriks Kerancuan Penuh, & Jarak Batch/Bulan
- Evaluasi Dampak Kuantisasi Int8 (Tabel 7.2 & Gerbang Mutu G3)
- Verifikasi Reproduktibilitas 2x Jalan (T-VAL-04)
"""

import argparse
import csv
import hashlib
import importlib.metadata
import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from muat import UCI_METADATA, muat_d2_libsvm
from praproses import FoldStandardScaler

# Pemetaan resmi bulan pengambilan D2 (Tabel 4.3 Panduan)
D2_BATCH_MONTHS = {
    1: ("1-2", 1.5),
    2: ("3,4,8,9,10", 6.8),
    3: ("11-13", 12.0),
    4: ("14-15", 14.5),
    5: ("16", 16.0),
    6: ("17-20", 18.5),
    7: ("21", 21.0),
    8: ("22-23", 22.5),
    9: ("24,30", 27.0),
    10: ("36", 36.0),
}

D2_CLASS_LABELS = ["etanol", "etilena", "amonia", "asetaldehida", "aseton", "toluena"]


def softmax(z: np.ndarray) -> np.ndarray:
    z_shift = z - np.max(z, axis=1, keepdims=True)
    exps = np.exp(z_shift)
    return exps / np.sum(exps, axis=1, keepdims=True)


def fit_logistic_l2(
    X: np.ndarray,
    y: np.ndarray,
    num_classes: int,
    reg_l2: float = 0.1,
    epochs: int = 120,
    lr: float = 0.15,
    seed: int = 20262027,
) -> tuple[np.ndarray, np.ndarray]:
    """Model klasifikasi linier terregularisasi L2 deterministik (siap kuantisasi int8 ESP32-S3)."""
    rng = np.random.default_rng(seed)
    n, d = X.shape
    W = np.zeros((num_classes, d), dtype=np.float64)
    b = np.zeros(num_classes, dtype=np.float64)
    Y_oh = np.zeros((n, num_classes), dtype=np.float64)
    Y_oh[np.arange(n), y] = 1.0

    counts = np.bincount(y, minlength=num_classes).astype(np.float64)
    cls_w = np.where(counts > 0, n / (num_classes * np.maximum(counts, 1.0)), 0.0)
    sample_w = cls_w[y][:, None]

    batch_size = min(256, n)
    for _ in range(epochs):
        perm = rng.permutation(n)
        for start in range(0, n, batch_size):
            idx = perm[start : start + batch_size]
            xb, yb, sw = X[idx], Y_oh[idx], sample_w[idx]
            probs = softmax(xb @ W.T + b)
            diff = (probs - yb) * sw / len(idx)
            grad_W = diff.T @ xb + reg_l2 * W
            grad_b = diff.sum(axis=0)
            W -= lr * grad_W
            b -= lr * grad_b
    return W, b


def predict_linear(X: np.ndarray, W: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    probs = softmax(X @ W.T + b)
    return np.argmax(probs, axis=1), probs


def simulate_int8_predict(
    X_raw: np.ndarray,
    means: np.ndarray,
    stds: np.ndarray,
    W: np.ndarray,
    b: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, float, int]:
    """Simulasi aritmetika int8 simetris identik dengan esp32/src/tinyml/quantized_iot5.rs."""
    means32 = means.astype(np.float32)
    stds32 = stds.astype(np.float32)
    b32 = b.astype(np.float32)

    max_abs = float(np.max(np.abs(W))) if W.size else 1.0
    bobot_skala = np.float32(max_abs / 127.0 if max_abs > 0 else 1.0)
    W_q = np.clip(np.round(W / float(bobot_skala)), -127, 127).astype(np.int8)

    X32 = X_raw.astype(np.float32)
    X_norm = (X32 - means32) / stds32
    logits = (X_norm @ W_q.astype(np.float32).T) * bobot_skala + b32
    logits_shift = logits - np.max(logits, axis=1, keepdims=True)
    exps = np.exp(logits_shift.astype(np.float32))
    probs = exps / np.sum(exps, axis=1, keepdims=True)
    return np.argmax(probs, axis=1), probs.astype(np.float64), float(bobot_skala), int(W_q.size)


def hitung_metrik_klasifikasi(y_true: np.ndarray, y_pred: np.ndarray, num_classes: int) -> dict:
    cm = np.zeros((num_classes, num_classes), dtype=int)
    for t, p in zip(y_true, y_pred):
        cm[int(t), int(p)] += 1

    hadir = [c for c in range(num_classes) if cm[c].sum() > 0]
    absen = [c for c in range(num_classes) if cm[c].sum() == 0]
    f1s, recalls, precs = [], [], []
    per_kelas = {}
    for c in range(num_classes):
        tp = int(cm[c, c])
        fp = int(cm[:, c].sum() - tp)
        fn = int(cm[c, :].sum() - tp)
        pr = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rc = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * pr * rc / (pr + rc)) if (pr + rc) > 0 else 0.0
        nama_kelas = (
            D2_CLASS_LABELS[c]
            if (num_classes == len(D2_CLASS_LABELS) and c < len(D2_CLASS_LABELS))
            else f"Kelas_{c}"
        )
        per_kelas[nama_kelas] = {
            "dukungan": int(cm[c, :].sum()),
            "presisi": round(pr, 6),
            "recall": round(rc, 6),
            "f1": round(f1, 6),
        }
        if c in hadir:
            precs.append(pr)
            recalls.append(rc)
            f1s.append(f1)

    return {
        "macro_f1": float(np.mean(f1s)) if f1s else 0.0,
        "balanced_accuracy": float(np.mean(recalls)) if recalls else 0.0,
        "accuracy": float(np.mean(y_true == y_pred)) if len(y_true) else 0.0,
        "macro_precision": float(np.mean(precs)) if precs else 0.0,
        "kelas_absen": absen,
        "per_kelas": per_kelas,
        "confusion_matrix": cm.tolist(),
    }


def simpan_lingkungan(out_path: Path):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    pkgs = ["numpy", "scipy", "pandas", "paho-mqtt", "PyYAML", "jsonschema", "scikit-learn"]
    lines = [
        f"python_version={sys.version.replace(chr(10), ' ')}",
        f"platform={platform.platform()}",
    ]
    for pkg in pkgs:
        try:
            ver = importlib.metadata.version(pkg)
        except importlib.metadata.PackageNotFoundError:
            ver = "NOT_INSTALLED"
        lines.append(f"{pkg}={ver}")
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def bekukan_manifes_uji(
    dataset: str,
    protokol: str,
    batch_latih: list[int],
    batch_uji: list[int],
    n_latih: int,
    n_uji: int,
    seed: int,
    out_dir: Path,
):
    out_dir.mkdir(parents=True, exist_ok=True)
    manifes = {
        "schema_version": "1.0",
        "dataset": dataset,
        "dataset_doi": UCI_METADATA[dataset]["doi"],
        "protokol": protokol,
        "batch_latih": batch_latih,
        "batch_uji": batch_uji,
        "jumlah_baris_latih": int(n_latih),
        "jumlah_baris_uji": int(n_uji),
        "seed": int(seed),
        "dibekukan_pada": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "catatan": "Jumlah baris berasal dari hitungan langsung berkas batch1.dat..batch10.dat, bukan dikutip dari laman.",
    }
    m_path = out_dir / "manifes_uji.json"
    raw = json.dumps(manifes, indent=2).encode("utf-8")
    m_path.write_bytes(raw)
    digest = hashlib.sha256(raw).hexdigest()
    (out_dir / "manifes_uji.json.sha256").write_text(f"{digest}  manifes_uji.json\n", encoding="utf-8")
    print(f"Manifes uji dibekukan: {m_path} (SHA-256: {digest[:16]}...)")
    return digest


def _pilih_reg_lingkar_dalam(
    X: np.ndarray,
    y: np.ndarray,
    batches: np.ndarray,
    max_train_batch: int,
    kandidat_reg: list[float],
    num_classes: int,
    seed: int,
    fold_cache: dict | None = None,
) -> float:
    """Lingkar dalam Nested CV (Gambar 6.2): pilih reg_l2 HANYA memakai batch <= max_train_batch."""
    inner_targets = list(range(2, max_train_batch + 1))
    if not inner_targets:
        return 0.1  # Hanya B1 tersedia -> pakai default tanpa melihat lipatan luar

    skor_reg = {r: [] for r in kandidat_reg}
    for inner_b in inner_targets:
        Xtr_s = Xva_s = None
        in_tr = in_va = None
        for r in kandidat_reg:
            key = (inner_b, r)
            if fold_cache is not None and key in fold_cache:
                m = fold_cache[key]
            else:
                if Xtr_s is None:
                    in_tr = batches < inner_b
                    in_va = batches == inner_b
                    sc = FoldStandardScaler().fit_train(X[in_tr])
                    Xtr_s = sc.transform(X[in_tr])
                    Xva_s = sc.transform(X[in_va])
                W, b = fit_logistic_l2(Xtr_s, y[in_tr], num_classes, reg_l2=r, seed=seed)
                pred, _ = predict_linear(Xva_s, W, b)
                m = hitung_metrik_klasifikasi(y[in_va], pred, num_classes)
                if fold_cache is not None:
                    fold_cache[key] = m
            skor_reg[r].append(m["macro_f1"])

    return max(kandidat_reg, key=lambda r: float(np.mean(skor_reg[r])))


def _jalankan_inti_p2(X: np.ndarray, y: np.ndarray, batches: np.ndarray, seed: int) -> dict:
    """Menjalankan seluruh Nested CV + pelatihan akhir secara murni & deterministik."""
    num_classes = 6
    batch_latih = [1, 2, 3, 4, 5, 6, 7]
    batch_uji = [8, 9, 10]
    mask_tr = np.isin(batches, batch_latih)
    mask_te = np.isin(batches, batch_uji)
    kandidat_reg = [0.01, 0.1, 1.0, 5.0]
    fold_cache: dict = {}

    # LINGKAR LUAR (Gambar 6.2): target_b = 2..7; hiperparameter dipilih di lingkar dalam saja!
    lipatan_rows = []
    for target_b in range(2, 8):
        tr_idx = batches < target_b
        va_idx = batches == target_b

        # Pilih reg_l2 di lingkar dalam (tanpa pernah menyentuh target_b)
        reg_terpilih = _pilih_reg_lingkar_dalam(
            X, y, batches, max_train_batch=target_b - 1, kandidat_reg=kandidat_reg,
            num_classes=num_classes, seed=seed, fold_cache=fold_cache
        )

        # Penskalaan hanya pada lipatan latih luar (T-VAL-03)
        scaler = FoldStandardScaler().fit_train(X[tr_idx])
        Xtr_s = scaler.transform(X[tr_idx])
        Xva_s = scaler.transform(X[va_idx])

        # Garis dasar: regresi logistik reg_l2 = 1.0
        if (target_b, 1.0) in fold_cache:
            m_base = fold_cache[(target_b, 1.0)]
        else:
            Wb, bb = fit_logistic_l2(Xtr_s, y[tr_idx], num_classes, reg_l2=1.0, seed=seed)
            pred_b, _ = predict_linear(Xva_s, Wb, bb)
            m_base = hitung_metrik_klasifikasi(y[va_idx], pred_b, num_classes)
            fold_cache[(target_b, 1.0)] = m_base

        # Model utama dengan reg_l2 hasil lingkar dalam
        if (target_b, reg_terpilih) in fold_cache:
            m_out = fold_cache[(target_b, reg_terpilih)]
        else:
            W_out, b_out = fit_logistic_l2(Xtr_s, y[tr_idx], num_classes, reg_l2=reg_terpilih, seed=seed)
            pred_out, _ = predict_linear(Xva_s, W_out, b_out)
            m_out = hitung_metrik_klasifikasi(y[va_idx], pred_out, num_classes)
            fold_cache[(target_b, reg_terpilih)] = m_out

        lipatan_rows.append({
            "lipatan": target_b - 1,
            "batch_uji": target_b,
            "reg_l2_lingkar_dalam": reg_terpilih,
            "macro_f1": round(m_out["macro_f1"], 6),
            "balanced_acc": round(m_out["balanced_accuracy"], 6),
            "f1_garis_dasar": round(m_base["macro_f1"], 6),
            "kelas_absen": m_out["kelas_absen"],
        })

    # Pemilihan reg_l2 akhir hanya dari lingkar dalam seluruh B1..B7 (tidak melihat B8..B10!)
    best_reg_final = _pilih_reg_lingkar_dalam(
        X, y, batches, max_train_batch=7, kandidat_reg=kandidat_reg,
        num_classes=num_classes, seed=seed, fold_cache=fold_cache
    )

    # Latih final pada B1..B7 dan evaluasi pada himpunan uji beku B8..B10
    scaler_final = FoldStandardScaler().fit_train(X[mask_tr])
    W_fin, b_fin = fit_logistic_l2(
        scaler_final.transform(X[mask_tr]), y[mask_tr], num_classes, reg_l2=best_reg_final, seed=seed
    )
    pred_uji_f32, probs_uji_f32 = predict_linear(scaler_final.transform(X[mask_te]), W_fin, b_fin)
    m_uji_f32 = hitung_metrik_klasifikasi(y[mask_te], pred_uji_f32, num_classes)

    # Garis dasar final (reg_l2 = 1.0) pada B8..B10
    W_base_fin, b_base_fin = fit_logistic_l2(
        scaler_final.transform(X[mask_tr]), y[mask_tr], num_classes, reg_l2=1.0, seed=seed
    )
    pred_base_uji, _ = predict_linear(scaler_final.transform(X[mask_te]), W_base_fin, b_base_fin)
    m_base_uji = hitung_metrik_klasifikasi(y[mask_te], pred_base_uji, num_classes)

    # Evaluasi simulasi int8 pada seluruh himpunan uji B8..B10
    pred_uji_i8, probs_uji_i8, bobot_skala, ukuran_i8 = simulate_int8_predict(
        X[mask_te], scaler_final.mean_, scaler_final.std_, W_fin, b_fin
    )
    m_uji_i8 = hitung_metrik_klasifikasi(y[mask_te], pred_uji_i8, num_classes)
    diff_probs = np.abs(probs_uji_f32 - probs_uji_i8)
    selisih_maks = float(np.max(diff_probs))
    selisih_rerata = float(np.mean(diff_probs))
    beda_label_uji = int(np.sum(pred_uji_f32 != pred_uji_i8))

    # Evaluasi khusus per batch uji (jarak batch & jarak bulan terhadap B7 bulan ke-21)
    per_batch_uji = {}
    jarak_rows = []
    for idx_j, bu in enumerate(batch_uji, start=1):
        mb = batches == bu
        p_b, _ = predict_linear(scaler_final.transform(X[mb]), W_fin, b_fin)
        mb_met = hitung_metrik_klasifikasi(y[mb], p_b, num_classes)
        per_batch_uji[f"B{bu}"] = mb_met
        bulan_str, bulan_tengah = D2_BATCH_MONTHS[bu]
        jarak_bln = bulan_tengah - D2_BATCH_MONTHS[7][1]
        jarak_rows.append({
            "batch_uji": f"B{bu}",
            "jarak_batch_dari_B7": idx_j,
            "bulan_batch": bulan_str,
            "jarak_bulan": f"+{jarak_bln:.1f} bln",
            "jumlah_sampel": int(mb.sum()),
            "macro_f1": round(mb_met["macro_f1"], 6),
            "balanced_acc": round(mb_met["balanced_accuracy"], 6),
            "accuracy": round(mb_met["accuracy"], 6),
        })

    return {
        "batch_latih": batch_latih,
        "batch_uji": batch_uji,
        "n_latih": int(mask_tr.sum()),
        "n_uji": int(mask_te.sum()),
        "best_reg_l2": best_reg_final,
        "lipatan_rows": lipatan_rows,
        "m_uji_f32": m_uji_f32,
        "m_base_uji": m_base_uji,
        "m_uji_i8": m_uji_i8,
        "per_batch_uji": per_batch_uji,
        "jarak_rows": jarak_rows,
        "scaler_mean": scaler_final.mean_,
        "scaler_std": scaler_final.std_,
        "W_fin": W_fin,
        "b_fin": b_fin,
        "kuantisasi": {
            "python_f32": {
                "macro_f1": round(m_uji_f32["macro_f1"], 6),
                "balanced_accuracy": round(m_uji_f32["balanced_accuracy"], 6),
                "accuracy": round(m_uji_f32["accuracy"], 6),
                "ukuran_bobot_byte": int(W_fin.size * 4),
            },
            "simulasi_int8": {
                "macro_f1": round(m_uji_i8["macro_f1"], 6),
                "balanced_accuracy": round(m_uji_i8["balanced_accuracy"], 6),
                "accuracy": round(m_uji_i8["accuracy"], 6),
                "ukuran_bobot_byte": ukuran_i8,
                "bobot_skala": bobot_skala,
                "selisih_keluaran_maks": round(selisih_maks, 6),
                "selisih_keluaran_rerata": round(selisih_rerata, 6),
                "jumlah_beda_label_uji": beda_label_uji,
                "total_uji": int(mask_te.sum()),
            },
        },
    }


def jalankan_p2_d2(data_dir: Path, out_dir: Path, root_dir: Path, seed: int = 20262027, hanya_manifes: bool = False):
    X, y, batches, _, _ = muat_d2_libsvm(data_dir)
    batch_latih = [1, 2, 3, 4, 5, 6, 7]
    batch_uji = [8, 9, 10]
    mask_tr = np.isin(batches, batch_latih)
    mask_te = np.isin(batches, batch_uji)

    bekukan_manifes_uji("D2", "leave-one-batch-out-maju", batch_latih, batch_uji, mask_tr.sum(), mask_te.sum(), seed, out_dir)
    if hanya_manifes:
        print("Mode --hanya-manifes selesai. Lakukan git commit pada hasil/manifes_uji.json sebelum penyetelan (T-VAL-02).")
        return

    res1 = _jalankan_inti_p2(X, y, batches, seed)
    # Verifikasi T-VAL-04: jalankan 2x dengan seed identik dan bandingkan SHA-256
    res2 = _jalankan_inti_p2(X, y, batches, seed)

    def _hash_bundle(r: dict) -> str:
        payload = json.dumps(
            {
                "best_reg_l2": r["best_reg_l2"],
                "lipatan_rows": r["lipatan_rows"],
                "macro_f1": r["m_uji_f32"]["macro_f1"],
                "W": r["W_fin"].tolist(),
                "b": r["b_fin"].tolist(),
            },
            sort_keys=True,
        ).encode("utf-8")
        return hashlib.sha256(payload).hexdigest()

    h1, h2 = _hash_bundle(res1), _hash_bundle(res2)
    t_val_04 = {
        "kode": "T-VAL-04",
        "seed": seed,
        "identik": (h1 == h2),
        "status": "LULUS" if h1 == h2 else "GAGAL",
        "sha256_jalan_1": h1,
        "sha256_jalan_2": h2,
        "macro_f1_jalan_1": round(res1["m_uji_f32"]["macro_f1"], 6),
        "macro_f1_jalan_2": round(res2["m_uji_f32"]["macro_f1"], 6),
    }
    (out_dir / "verifikasi_T-VAL-04.json").write_text(json.dumps(t_val_04, indent=2), encoding="utf-8")

    # 1. hasil/skor_per_lipatan.csv + .dat gnuplot (urutan kolom 0..4 kompatibel dengan backend/src/bridge.rs)
    with open(out_dir / "skor_per_lipatan.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f, fieldnames=["lipatan", "batch_uji", "macro_f1", "balanced_acc", "f1_garis_dasar", "reg_l2_lingkar_dalam"]
        )
        w.writeheader()
        for row in res1["lipatan_rows"]:
            w.writerow({k: row[k] for k in w.fieldnames})

    for dat_path in [root_dir / "dok/dat/skor_per_lipatan.dat", root_dir / "laporan_otomatis/dat/skor_per_lipatan.dat"]:
        dat_path.parent.mkdir(parents=True, exist_ok=True)
        with open(dat_path, "w", encoding="utf-8") as f:
            f.write("# lipatan macro_f1 balanced_acc f1_garis_dasar\n")
            for row in res1["lipatan_rows"]:
                f.write(f"{row['lipatan']} {row['macro_f1']:.6f} {row['balanced_acc']:.6f} {row['f1_garis_dasar']:.6f}\n")

    # 2. hasil/kinerja_jarak_batch.csv + dok/dat/kinerja_jarak_batch.dat
    with open(out_dir / "kinerja_jarak_batch.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "batch_uji",
                "jarak_batch_dari_B7",
                "bulan_batch",
                "jarak_bulan",
                "jumlah_sampel",
                "macro_f1",
                "balanced_acc",
                "accuracy",
            ],
        )
        w.writeheader()
        w.writerows(res1["jarak_rows"])

    drift_dat = root_dir / "dok/dat/kinerja_jarak_batch.dat"
    drift_dat.parent.mkdir(parents=True, exist_ok=True)
    with open(drift_dat, "w", encoding="utf-8") as f:
        f.write("# jarak_batch macro_f1 balanced_acc accuracy\n")
        for r in res1["jarak_rows"]:
            f.write(f"{r['jarak_batch_dari_B7']} {r['macro_f1']:.6f} {r['balanced_acc']:.6f} {r['accuracy']:.6f}\n")

    # 3. hasil/matriks_kerancuan.csv
    with open(out_dir / "matriks_kerancuan.csv", "w", newline="", encoding="utf-8") as f:
        cw = csv.writer(f)
        for row in res1["m_uji_f32"]["confusion_matrix"]:
            cw.writerow(row)

    # 4. hasil/model_P2.json
    model_bundle = {
        "dataset": "D2",
        "tugas": "P2",
        "seed": seed,
        "best_reg_l2": res1["best_reg_l2"],
        "num_features": 128,
        "num_classes": 6,
        "class_labels": D2_CLASS_LABELS,
        "scaler_mean": res1["scaler_mean"].tolist(),
        "scaler_std": res1["scaler_std"].tolist(),
        "weights": res1["W_fin"].tolist(),
        "bias": res1["b_fin"].tolist(),
    }
    (out_dir / "model_P2.json").write_text(json.dumps(model_bundle, indent=2), encoding="utf-8")

    # 5. hasil/metrik_P2.json & hasil/dampak_kuantisasi.json
    f1_folds = [r["macro_f1"] for r in res1["lipatan_rows"]]
    ba_folds = [r["balanced_acc"] for r in res1["lipatan_rows"]]
    base_folds = [r["f1_garis_dasar"] for r in res1["lipatan_rows"]]
    metrik_out = {
        "dataset": "D2",
        "tugas": "P2",
        "protokol": "leave-one-batch-out-maju-nested-cv",
        "seed": seed,
        "best_reg_l2": res1["best_reg_l2"],
        "ringkasan_cv_luar": {
            "macro_f1_rerata": round(float(np.mean(f1_folds)), 6),
            "macro_f1_sd": round(float(np.std(f1_folds, ddof=1)), 6),
            "balanced_acc_rerata": round(float(np.mean(ba_folds)), 6),
            "balanced_acc_sd": round(float(np.std(ba_folds, ddof=1)), 6),
            "garis_dasar_f1_rerata": round(float(np.mean(base_folds)), 6),
            "garis_dasar_f1_sd": round(float(np.std(base_folds, ddof=1)), 6),
        },
        "lipatan_cv": res1["lipatan_rows"],
        "uji_akhir_B8_B10": res1["m_uji_f32"],
        "garis_dasar_B8_B10": {
            "reg_l2": 1.0,
            "macro_f1": round(res1["m_base_uji"]["macro_f1"], 6),
            "balanced_accuracy": round(res1["m_base_uji"]["balanced_accuracy"], 6),
            "accuracy": round(res1["m_base_uji"]["accuracy"], 6),
        },
        "uji_per_batch": res1["per_batch_uji"],
        "dampak_kuantisasi": res1["kuantisasi"],
    }
    (out_dir / "metrik_P2.json").write_text(json.dumps(metrik_out, indent=2), encoding="utf-8")
    (out_dir / "dampak_kuantisasi.json").write_text(json.dumps(res1["kuantisasi"], indent=2), encoding="utf-8")

    simpan_lingkungan(out_dir / "lingkungan.txt")
    print(
        f"[SELESAI P2/D2] best_reg={res1['best_reg_l2']} | "
        f"Uji B8..B10 f32 Macro-F1={res1['m_uji_f32']['macro_f1']:.4f}, BalAcc={res1['m_uji_f32']['balanced_accuracy']:.4f} | "
        f"int8 Macro-F1={res1['m_uji_i8']['macro_f1']:.4f}, max_diff={res1['kuantisasi']['simulasi_int8']['selisih_keluaran_maks']:.6f} | "
        f"T-VAL-04={t_val_04['status']}"
    )


def main():
    p = argparse.ArgumentParser(description="Pelatihan model Kelas 5A bebas kebocoran (Nested CV)")
    p.add_argument("--dataset", choices=["D1", "D2", "D3"], default="D2")
    p.add_argument("--data-dir", default="data/raw/D2")
    p.add_argument("--out-dir", default="hasil")
    p.add_argument("--seed", type=int, default=20262027)
    p.add_argument("--hanya-manifes", action="store_true", help="Bekukan manifes uji saja sebelum penyetelan (T-VAL-02)")
    args = p.parse_args()

    root_dir = Path(__file__).resolve().parent.parent
    if args.dataset == "D2":
        jalankan_p2_d2(Path(args.data_dir), Path(args.out_dir), root_dir, args.seed, args.hanya_manifes)
    else:
        print(f"Gunakan --dataset D2 untuk tugas resmi P2.")


if __name__ == "__main__":
    main()
