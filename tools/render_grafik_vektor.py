#!/usr/bin/env python3
"""
tools/render_grafik_vektor.py
Merender seluruh grafik vektor PDF (.pdf) untuk Laporan Kelas 5A, Kelas 5C, dan Gabungan
langsung dari berkas data terukur di dok/dat/*.dat dan laporan_otomatis/dat/*.dat.
Jika gnuplot tersedia di PATH, gnuplot dijalankan terlebih dahulu; bila tidak,
perender vektor PDF berbasis matplotlib (palet ramah buta warna Okabe-Ito sesuai umum.gp)
menghasilkan berkas vektor PDF asli tanpa rasterisasi bitmap.
"""

import json
import shutil
import subprocess
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent.parent

# Palet Okabe-Ito (selaras dengan gnuplot/umum.gp)
C_BLUE = "#0072B2"
C_ORANGE = "#E69F00"
C_GREEN = "#009E73"
C_RED = "#D55E00"
C_PURPLE = "#CC79A7"
C_GRAY = "#666666"

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 9.5,
    "axes.titlesize": 10.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 9.5,
    "xtick.labelsize": 8.5,
    "ytick.labelsize": 8.5,
    "legend.fontsize": 8.3,
    "axes.grid": True,
    "grid.alpha": 0.28,
    "grid.linestyle": "--",
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
})


def load_dat_rows(path: Path):
    rows = []
    if not path.exists():
        return rows
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        rows.append(s.split())
    return rows


