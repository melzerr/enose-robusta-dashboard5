#!/usr/bin/env python3
"""
tools/ekspor_bobot.py — Kuantisasi Int8 Simetris & Pembangkit Otomatis esp32/src/model_iot5.rs
Memenuhi Bagian 7.3, Listing 7.1, Gerbang Mutu G3, & T-MOD-03 (tanpa penyalinan manual!).
"""

import argparse
import hashlib
import json
from pathlib import Path
import numpy as np


def ekspor_bobot_rust(model_json: Path, out_rs: Path, max_bobot_byte: int = 16384) -> dict:
    raw_bytes = model_json.read_bytes()
    sha_model = hashlib.sha256(raw_bytes).hexdigest()
    m = json.loads(raw_bytes.decode("utf-8"))

    W = np.asarray(m["weights"], dtype=np.float64)  # [num_classes, num_features]
    b = np.asarray(m["bias"], dtype=np.float64)
    means = np.asarray(m["scaler_mean"], dtype=np.float32)
    stds = np.asarray(m["scaler_std"], dtype=np.float32)
    labels = m["class_labels"]

    num_classes, num_features = W.shape
    max_abs = float(np.max(np.abs(W))) if W.size else 1.0
    bobot_skala = max_abs / 127.0 if max_abs > 0 else 1.0
    W_q = np.clip(np.round(W / bobot_skala), -127, 127).astype(np.int8)

    ukuran_bobot_byte = int(W_q.size)
    if ukuran_bobot_byte > max_bobot_byte:
        raise ValueError(
            f"[GERBANG G3 GAGAL] Ukuran bobot int8 ({ukuran_bobot_byte} B) melebihi anggaran ({max_bobot_byte} B)!"
        )

    w_rows = []
    for c in range(num_classes):
        vals = ", ".join(str(int(v)) for v in W_q[c])
        w_rows.append(f"    [{vals}], // kelas {c}: {labels[c]}")

    rust_src = f"""// DIBANGKITKAN OTOMATIS OLEH tools/ekspor_bobot.py -- JANGAN DIEDIT MANUAL.
// sumber_model : {model_json.as_posix()}
// sha256_model : {sha_model}
// seed         : {m.get('seed', 20262027)}
// skema        : int8 simetris, satu skala per lapis
// ukuran_bobot : {ukuran_bobot_byte} byte (anggaran <= {max_bobot_byte} byte)

pub const MODEL_SHA256: &str = "{sha_model}";
pub const JUMLAH_FITUR: usize = {num_features};
pub const JUMLAH_KELAS: usize = {num_classes};

pub const LABEL_KELAS: [&str; JUMLAH_KELAS] = [
    {", ".join(f'"{lbl}"' for lbl in labels)}
];

// Parameter penskalaan dihitung HANYA dari lipatan latih (T-VAL-03).
pub const FITUR_RERATA: [f32; JUMLAH_FITUR] = [
    {", ".join(f"{float(v):.6}f32" for v in means)}
];
pub const FITUR_SKALA: [f32; JUMLAH_FITUR] = [
    {", ".join(f"{float(v):.6}f32" for v in stds)}
];

// Bobot terkuantisasi int8 beserta skala dekuantisasinya.
pub const BOBOT_Q: [[i8; JUMLAH_FITUR]; JUMLAH_KELAS] = [
{chr(10).join(w_rows)}
];
pub const BOBOT_SKALA: f32 = {bobot_skala:.10e}f32;
pub const BIAS: [f32; JUMLAH_KELAS] = [
    {", ".join(f"{float(v):.8}f32" for v in b)}
];
"""
    out_rs.parent.mkdir(parents=True, exist_ok=True)
    out_rs.write_text(rust_src, encoding="utf-8")
    out_sha = hashlib.sha256(rust_src.encode("utf-8")).hexdigest()
    Path(str(out_rs) + ".sha256").write_text(f"{out_sha}  {out_rs.name}\n", encoding="utf-8")
    print(f"Berhasil ekspor {out_rs} ({ukuran_bobot_byte} byte int8, SHA-256: {out_sha[:16]}...)")
    return {"ukuran_bobot_byte": ukuran_bobot_byte, "sha256_rs": out_sha, "bobot_skala": bobot_skala}


def main():
    p = argparse.ArgumentParser(description="Ekspor bobot model Python ke Rust const int8")
    p.add_argument("--model", default="hasil/model_P2.json")
    p.add_argument("--out", default="esp32/src/model_iot5.rs")
    p.add_argument("--max-bytes", type=int, default=16384)
    args = p.parse_args()
    ekspor_bobot_rust(Path(args.model), Path(args.out), args.max_bytes)


if __name__ == "__main__":
    main()
