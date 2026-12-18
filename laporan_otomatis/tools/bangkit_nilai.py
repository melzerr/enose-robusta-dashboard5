#!/usr/bin/env python3
"""
laporan_otomatis/tools/bangkit_nilai.py — Tahap 5 Gambar 12.1 & Pencegahan Penyuntikan LaTeX (T-SEC-01)
Membangkitkan nilai.tex berisi definisi \\newcommand per angka dari hasil/stat.json.
"""

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


LATEX_ESCAPE_MAP = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}


def escape_latex(val) -> str:
    s = str(val)
    return "".join(LATEX_ESCAPE_MAP.get(ch, ch) for ch in s)


def main():
    p = argparse.ArgumentParser(description="Bangkitkan nilai.tex aman dari hasil/stat.json")
    p.add_argument("--stat", default="laporan_otomatis/hasil/stat.json")
    p.add_argument("--keluar", default="laporan_otomatis/nilai.tex")
    args = p.parse_args()

    stat_path = Path(args.stat)
    raw = stat_path.read_bytes()
    sha_stat = hashlib.sha256(raw).hexdigest()
    st = json.loads(raw.decode("utf-8"))
    waktu_bangkit = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    k6 = st.get("kelompok_6_pembandingan_antarperangkat", {})
    pasang = k6.get("hasil_pasangan", [])
    if pasang:
        p0 = pasang[0]
        uji_ringkas = (
            f"p={p0['nilai_p']:.4f} (Bonferroni p={p0['nilai_p_bonferroni']:.4f}), "
            f"r={p0['ukuran_efek_rank_biserial']:.3f} "
            f"(CI95: [{p0['ci95_ukuran_efek'][0]:.3f}, {p0['ci95_ukuran_efek'][1]:.3f}])"
        )
    else:
        uji_ringkas = k6.get("status", "Belum dijalankan")

    lines = [
        "% DIBANGKITKAN OTOMATIS OLEH laporan_otomatis/tools/bangkit_nilai.py -- JANGAN DIEDIT MANUAL.",
        f"% sumber : {stat_path.as_posix()}",
        f"% sha256 : {sha_stat}",
        f"\\newcommand{{\\periodeAwal}}{{{escape_latex(st['periode_awal'])}}}",
        f"\\newcommand{{\\periodeAkhir}}{{{escape_latex(st['periode_akhir'])}}}",
        f"\\newcommand{{\\waktuBangkit}}{{{escape_latex(waktu_bangkit)}}}",
        f"\\newcommand{{\\versiPembangkit}}{{{escape_latex(st['versi_pembangkit'])}}}",
        f"\\newcommand{{\\jumlahPerangkat}}{{{int(st['jumlah_perangkat'])}}}",
        f"\\newcommand{{\\barisDipakai}}{{{int(st['baris_dipakai'])}}}",
        f"\\newcommand{{\\barisDikecualikan}}{{{int(st['baris_dikecualikan'])}}}",
        f"\\newcommand{{\\hashStat}}{{{escape_latex(sha_stat)}}}",
        f"\\newcommand{{\\pesanDiterima}}{{{int(st['pesan_diterima'])}}}",
        f"\\newcommand{{\\pesanDitolak}}{{{int(st['pesan_ditolak'])}}}",
        f"\\newcommand{{\\pesanDuplikat}}{{{int(st['pesan_duplikat'])}}}",
        f"\\newcommand{{\\lajuPenolakan}}{{{float(st['laju_penolakan_persen']):.2f}}}",
        f"\\newcommand{{\\latensiMedian}}{{{float(st['latensi_median_ms']):.3f}}}",
        f"\\newcommand{{\\latensiPsembilanlima}}{{{float(st['latensi_p95_ms']):.3f}}}",
        f"\\newcommand{{\\latensiMaks}}{{{float(st['latensi_maks_ms']):.3f}}}",
        f"\\newcommand{{\\kampanyeOtaBerhasil}}{{{int(st['kampanye_ota_berhasil'])}}}",
        f"\\newcommand{{\\kampanyeOtaRollback}}{{{int(st['kampanye_ota_rollback'])}}}",
        f"\\newcommand{{\\kampanyeOtaGagal}}{{{int(st.get('kampanye_ota_gagal', 0))}}}",
        f"\\newcommand{{\\jumlahPembandingan}}{{{int(k6.get('jumlah_pembandingan', 0))}}}",
        f"\\newcommand{{\\ringkasanUjiAntar}}{{{escape_latex(uji_ringkas)}}}",
    ]
    out_path = Path(args.keluar)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Berhasil membangkitkan {out_path} (SHA-256 stat.json: {sha_stat[:16]}...)")


if __name__ == "__main__":
    main()
