#!/usr/bin/env python3
"""
laporan_otomatis/tools/bangkit_nilai.py — Tahap 5 Gambar 12.1 & Pencegahan Penyuntikan LaTeX (T-SEC-01)
Membangkitkan nilai.tex berisi definisi \\newcommand per angka & baris tabel lengkap Tabel 12.1 dari hasil/stat.json.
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

    k1 = st.get("kelompok_1_kesehatan_penerimaan", {})
    k2 = st.get("kelompok_2_ketersediaan_perangkat", {})
    k3 = st.get("kelompok_3_sebaran_hasil_inferensi", {})
    k5 = st.get("kelompok_5_kampanye_ota", {})
    k6 = st.get("kelompok_6_pembandingan_antarperangkat", {})

    # Kelompok 1: Alasan penolakan
    alasan_map = k1.get("alasan_penolakan", {})
    tot_tolak = max(1, int(st.get("pesan_ditolak", 0)))
    rows_alasan = []
    for k, cnt in sorted(alasan_map.items()):
        pct = 100.0 * int(cnt) / tot_tolak
        rows_alasan.append(f"\\texttt{{{escape_latex(k)}}} & {int(cnt)} & {pct:.1f}\\% \\\\")
    if not rows_alasan:
        rows_alasan.append("Tidak ada penolakan & 0 & 0.0\\% \\\\")

    # Kelompok 1: Per perangkat
    per_dev = k1.get("per_perangkat", {})
    rows_dev_k1 = []
    for dev, info in sorted(per_dev.items()):
        acc = int(info.get("diterima", 0))
        rej = int(info.get("ditolak", 0))
        dup = int(info.get("duplikat", 0))
        tot = acc + rej + dup
        rate = (100.0 * rej / tot) if tot > 0 else 0.0
        rows_dev_k1.append(
            f"\\texttt{{{escape_latex(dev)}}} & {acc} & {rej} & {dup} & {rate:.2f}\\% \\\\"
        )
    if not rows_dev_k1:
        rows_dev_k1.append("-- & 0 & 0 & 0 & 0.00\\% \\\\")

    # Kelompok 2: Ketersediaan perangkat
    rows_k2 = []
    for dev, info in sorted(k2.items()):
        prop = 100.0 * float(info.get("proporsi_daring", 0.0))
        ep = int(info.get("jumlah_episode_luring", 0))
        dur = float(info.get("total_detik_luring", 0.0))
        rows_k2.append(
            f"\\texttt{{{escape_latex(dev)}}} & {prop:.2f}\\% & {ep} & {dur:.1f} \\\\"
        )
    if not rows_k2:
        rows_k2.append("-- & 0.00\\% & 0 & 0.0 \\\\")

    # Kelompok 3: Sebaran hasil inferensi global & per perangkat
    glob_lbl = k3.get("global", {})
    tot_lbl = max(1, sum(int(v) for v in glob_lbl.values()))
    rows_k3_glob = []
    for lbl, cnt in sorted(glob_lbl.items()):
        pct = 100.0 * int(cnt) / tot_lbl
        rows_k3_glob.append(f"\\texttt{{{escape_latex(lbl)}}} & {int(cnt)} & {pct:.2f}\\% \\\\")
    if not rows_k3_glob:
        rows_k3_glob.append("-- & 0 & 0.00\\% \\\\")

    rows_k3_dev = []
    for dev, lmap in sorted(k3.get("per_perangkat", {}).items()):
        ringkas = ", ".join(f"{escape_latex(k)}: {int(v)}" for k, v in sorted(lmap.items()))
        tot_d = sum(int(v) for v in lmap.values())
        rows_k3_dev.append(f"\\texttt{{{escape_latex(dev)}}} & {tot_d} & {ringkas} \\\\")
    if not rows_k3_dev:
        rows_k3_dev.append("-- & 0 & -- \\\\")

    # Kelompok 5: Kampanye OTA & durasi state
    rows_k5_camp = []
    for cid, info in sorted(k5.get("per_kampanye", {}).items()):
        sas = int(info.get("jumlah_sasaran", 0))
        ok = int(info.get("berhasil", 0))
        rb = int(info.get("rollback", 0))
        fl = int(info.get("gagal", 0))
        pend = max(0, sas - ok - rb - fl)
        status_str = (
            "CONFIRMED" if ok > 0 else ("ROLLED\\_BACK" if rb > 0 else ("FAILED" if fl > 0 else "IN\\_PROGRESS/MANDEK"))
        )
        rows_k5_camp.append(
            f"\\texttt{{{escape_latex(cid)}}} & {sas} & {ok} & {rb} & {fl} & {pend} & \\texttt{{{status_str}}} \\\\"
        )
    if not rows_k5_camp:
        rows_k5_camp.append("-- & 0 & 0 & 0 & 0 & 0 & -- \\\\")

    rows_k5_state = []
    for st_name, dur in sorted(k5.get("lama_rerata_per_keadaan_s", {}).items()):
        rows_k5_state.append(f"\\texttt{{{escape_latex(st_name)}}} & {float(dur):.2f} \\\\")
    if not rows_k5_state:
        rows_k5_state.append("-- & 0.00 \\\\")

    # Kelompok 6: Pembandingan antarperangkat
    pasang = k6.get("hasil_pasangan", [])
    rows_k6 = []
    if pasang:
        p0 = pasang[0]
        uji_ringkas = (
            f"p={p0['nilai_p']:.5f} (Bonferroni p={p0['nilai_p_bonferroni']:.5f}), "
            f"r={p0['ukuran_efek_rank_biserial']:.4f} "
            f"(CI95: [{p0['ci95_ukuran_efek'][0]:.3f}, {p0['ci95_ukuran_efek'][1]:.3f}])"
        )
        for ps in pasang:
            devs = " vs ".join(escape_latex(d) for d in ps.get("perangkat", []))
            ns = " / ".join(str(int(x)) for x in ps.get("n", []))
            ci = ps.get("ci95_ukuran_efek", [0.0, 0.0])
            rows_k6.append(
                f"\\texttt{{{escape_latex(ps.get('fw_version', ''))}}} & "
                f"\\texttt{{{devs}}} & {ns} & "
                f"{float(ps['nilai_p']):.5f} & {float(ps['nilai_p_bonferroni']):.5f} & "
                f"{float(ps['ukuran_efek_rank_biserial']):.4f} & "
                f"[{float(ci[0]):.3f}, {float(ci[1]):.3f}] \\\\"
            )
    else:
        uji_ringkas = k6.get("status", "Belum dijalankan")
        rows_k6.append("-- & -- & 0 / 0 & -- & -- & -- & -- \\\\")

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
        f"\\newcommand{{\\hashStatPendek}}{{{escape_latex(sha_stat[:24])}...}}",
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
        f"\\newcommand{{\\barisTabelAlasanTolak}}{{{' '.join(rows_alasan)}}}",
        f"\\newcommand{{\\barisTabelPerPerangkat}}{{{' '.join(rows_dev_k1)}}}",
        f"\\newcommand{{\\barisTabelKetersediaan}}{{{' '.join(rows_k2)}}}",
        f"\\newcommand{{\\barisTabelSebaranLabel}}{{{' '.join(rows_k3_glob)}}}",
        f"\\newcommand{{\\barisTabelSebaranPerPerangkat}}{{{' '.join(rows_k3_dev)}}}",
        f"\\newcommand{{\\barisTabelKampanyeOta}}{{{' '.join(rows_k5_camp)}}}",
        f"\\newcommand{{\\barisTabelDurasiStateOta}}{{{' '.join(rows_k5_state)}}}",
        f"\\newcommand{{\\barisTabelUjiPasangan}}{{{' '.join(rows_k6)}}}",
    ]
    out_path = Path(args.keluar)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Berhasil membangkitkan {out_path} (SHA-256 stat.json: {sha_stat[:16]}...)")


if __name__ == "__main__":
    main()