def render_5a_figures():
    out_dir = ROOT / "dok/gbr"
    out_dir.mkdir(parents=True, exist_ok=True)
    dat_dir = ROOT / "dok/dat"

    # 1. skor_per_lipatan.pdf
    rows = load_dat_rows(dat_dir / "skor_per_lipatan.dat")
    if rows:
        x = [int(float(r[0])) for r in rows]
        f1 = [float(r[1]) for r in rows]
        bal = [float(r[2]) for r in rows]
        base = [float(r[3]) for r in rows]
        fig, ax = plt.subplots(figsize=(6.4, 3.3))
        ax.plot(x, f1, marker="o", lw=1.8, color=C_BLUE, label="Macro-F1 (Model Terpilih)")
        ax.plot(x, bal, marker="s", lw=1.6, color=C_GREEN, label="Balanced Accuracy")
        ax.plot(x, base, marker="^", lw=1.4, ls="--", color=C_GRAY, label="Garis Dasar (L2 = 1,0)")
        ax.set_xlabel("Lipatan Validasi Maju (Latih B1..t -> Uji B_{t+1})")
        ax.set_ylabel("Skor Evaluasi (0 - 1)")
        ax.set_ylim(0.35, 1.05)
        ax.set_xticks(x)
        ax.set_xticklabels([f"Lipatan {i}\n(B{i+1})" for i in x])
        ax.set_title("Kinerja Validasi Maju Bebas Kebocoran per Lipatan")
        ax.legend(loc="lower right", frameon=True)
        fig.tight_layout()
        fig.savefig(out_dir / "skor_per_lipatan.pdf", format="pdf")
        plt.close(fig)

    # 2. kinerja_jarak_batch.pdf
    rows = load_dat_rows(dat_dir / "kinerja_jarak_batch.dat")
    if rows:
        x = [int(float(r[0])) for r in rows]
        f1 = [float(r[1]) for r in rows]
        bal = [float(r[2]) for r in rows]
        acc = [float(r[3]) for r in rows]
        fig, ax = plt.subplots(figsize=(6.2, 3.2))
        ax.plot(x, f1, marker="o", lw=1.9, color=C_BLUE, label="Macro-F1")
        ax.plot(x, bal, marker="s", lw=1.7, color=C_GREEN, label="Balanced Accuracy")
        ax.plot(x, acc, marker="d", lw=1.5, ls="--", color=C_ORANGE, label="Accuracy")
        for xi, yi in zip(x, f1):
            ax.annotate(f"{yi:.4f}", (xi, yi), textcoords="offset points", xytext=(0, 7), ha="center", fontsize=8)
        ax.set_xlabel("Jarak Batch Uji dari Akhir Pelatihan B7")
        ax.set_ylabel("Skor Evaluasi pada Set Uji Beku")
        ax.set_ylim(0.45, 0.95)
        ax.set_xticks(x)
        lbls = [f"Jarak +{i}\n(B{7+i})" if len(x) == 3 else f"Blok {i}" for i in x]
        ax.set_xticklabels(lbls)
        ax.set_title("Peluruhan Kinerja terhadap Pergeseran Waktu Sensor (Drift)")
        ax.legend(loc="upper right", frameon=True)
        fig.tight_layout()
        fig.savefig(out_dir / "kinerja_jarak_batch.pdf", format="pdf")
        plt.close(fig)

    # 3. waktu_inferensi_cdf.pdf
    rows = load_dat_rows(dat_dir / "waktu_inferensi_cdf.dat")
    if rows:
        lat = [float(r[0]) for r in rows]
        cdf = [float(r[1]) for r in rows]
        med = float(np.median(lat))
        p95 = float(np.percentile(lat, 95))
        fig, ax = plt.subplots(figsize=(6.2, 3.1))
        ax.step(lat, cdf, where="post", lw=1.9, color=C_BLUE, label="CDF Empiris Q-ESP (1.000 ulangan)")
        ax.axvline(med, color=C_GREEN, ls="--", lw=1.3, label=f"Median & P95 = {p95:.0f} us (<< 50.000 us)")
        ax.set_xlabel("Waktu Inferensi Tunggal pada ESP32-S3 240 MHz (us)")
        ax.set_ylabel("Proporsi Kumulatif")
        ax.set_ylim(0.0, 1.04)
        ax.set_title("Distribusi Kumulatif Waktu Inferensi int8 pada Papan ESP32-S3")
        ax.legend(loc="lower right", frameon=True)
        fig.tight_layout()
        fig.savefig(out_dir / "waktu_inferensi_cdf.pdf", format="pdf")
        plt.close(fig)

    # 4. benchmark_100_vektor.pdf (2 panel: Scatter Paritas F-PC vs Q-ESP + Galat Mutlak per Vektor)
    rows = load_dat_rows(dat_dir / "benchmark_100_vektor.dat")
    if rows:
        no = [int(float(r[0])) for r in rows]
        s_fpc = [float(r[1]) for r in rows]
        s_qesp = [float(r[3]) for r in rows]
        diff = [float(r[4]) for r in rows]
        agree = [int(float(r[5])) == 1 for r in rows]

        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.2, 3.15))
        ok_x = [x for x, a in zip(s_fpc, agree) if a]
        ok_y = [y for y, a in zip(s_qesp, agree) if a]
        no_x = [x for x, a in zip(s_fpc, agree) if not a]
        no_y = [y for y, a in zip(s_qesp, agree) if not a]
        ax1.plot([0.2, 1.0], [0.2, 1.0], ls="--", lw=1.1, color=C_GRAY, label="Identitas y = x")
        ax1.scatter(ok_x, ok_y, s=22, alpha=0.82, color=C_BLUE, label=f"Label cocok ({len(ok_x)}/100)")
        if no_x:
            ax1.scatter(no_x, no_y, s=48, marker="X", color=C_RED, zorder=5, label=f"Batas kelas ({len(no_x)}/100)")
        ax1.set_xlabel("Skor Probabilitas F-PC (Python float64)")
        ax1.set_ylabel("Skor Probabilitas Q-ESP (ESP32-S3 int8)")
        ax1.set_title("(a) Kesesuaian Skor F-PC vs Q-ESP")
        ax1.legend(loc="upper left", fontsize=7.6)

        ax2.plot(no, diff, lw=1.3, marker=".", ms=4, color=C_BLUE, label="|Skor F-PC - Q-ESP|")
        ax2.axhline(0.020, color=C_RED, ls="--", lw=1.3, label="Batas Kontrak G3 (0,020)")
        max_d = max(diff)
        max_i = no[int(np.argmax(diff))]
        ax2.scatter([max_i], [max_d], color=C_ORANGE, s=36, zorder=5)
        ax2.annotate(f"Maks={max_d:.4f}\n(Vektor #{max_i})", (max_i, max_d),
                     textcoords="offset points", xytext=(-15, 8), fontsize=7.5, ha="center")
        ax2.set_xlabel("Indeks Vektor Acuan (1..100)")
        ax2.set_ylabel("Selisih Mutlak Skor")
        ax2.set_ylim(0, max(0.023, max_d * 1.25))
        ax2.set_title("(b) Galat Kuantisasi int8 per Vektor")
        ax2.legend(loc="upper right", fontsize=7.6)

        fig.tight_layout()
        fig.savefig(out_dir / "benchmark_100_vektor.pdf", format="pdf")
        plt.close(fig)

    # 5. benchmark_latensi_sistem.pdf (2 panel: Latensi F-PC vs Q-PC vs Q-ESP + Ukuran Bobot)
    rows = load_dat_rows(dat_dir / "benchmark_latensi_sistem.dat")
    if rows:
        labels = ["F-PC\n(Python PC)", "Q-PC\n(Rust PC int8)", "Q-ESP\n(ESP32-S3 int8)"]
        means = [float(r[2]) for r in rows]
        p95s = [float(r[3]) for r in rows]
        p99s = [float(r[4]) for r in rows]
        x = np.arange(len(rows))
        w = 0.25

        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.2, 3.2))
        ax1.bar(x - w, means, width=w, color=C_BLUE, label="Mean (us)")
        ax1.bar(x, p95s, width=w, color=C_GREEN, label="P95 (us)")
        ax1.bar(x + w, p99s, width=w, color=C_ORANGE, label="P99 (us)")
        ax1.set_yscale("log")
        ax1.set_xticks(x)
        ax1.set_xticklabels(labels, fontsize=8)
        ax1.set_ylabel("Waktu per Inferensi (us, skala log)")
        ax1.set_title("(a) Latensi Eksekusi F-PC vs Q-PC vs Q-ESP")
        ax1.legend(loc="upper left", fontsize=7.5)

        # Panel B: Ukuran bobot koefisien model vs anggaran G3
        bench_json = ROOT / "hasil/benchmark_fpc_qpc_qesp.json"
        w_f32, w_i16, w_i8 = 3072, 1536, 768
        if bench_json.exists():
            bj = json.loads(bench_json.read_text(encoding="utf-8"))
            nr = bj.get("numerical_representation", [])
            if len(nr) >= 4:
                w_f32 = int(nr[0]["weight_bytes"])
                w_i8 = int(nr[1]["weight_bytes"])
                w_i16 = int(nr[3]["weight_bytes"])
        cats = ["F-PC\n(Float)", "Kandidat\n(int16)", "Q-PC / Q-ESP\n(int8 Aktif)"]
        vals = [w_f32, w_i16, w_i8]
        cols = [C_GRAY, C_ORANGE, C_GREEN]
        bars = ax2.bar(cats, vals, width=0.48, color=cols)
        ax2.axhline(16384, color=C_RED, ls="--", lw=1.2, label="Batas Anggaran G3 (16.384 B)")
        for b, v in zip(bars, vals):
            ax2.annotate(f"{v:,} B", (b.get_x() + b.get_width() / 2, v),
                         textcoords="offset points", xytext=(0, 4), ha="center", fontsize=8, fontweight="bold")
        ax2.set_ylabel("Ukuran Memori Bobot (Byte)")
        ax2.set_ylim(0, max(18500, w_f32 * 1.25))
        ax2.set_title("(b) Jejak Memori Koefisien Model")
        ax2.legend(loc="upper right", fontsize=7.5)

        fig.tight_layout()
        fig.savefig(out_dir / "benchmark_latensi_sistem.pdf", format="pdf")
        plt.close(fig)


