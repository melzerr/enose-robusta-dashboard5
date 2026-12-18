#!/usr/bin/env python3
"""
tools/buat_vektor_acuan.py — Membangkitkan >= 100 Vektor Uji Acuan (Bagian 7.4, Listing 7.2, T-INF-01 & T-INF-02)
- Menyertakan kasus batas: nilai ekstrem terbesar, terkecil, dan sampel kelas paling jarang dari sisi uji (B8..B10)
- Menulis hasil/vektor_acuan.csv
- Membangkitkan otomatis esp32/src/vektor_acuan_iot5.rs agar papan ESP32-S3 nyata dapat menjalankan uji 100 vektor & >=1000 iterasi!
"""

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path
import numpy as np

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from muat import muat_d2_libsvm


def softmax_1d(logits: np.ndarray) -> np.ndarray:
    z = logits - np.max(logits)
    e = np.exp(z)
    return e / np.sum(e)


def main():
    p = argparse.ArgumentParser(description="Bangkitkan >= 100 vektor uji acuan CSV + Rust const (Bagian 7.4)")
    p.add_argument("--model", default="hasil/model_P2.json")
    p.add_argument("--data-dir", default="data/raw/D2")
    p.add_argument("--count", type=int, default=100)
    p.add_argument("--out-csv", default="hasil/vektor_acuan.csv")
    p.add_argument("--out-rs", default="esp32/src/vektor_acuan_iot5.rs")
    args = p.parse_args()

    m = json.loads(Path(args.model).read_text(encoding="utf-8"))
    X, y, batches, _, _ = muat_d2_libsvm(Path(args.data_dir))
    mask_uji = np.isin(batches, [8, 9, 10])
    X_uji, y_uji, b_uji = X[mask_uji], y[mask_uji], batches[mask_uji]

    # Kasus batas wajib (Bagian 7.4 & T-INF-02): nilai terbesar, terkecil, dan kelas paling jarang
    chosen = set()
    chosen.add(int(np.argmax(np.max(X_uji, axis=1))))
    chosen.add(int(np.argmin(np.min(X_uji, axis=1))))
    counts = Counter(y_uji.tolist())
    rarest_cls = min(counts, key=counts.get)
    for idx in np.where(y_uji == rarest_cls)[0][:12]:
        chosen.add(int(idx))

    step = max(1, len(X_uji) // max(1, args.count - len(chosen)))
    for idx in range(0, len(X_uji), step):
        if len(chosen) >= args.count:
            break
        chosen.add(int(idx))
    for idx in range(len(X_uji)):
        if len(chosen) >= args.count:
            break
        chosen.add(int(idx))

    chosen_list = sorted(chosen)[: args.count]
    means = np.asarray(m["scaler_mean"], dtype=np.float64)
    stds = np.asarray(m["scaler_std"], dtype=np.float64)
    W = np.asarray(m["weights"], dtype=np.float64)
    b = np.asarray(m["bias"], dtype=np.float64)

    out_csv = Path(args.out_csv)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    records = []
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["idx_uji", "label_asli", "pred_python", "skor_maks_python"] + [f"f{i}" for i in range(X_uji.shape[1])])
        for idx in chosen_list:
            x_norm = (X_uji[idx] - means) / stds
            probs = softmax_1d(W @ x_norm + b)
            pred = int(np.argmax(probs))
            skor_maks = float(probs[pred])
            vec = X_uji[idx].astype(np.float32)
            records.append((idx, int(b_uji[idx]), int(y_uji[idx]), pred, skor_maks, vec))
            w.writerow([idx, int(y_uji[idx]), pred, f"{skor_maks:.8f}"] + [f"{float(v):.6f}" for v in vec])

    csv_sha = hashlib.sha256(out_csv.read_bytes()).hexdigest()

    # Bangkitkan berkas Rust const untuk uji kesetaraan langsung di papan ESP32-S3 (Listing 7.2)
    out_rs = Path(args.out_rs)
    out_rs.parent.mkdir(parents=True, exist_ok=True)
    vec_lines = []
    meta_lines = []
    for idx_uji, batch_no, lbl_true, pred_py, skor_py, vec in records:
        vals = ", ".join(f"{float(v):.6}f32" for v in vec)
        vec_lines.append(f"    [{vals}],")
        meta_lines.append(f"    ({idx_uji}u32, {batch_no}u8, {lbl_true}u8, {pred_py}u8, {skor_py:.8}f32),")

    rs_code = f"""// DIBANGKITKAN OTOMATIS OLEH tools/buat_vektor_acuan.py -- JANGAN DIEDIT MANUAL.
// sumber_csv : {out_csv.as_posix()}
// sha256_csv : {csv_sha}
// jumlah     : {len(records)} vektor uji dari himpunan uji beku D2 (B8..B10)

use crate::model_iot5::JUMLAH_FITUR;

pub const JUMLAH_VEKTOR_ACUAN: usize = {len(records)};
pub const AMBANG_SELISIH_ACUAN: f32 = 0.02f32;

/// Metadata tiap vektor acuan: (idx_uji, batch, label_asli, pred_python, skor_maks_python)
pub static META_VEKTOR_ACUAN: [(u32, u8, u8, u8, f32); JUMLAH_VEKTOR_ACUAN] = [
{chr(10).join(meta_lines)}
];

/// 100 vektor masukan uji (disimpan di Flash RODATA, ~51 KB, tanpa memakan RAM)
pub static VEKTOR_UJI_ACUAN: [[f32; JUMLAH_FITUR]; JUMLAH_VEKTOR_ACUAN] = [
{chr(10).join(vec_lines)}
];
"""
    out_rs.write_text(rs_code, encoding="utf-8")
    print(
        f"Berhasil membangkitkan {len(records)} vektor acuan -> {out_csv} & {out_rs} "
        f"(kelas terjarang={rarest_cls}, csv_sha256={csv_sha[:16]}...)."
    )


if __name__ == "__main__":
    main()
