#!/usr/bin/env python3
"""
src/evaluasi.py — Evaluasi Lengkap Kelas 5A (Listing 15.1):
  1. Kinerja sebagai fungsi jarak batch & jarak bulan pada D2 (Bagian 6.2.2, Tabel 4.3 & 5.1)
  2. Tabel dampak kuantisasi Python f32 vs Simulasi int8 (Tabel 7.2)
  3. Verifikasi reprodusibilitas dua kali jalan dengan seed sama (T-VAL-04)
  4. Pembangkitan berkas .dat siap gnuplot untuk dok/dat/
"""

import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np

from latih import fit_logistic_l2, hitung_metrik_klasifikasi, predict_linear
from muat import muat_d2_libsvm
from praproses import FoldStandardScaler

# Tabel 4.3 Panduan: pemetaan batch D2 ke bulan pengambilan
D2_BATCH_BULAN = {
    1: "1-2",
    2: "3,4,8,9,10",
    3: "11-13",
    4: "14-15",
    5: "16",
    6: "17-20",
    7: "21",
    8: "22-23",
    9: "24,30",
    10: "36",
}
D2_JARAK_BULAN_DARI_B7 = {
    8: "1-2 bulan (B7 bln 21 -> B8 bln 22-23)",
    9: "3-9 bulan (B7 bln 21 -> B9 bln 24,30)",
    10: "15 bulan (B7 bln 21 -> B10 bln 36)",
}


def evaluasi_kuantisasi_int8(X_te: np.ndarray, y_te: np.ndarray, model_bundle: dict) -> dict:
    W = np.asarray(model_bundle["weights"], dtype=np.float64)
    b = np.asarray(model_bundle["bias"], dtype=np.float64)
    means = np.asarray(model_bundle["scaler_mean"], dtype=np.float32)
    stds = np.asarray(model_bundle["scaler_std"], dtype=np.float32)
    num_classes = int(model_bundle["num_classes"])

    scale = float(np.max(np.abs(W))) / 127.0 if W.size else 1.0
    W_q = np.clip(np.round(W / scale), -127, 127).astype(np.int8)

    X_n = (X_te.astype(np.float32) - means) / stds
    logits_f32 = X_n @ W.astype(np.float32).T + b.astype(np.float32)
    logits_q = (X_n @ W_q.astype(np.float32).T) * np.float32(scale) + b.astype(np.float32)

    def _softmax(z):
        zs = z - np.max(z, axis=1, keepdims=True)
        e = np.exp(zs)
        return e / np.sum(e, axis=1, keepdims=True)

    p_f32 = _softmax(logits_f32)
    p_q = _softmax(logits_q)

    pred_f32 = np.argmax(p_f32, axis=1)
    pred_q = np.argmax(p_q, axis=1)

    m_f32 = hitung_metrik_klasifikasi(y_te, pred_f32, num_classes)
    m_q = hitung_metrik_klasifikasi(y_te, pred_q, num_classes)

    max_diff = float(np.max(np.abs(p_f32 - p_q)))
    mean_diff = float(np.mean(np.abs(p_f32 - p_q)))
    beda_label = int(np.sum(pred_f32 != pred_q))

    return {
        "python_f32": {
            "macro_f1": round(m_f32["macro_f1"], 6),
            "balanced_accuracy": round(m_f32["balanced_accuracy"], 6),
            "accuracy": round(m_f32["accuracy"], 6),
            "ukuran_bobot_byte": int(W.size * 4),
        },
        "simulasi_int8": {
            "macro_f1": round(m_q["macro_f1"], 6),
            "balanced_accuracy": round(m_q["balanced_accuracy"], 6),
            "accuracy": round(m_q["accuracy"], 6),
            "ukuran_bobot_byte": int(W_q.size),
            "selisih_keluaran_maks": round(max_diff, 6),
            "selisih_keluaran_rerata": round(mean_diff, 6),
            "jumlah_beda_label_uji": beda_label,
            "total_uji": int(len(y_te)),
        },
    }


def verifikasi_reprodusibilitas_tval04(X_tr, y_tr, X_te, y_te, reg_l2: float, seed: int) -> dict:
    """T-VAL-04: Jalankan pelatihan dua kali dengan seed sama dan buktikan hasil identik."""
    sc = FoldStandardScaler().fit_train(X_tr)
    Xtr_s = sc.transform(X_tr)
    Xte_s = sc.transform(X_te)

    W1, b1 = fit_logistic_l2(Xtr_s, y_tr, 6, reg_l2=reg_l2, seed=seed)
    W2, b2 = fit_logistic_l2(Xtr_s, y_tr, 6, reg_l2=reg_l2, seed=seed)

    p1, _ = predict_linear(Xte_s, W1, b1)
    p2, _ = predict_linear(Xte_s, W2, b2)
    m1 = hitung_metrik_klasifikasi(y_te, p1, 6)
    m2 = hitung_metrik_klasifikasi(y_te, p2, 6)

    identik = bool(np.array_equal(W1, W2) and np.array_equal(b1, b2) and m1 == m2)
    h1 = hashlib.sha256(W1.tobytes() + b1.tobytes()).hexdigest()
    h2 = hashlib.sha256(W2.tobytes() + b2.tobytes()).hexdigest()
    return {
        "kode": "T-VAL-04",
        "seed": seed,
        "identik": identik,
        "sha256_jalan_1": h1,
        "sha256_jalan_2": h2,
        "macro_f1_jalan_1": round(m1["macro_f1"], 6),
        "macro_f1_jalan_2": round(m2["macro_f1"], 6),
    }


