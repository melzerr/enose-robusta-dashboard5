#!/usr/bin/env python3
"""
src/muat.py — Pembacaan Himpunan Data UCI (D1, D2, D3), Verifikasi Hash SHA-256,
dan Pembangkitan Kartu Data (Milestone M1, Bagian 4.3 & 5.3.1).
"""

import argparse
import gzip
import hashlib
import os
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import numpy as np


UCI_METADATA = {
    "D1": {
        "nama": "Gas Sensor Array Under Flow Modulation",
        "tautan": "https://archive.ics.uci.edu/dataset/308/gas+sensor+array+under+flow+modulation",
        "doi": "10.24432/C5BG7G",
        "donatur": "A. Ziyatdinov, J. Fonollosa",
        "lisensi": "CC BY 4.0",
        "instans_laman": 58,
        "kelas_laman": 12,
        "pengelompokan": "batch harian (5 batch dalam 4 hari) -> GroupKFold",
    },
    "D2": {
        "nama": "Gas Sensor Array Drift Dataset at Different Concentrations",
        "tautan": "https://archive.ics.uci.edu/dataset/270/gas+sensor+array+drift+dataset",
        "doi": "10.24432/C5MK6M",
        "donatur": "A. Vergara",
        "lisensi": "CC BY 4.0",
        "instans_laman": 13910,
        "kelas_laman": 6,
        "pengelompokan": "batch bulanan (B1..B10, bulan ke-1 s.d. ke-36) -> Leave-One-Batch-Out arah maju",
    },
    "D3": {
        "nama": "Gas Sensor Array Under Dynamic Gas Mixtures",
        "tautan": "https://archive.ics.uci.edu/dataset/322/gas+sensor+array+under+dynamic+gas+mixtures",
        "doi": "10.24432/C5WP4C",
        "donatur": "J. Fonollosa",
        "lisensi": "CC BY 4.0",
        "instans_laman": 4178504,
        "kelas_laman": 2,
        "pengelompokan": "blok waktu kontinu per kampanye dengan jeda >= panjang jendela",
    },
}