def render_5c_figures():
    out_5c = ROOT / "laporan_otomatis/gbr"
    out_5a = ROOT / "dok/gbr"
    out_5c.mkdir(parents=True, exist_ok=True)
    out_5a.mkdir(parents=True, exist_ok=True)
    dat_dir = ROOT / "laporan_otomatis/dat"
    stat_path = ROOT / "laporan_otomatis/hasil/stat.json"
    st = json.loads(stat_path.read_text(encoding="utf-8")) if stat_path.exists() else {}

    def save_both(fig, filename: str):
        fig.tight_layout()
        fig.savefig(out_5c / filename, format="pdf")
        shutil.copy2(out_5c / filename, out_5a / filename)
        plt.close(fig)

    # 1. penerimaan_waktu.pdf
    rows = load_dat_rows(dat_dir / "penerimaan_per_jam.dat")
    if rows:
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.0, 3.0))
        x = np.arange(len(rows))
        acc = [int(float(r[1])) for r in rows]
        rej = [int(float(r[2])) for r in rows]
        dup = [int(float(r[3])) for r in rows]
        w = 0.25
        ax1.bar(x - w, acc, width=w, color=C_GREEN, label="Diterima Sah")
        ax1.bar(x, rej, width=w, color=C_RED, label="Ditolak (Surat Mati)")
        ax1.bar(x + w, dup, width=w, color=C_ORANGE, label="Duplikat QoS 1")
        for idx_i, (a, r_v, d_v) in enumerate(zip(acc, rej, dup)):
            ax1.annotate(str(a), (idx_i - w, a), xytext=(0, 3), textcoords="offset points", ha="center", fontsize=8)
            ax1.annotate(str(r_v), (idx_i, r_v), xytext=(0, 3), textcoords="offset points", ha="center", fontsize=8)
            ax1.annotate(str(d_v), (idx_i + w, d_v), xytext=(0, 3), textcoords="offset points", ha="center", fontsize=8)
        ax1.set_xticks(x)
        ax1.set_xticklabels([f"Jam ke-{r[0]}" for r in rows])
        ax1.set_ylabel("Jumlah Pesan")
        ax1.set_ylim(0, max(acc + [10]) * 1.22)
        ax1.set_title("(a) Kesehatan Penerimaan per Jendela Jam")
        ax1.legend(fontsize=7.6)

        alasan = st.get("kelompok_1_kesehatan_penerimaan", {}).get("alasan_penolakan", {})
        if alasan:
            ks = list(sorted(alasan.keys()))
            vs = [int(alasan[k]) for k in ks]
            ax2.barh(ks, vs, color=C_RED, height=0.55)
            ax2.set_xlabel("Jumlah Penolakan")
            ax2.set_xlim(0, max(vs + [2]) * 1.35)
            ax2.set_title("(b) Rincian Alasan Surat Mati (V1-V6)")
        save_both(fig, "penerimaan_waktu.pdf")

    # 2. ketersediaan_perangkat.pdf
    rows = load_dat_rows(dat_dir / "ketersediaan_perangkat.dat")
    if rows:
        k2 = st.get("kelompok_2_ketersediaan_perangkat", {})
        dev_names = sorted(k2.keys()) if len(k2) == len(rows) else [f"Perangkat {r[0]}" for r in rows]
        pct = [float(r[1]) for r in rows]
        eps = [int(float(r[2])) for r in rows]
        fig, ax = plt.subplots(figsize=(6.0, 2.9))
        cols = [C_GREEN if p >= 90 else (C_ORANGE if p > 0 else C_RED) for p in pct]
        bars = ax.bar(dev_names, pct, width=0.45, color=cols)
        for b, p_val, ep in zip(bars, pct, eps):
            ax.annotate(f"{p_val:.1f}%\n({ep} ep. luring)",
                        (b.get_x() + b.get_width() / 2, p_val),
                        xytext=(0, 4), textcoords="offset points", ha="center", fontsize=8)
        ax.set_ylabel("Proporsi Waktu Daring (%)")
        ax.set_ylim(0, 122)
        ax.set_title("Ketersediaan 3-Keadaan Perangkat (Daring vs Luring Terkendali vs LWT)")
        save_both(fig, "ketersediaan_perangkat.pdf")

    # 3. sebaran_label.pdf
    rows = load_dat_rows(dat_dir / "sebaran_label.dat")
    if rows:
        glob = st.get("kelompok_3_sebaran_hasil_inferensi", {}).get("global", {})
        lbls = sorted(glob.keys()) if len(glob) == len(rows) else [f"Kelas {r[0]}" for r in rows]
        cnts = [int(float(r[1])) for r in rows]
        fig, ax = plt.subplots(figsize=(5.8, 2.8))
        bars = ax.bar(lbls, cnts, width=0.42, color=C_BLUE)
        for b, c in zip(bars, cnts):
            ax.annotate(f"{c} pesan", (b.get_x() + b.get_width() / 2, c),
                        xytext=(0, 4), textcoords="offset points", ha="center", fontsize=8.5)
        ax.set_ylabel("Jumlah Inferensi Sah (Non-Sintetis)")
        ax.set_ylim(0, max(cnts + [5]) * 1.25)
        ax.set_title("Sebaran Label Inferensi Tersaring (synthetic=0, V8 normal)", fontsize=9.8)
        save_both(fig, "sebaran_label.pdf")

    # 4. latensi_cdf.pdf
    rows = load_dat_rows(dat_dir / "latensi_cdf.dat")
    if rows:
        lat = [float(r[0]) for r in rows]
        cdf = [float(r[1]) for r in rows]
        med = float(st.get("latensi_median_ms", np.median(lat)))
        p95 = float(st.get("latensi_p95_ms", np.percentile(lat, 95)))
        fig, ax = plt.subplots(figsize=(6.2, 3.0))
        ax.step(lat, cdf, where="post", lw=1.9, color=C_BLUE, label="CDF Empiris Kelatenan Ujung-ke-Ujung")
        ax.axvline(med, color=C_GREEN, ls="--", lw=1.3, label=f"Median = {med:.1f} ms")
        ax.axvline(p95, color=C_ORANGE, ls=":", lw=1.5, label=f"P95 = {p95:.2f} ms")
        ax.set_xlabel("Kelatenan Ujung-ke-Ujung Perangkat -> Platform (ms)")
        ax.set_ylabel("Proporsi Kumulatif")
        ax.set_ylim(0, 1.05)
        ax.set_title("Distribusi Kumulatif Kelatenan Penerimaan Telemetri (ts_sync = true)")
        ax.legend(loc="lower right")
        save_both(fig, "latensi_cdf.pdf")

    # 5. ota_timeline.pdf
    rows = load_dat_rows(dat_dir / "ota_timeline.dat")
    if rows:
        state_names = {1: "DOWNLOADING", 2: "VERIFYING", 3: "SELF_TEST", 4: "CONFIRMED", 5: "FAILED", 6: "ROLLED_BACK"}
        state_colors = {1: C_BLUE, 2: C_PURPLE, 3: C_ORANGE, 4: C_GREEN, 5: C_RED, 6: C_RED}
        fig, ax = plt.subplots(figsize=(6.4, 2.9))
        seen = set()
        dev_labels = {0: "ota-01 (g01-b01)", 1: "ota-02 (g01-b02)", 2: "ota-03 (g01-b03 mandek)"}
        for r in rows:
            d_idx = int(float(r[0]))
            t0 = float(r[1])
            t1 = float(r[2])
            code = int(float(r[3]))
            sname = state_names.get(code, f"STATE_{code}")
            lbl = sname if sname not in seen else None
            seen.add(sname)
            ax.barh(d_idx, max(1.5, t1 - t0), left=t0, height=0.45,
                    color=state_colors.get(code, C_GRAY), edgecolor="black", linewidth=0.6, label=lbl)
        ax.set_yticks(sorted({int(float(r[0])) for r in rows}))
        ax.set_yticklabels([dev_labels.get(i, f"Perangkat {i}") for i in sorted({int(float(r[0])) for r in rows})])
        ax.set_xlabel("Waktu Relatif Kampanye OTA (detik)")
        ax.set_title("Linimasa Transisi Keadaan OTA (CONFIRMED, ROLLED_BACK, Mandek)", fontsize=9.8)
        ax.legend(loc="lower right", fontsize=7.8)
        save_both(fig, "ota_timeline.pdf")


def main():
    gnuplot_bin = shutil.which("gnuplot")
    if gnuplot_bin:
        for gp in sorted((ROOT / "dok/gnuplot").glob("*.gp")):
            if gp.name != "umum.gp":
                subprocess.run([gnuplot_bin, str(gp)], cwd=ROOT, check=False)
        for gp in sorted((ROOT / "laporan_otomatis/gnuplot").glob("*.gp")):
            if gp.name != "umum.gp":
                subprocess.run([gnuplot_bin, str(gp)], cwd=ROOT / "laporan_otomatis", check=False)

    render_5a_figures()
    render_5c_figures()
    pdfs_5a = sorted(p.name for p in (ROOT / "dok/gbr").glob("*.pdf"))
    pdfs_5c = sorted(p.name for p in (ROOT / "laporan_otomatis/gbr").glob("*.pdf"))
    print(f"[GRAFIK VEKTOR OK] dok/gbr ({len(pdfs_5a)} PDF): {pdfs_5a}")
    print(f"[GRAFIK VEKTOR OK] laporan_otomatis/gbr ({len(pdfs_5c)} PDF): {pdfs_5c}")


if __name__ == "__main__":
    main()