def main():
    p = argparse.ArgumentParser(description="Evaluasi D2 jarak batch, dampak kuantisasi, & T-VAL-04")
    p.add_argument("--data-dir", default="data/raw/D2")
    p.add_argument("--hasil-dir", default="hasil")
    p.add_argument("--dok-dir", default="dok")
    args = p.parse_args()

    hasil_dir = Path(args.hasil_dir)
    dok_dir = Path(args.dok_dir)
    model_bundle = json.loads((hasil_dir / "model_P2.json").read_text(encoding="utf-8"))
    metrik = json.loads((hasil_dir / "metrik_P2.json").read_text(encoding="utf-8"))

    X, y, batches, _, _ = muat_d2_libsvm(Path(args.data_dir))
    mask_tr = np.isin(batches, [1, 2, 3, 4, 5, 6, 7])
    mask_te = np.isin(batches, [8, 9, 10])

    # 1. Kinerja terhadap jarak batch & jarak bulan (Bagian 6.2.2)
    jarak_rows = []
    for bu in [8, 9, 10]:
        mb = metrik["uji_per_batch"][f"B{bu}"]
        jarak_rows.append({
            "batch_uji": f"B{bu}",
            "jarak_batch_dari_B7": bu - 7,
            "bulan_batch": D2_BATCH_BULAN[bu],
            "jarak_bulan": D2_JARAK_BULAN_DARI_B7[bu],
            "jumlah_sampel": int(np.sum(batches == bu)),
            "macro_f1": round(mb["macro_f1"], 6),
            "balanced_acc": round(mb["balanced_accuracy"], 6),
            "accuracy": round(mb["accuracy"], 6),
        })

    with open(hasil_dir / "kinerja_jarak_batch.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(jarak_rows[0].keys()))
        w.writeheader()
        w.writerows(jarak_rows)

    # Salin ke dok/dat/ untuk gnuplot (Listing 15.1)
    (dok_dir / "dat").mkdir(parents=True, exist_ok=True)
    with open(dok_dir / "dat" / "kinerja_jarak_batch.dat", "w", encoding="utf-8") as f:
        f.write("# jarak_batch macro_f1 balanced_acc accuracy\n")
        for r in jarak_rows:
            f.write(f"{r['jarak_batch_dari_B7']} {r['macro_f1']:.6f} {r['balanced_acc']:.6f} {r['accuracy']:.6f}\n")

    # Salin skor_per_lipatan.csv -> dok/dat/skor_per_lipatan.dat
    lipatan_rows = list(csv.DictReader(open(hasil_dir / "skor_per_lipatan.csv", encoding="utf-8")))
    with open(dok_dir / "dat" / "skor_per_lipatan.dat", "w", encoding="utf-8") as f:
        f.write("# lipatan macro_f1 balanced_acc f1_garis_dasar\n")
        for r in lipatan_rows:
            f.write(
                f"{r['lipatan']} {float(r['macro_f1']):.6f} "
                f"{float(r['balanced_acc']):.6f} {float(r['f1_garis_dasar']):.6f}\n"
            )

    # 2. Tabel 7.2 Dampak Kuantisasi (Python f32 vs Simulasi int8)
    kuant = evaluasi_kuantisasi_int8(X[mask_te], y[mask_te], model_bundle)
    (hasil_dir / "dampak_kuantisasi.json").write_text(json.dumps(kuant, indent=2), encoding="utf-8")

    # 3. Verifikasi T-VAL-04 (dua jalan seed identik)
    repro = verifikasi_reprodusibilitas_tval04(
        X[mask_tr], y[mask_tr], X[mask_te], y[mask_te],
        reg_l2=float(model_bundle["best_reg_l2"]),
        seed=int(model_bundle["seed"]),
    )
    (hasil_dir / "verifikasi_T-VAL-04.json").write_text(json.dumps(repro, indent=2), encoding="utf-8")

    assert repro["identik"], "T-VAL-04 GAGAL: hasil dua jalan tidak identik!"
    print(f"[LULUS] T-VAL-04 identik (SHA-256={repro['sha256_jalan_1'][:16]}...)")
    print(f"[OK] Kinerja jarak batch: " + ", ".join(f"{r['batch_uji']}(+{r['jarak_batch_dari_B7']}) F1={r['macro_f1']:.4f}" for r in jarak_rows))
    print(f"[OK] Kuantisasi int8: F1 f32={kuant['python_f32']['macro_f1']:.4f} vs int8={kuant['simulasi_int8']['macro_f1']:.4f} | ukuran={kuant['simulasi_int8']['ukuran_bobot_byte']} B | max_diff={kuant['simulasi_int8']['selisih_keluaran_maks']:.6f}")


if __name__ == "__main__":
    main()