D2_GAS_NAMES = {
    1: "etanol",
    2: "etilena",
    3: "amonia",
    4: "asetaldehida",
    5: "aseton",
    6: "toluena",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def tulis_checksums(data_dir: Path, output_path: Path) -> list[tuple[str, int, str]]:
    records = []
    for p in sorted(data_dir.rglob("*")):
        if p.is_file() and p.name != "checksums.sha256":
            digest = sha256_file(p)
            rel = p.relative_to(data_dir).as_posix()
            records.append((rel, p.stat().st_size, digest))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        for rel, _, digest in records:
            f.write(f"{digest}  {rel}\n")
    return records


def muat_d2_libsvm(data_dir: Path):
    """Membaca batch1.dat .. batch10.dat format libsvm: kelas;konsentrasi idx:val ..."""
    X_list, y_list, conc_list, batch_list = [], [], [], []
    baris_dibuang = 0
    total_baris_berkas = 0

    batch_files = sorted(
        data_dir.rglob("batch*.dat"),
        key=lambda p: int("".join(ch for ch in p.stem if ch.isdigit()) or 0),
    )
    if not batch_files:
        raise FileNotFoundError(
            f"Berkas batch1.dat..batch10.dat tidak ditemukan di {data_dir}. "
            f"Unduh langsung dari {UCI_METADATA['D2']['tautan']}"
        )

    for bf in batch_files:
        b_num = int("".join(ch for ch in bf.stem if ch.isdigit()) or 0)
        with open(bf, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                s = line.strip()
                if not s:
                    continue
                total_baris_berkas += 1
                parts = s.split()
                if len(parts) < 2:
                    baris_dibuang += 1
                    continue
                head = parts[0]
                if ";" in head:
                    cls_str, conc_str = head.split(";", 1)
                    conc = float(conc_str)
                else:
                    cls_str, conc = head, float("nan")
                try:
                    cls_id = int(float(cls_str))
                    vec = np.zeros(128, dtype=np.float64)
                    for tok in parts[1:]:
                        idx_s, val_s = tok.split(":", 1)
                        idx = int(idx_s) - 1
                        if 0 <= idx < 128:
                            vec[idx] = float(val_s)
                    if not np.all(np.isfinite(vec)):
                        baris_dibuang += 1
                        continue
                    X_list.append(vec)
                    y_list.append(cls_id - 1)  # 0..5
                    conc_list.append(conc)
                    batch_list.append(b_num)
                except ValueError:
                    baris_dibuang += 1

    return (
        np.asarray(X_list, dtype=np.float64),
        np.asarray(y_list, dtype=np.int64),
        np.asarray(batch_list, dtype=np.int64),
        np.asarray(conc_list, dtype=np.float64),
        {"total_baris_berkas": total_baris_berkas, "baris_dibuang": baris_dibuang},
    )


def muat_d1_features(data_dir: Path):
    """Membaca features.csv (atau features.csv.gz) dari D1 Flow Modulation."""
    cand = list(data_dir.rglob("features.csv*"))
    if not cand:
        raise FileNotFoundError(
            f"features.csv tidak ditemukan di {data_dir}. Unduh dari {UCI_METADATA['D1']['tautan']}"
        )
    path = cand[0]
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8", errors="replace") as f:
        lines = [ln.strip() for ln in f if ln.strip()]
    header = [h.strip() for h in lines[0].split(",")]
    rows = [ln.split(",") for ln in lines[1:]]
    # Deteksi kolom batch dan kelas/gas secara fleksibel
    h_low = [h.lower() for h in header]
    batch_col = next((i for i, h in enumerate(h_low) if "batch" in h), None)
    label_col = next((i for i, h in enumerate(h_low) if h in ("gas", "class", "label", "target")), len(header) - 1)
    feat_cols = [i for i in range(len(header)) if i not in (batch_col, label_col)]

    X_list, y_raw, batches = [], [], []
    dibuang = 0
    for r in rows:
        if len(r) < len(header):
            dibuang += 1
            continue
        try:
            vec = [float(r[i]) for i in feat_cols]
            if not np.all(np.isfinite(vec)):
                dibuang += 1
                continue
            X_list.append(vec)
            y_raw.append(r[label_col].strip())
            batches.append(int(float(r[batch_col])) if batch_col is not None else 1)
        except ValueError:
            dibuang += 1

    kelas_unik = sorted(set(y_raw))
    y_map = {k: i for i, k in enumerate(kelas_unik)}
    y = np.array([y_map[k] for k in y_raw], dtype=np.int64)
    return (
        np.asarray(X_list, dtype=np.float64),
        y,
        np.asarray(batches, dtype=np.int64),
        kelas_unik,
        {"total_baris_berkas": len(rows), "baris_dibuang": dibuang},
    )


def muat_d3_chunked(data_dir: Path, window_len: int = 500, chunk_rows: int = 100000):
    """Membaca D3 secara bertahap (chunked), konversi kOhm = 40000/S_i, lalu ekstrak fitur jendela."""
    txt_files = sorted(data_dir.rglob("ethylene_*.txt"))
    if not txt_files:
        raise FileNotFoundError(
            f"ethylene_CO.txt / ethylene_methane.txt tidak ditemukan di {data_dir}. "
            f"Unduh dari {UCI_METADATA['D3']['tautan']}"
        )
    path = txt_files[0]
    X_win, y_win, t_win = [], [], []
    buf = []
    dibaca = 0
    dibuang = 0

    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            s = line.strip()
            if not s or s.startswith("#") or s[0].isalpha():
                continue
            parts = s.split()
            if len(parts) < 19:
                dibuang += 1
                continue
            try:
                vals = [float(x) for x in parts[:19]]
                if any(v <= 0.0 for v in vals[3:19]):
                    dibuang += 1
                    continue
                dibaca += 1
                buf.append(vals)
                if len(buf) >= window_len:
                    arr = np.asarray(buf, dtype=np.float64)
                    # Konversi resmi laman UCI: kOhm = 40000 / S_i
                    res_kohm = 40000.0 / arr[:, 3:19]
                    feats = np.concatenate([res_kohm.mean(axis=0), res_kohm.std(axis=0), res_kohm[-1] - res_kohm[0]])
                    X_win.append(feats)
                    y_win.append(arr[-1, 1:3])  # [gas_pendamping_ppm, etilena_ppm]
                    t_win.append(arr[-1, 0])
                    buf.clear()
            except ValueError:
                dibuang += 1

    return (
        np.asarray(X_win, dtype=np.float64),
        np.asarray(y_win, dtype=np.float64),
        np.asarray(t_win, dtype=np.float64),
        {"berkas": path.name, "baris_dibaca": dibaca, "baris_dibuang": dibuang},
    )


def buat_kartu_data(dataset: str, data_dir: Path, out_md: Path, checksum_path: Path):
    meta = UCI_METADATA[dataset]
    records = tulis_checksums(data_dir, checksum_path)
    tgl = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    if dataset == "D2":
        X, y, batches, _, info = muat_d2_libsvm(data_dir)
        dist = Counter(int(v) + 1 for v in y)
        dist_lines = [f"- Kelas {k} ({D2_GAS_NAMES.get(k, k)}): {v} sampel" for k, v in sorted(dist.items())]
        terbaca = len(X)
        kolom_desc = "128 fitur (16 sensor x 8 fitur format libsvm), target kelas (1..6) + konsentrasi (ppmv), pengelompokan batch B1..B10"
    elif dataset == "D1":
        X, y, batches, kelas_unik, info = muat_d1_features(data_dir)
        dist = Counter(kelas_unik[int(v)] for v in y)
        dist_lines = [f"- {k}: {v} seri waktu" for k, v in sorted(dist.items())]
        terbaca = len(X)
        kolom_desc = f"{X.shape[1]} atribut fitur, target 12 kelas, pengelompokan batch harian"
    else:
        X, y, _, info = muat_d3_chunked(data_dir)
        dist_lines = [f"- Jumlah jendela diekstrak: {len(X)} (berkas: {info['berkas']})"]
        terbaca = info["baris_dibaca"]
        kolom_desc = "19 kolom: waktu (detik), konsentrasi gas pendamping (ppm), konsentrasi etilena (ppm), 16 sensor (konversi kOhm = 40000/Si)"

    selisih = terbaca - meta["instans_laman"]
    selisih_str = (
        f"Cocok tepat ({terbaca} == {meta['instans_laman']})."
        if selisih == 0
        else f"Terdapat selisih {selisih:+d} baris dibanding metadata laman UCI ({meta['instans_laman']}); dibuang={info.get('baris_dibuang', 0)}."
    )

    berkas_md = "\n".join([f"| `{r}` | {sz:,} | `{h}` |" for r, sz, h in records])
    md = f"""# Kartu Data {dataset} — {meta['nama']}

- **K1. Identitas & Lisensi:** {meta['nama']} | Tautan: {meta['tautan']} | DOI: `{meta['doi']}` | Donatur: {meta['donatur']} | Lisensi: {meta['lisensi']} | Tanggal pemeriksaan: {tgl}
- **K2. Daftar Berkas & SHA-256 (`data/checksums.sha256`):**

| Berkas | Ukuran (byte) | SHA-256 |
| :--- | ---: | :--- |
{berkas_md}

- **K3. Jumlah Baris/Seri Waktu Hasil Hitungan Sendiri:** `{terbaca:,}` baris terbaca (baris dibuang: `{info.get('baris_dibuang', 0)}`).
- **K4. Kolom, Satuan, & Peran:** {kolom_desc}.
- **K5. Distribusi Kelas / Target:**
{chr(10).join(dist_lines)}
- **K6. Nilai Hilang & Baris Dibuang:** `{info.get('baris_dibuang', 0)}` baris dibuang karena format tidak lengkap atau nilai non-finit/non-positif.
- **K7. Variabel Pengelompokan:** {meta['pengelompokan']}.
- **K8. Pemeriksaan Selisih terhadap Metadata Laman UCI:** {selisih_str}
"""
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text(md, encoding="utf-8")
    print(f"Kartu data berhasil ditulis: {out_md} (checksum: {checksum_path})")


def main():
    p = argparse.ArgumentParser(description="Verifikasi SHA-256 dan buat Kartu Data UCI (M1)")
    p.add_argument("--dataset", choices=["D1", "D2", "D3"], required=True)
    p.add_argument("--data-dir", required=True)
    p.add_argument("--out-md", default=None)
    p.add_argument("--checksums", default="data/checksums.sha256")
    args = p.parse_args()
    out_md = Path(args.out_md or f"data/kartu_data_{args.dataset}.md")
    buat_kartu_data(args.dataset, Path(args.data_dir), out_md, Path(args.checksums))


if __name__ == "__main__":
    main()
