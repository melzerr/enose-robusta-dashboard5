"""
Generator Grafik Resolusi Tinggi (300 DPI) untuk Presentasi IoT Kelas 5A & 5C.
Seluruh angka dibaca langsung dari berkas hasil nyata (hasil/ dan laporan_otomatis/).
"""
from pathlib import Path
import csv
import json
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "dok" / "gbr_ppt"
OUT.mkdir(parents=True, exist_ok=True)

# Tema visual konsisten: bersih, tajam, kontras tinggi untuk slide
NAVY = "#0F172A"
TEAL = "#0EA5E9"
EMERALD = "#10B981"
AMBER = "#F59E0B"
CORAL = "#EF4444"
SLATE = "#475569"
GRID = "#E2E8F0"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10.5,
    "axes.edgecolor": "#CBD5E1",
    "axes.linewidth": 0.9,
    "axes.titlesize": 12.5,
    "axes.titleweight": "bold",
    "axes.labelcolor": NAVY,
    "xtick.color": SLATE,
    "ytick.color": SLATE,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
})


def chart_nested_cv():
    rows = list(csv.DictReader((ROOT / "hasil" / "skor_per_lipatan.csv").open(encoding="utf-8")))
    folds = [f"L{r['lipatan']}\n(B{r['batch_uji']})" for r in rows]
    f1 = [float(r["macro_f1"]) for r in rows]
    bal = [float(r["balanced_acc"]) for r in rows]
    base = [float(r["f1_garis_dasar"]) for r in rows]

    x = np.arange(len(folds))
    fig, ax = plt.subplots(figsize=(6.2, 3.6), dpi=300)
    ax.plot(x, f1, marker="o", lw=2.5, ms=7, color=TEAL, label="Macro-F1 (Model Int8/Linier)")
    ax.plot(x, bal, marker="s", lw=2.3, ms=6.5, color=EMERALD, linestyle="--", label="Balanced Accuracy")
    ax.plot(x, base, marker="^", lw=1.8, ms=6, color=CORAL, linestyle=":", label="Garis Dasar (Baseline)")

    for i, v in enumerate(f1):
        ax.annotate(f"{v:.2f}", (x[i], v), textcoords="offset points", xytext=(0, 7),
                    ha="center", fontsize=8.5, fontweight="bold", color=NAVY)

    ax.set_title("Skor Validasi Silang Arah Maju (Nested CV, B1–B7)", color=NAVY, pad=10)
    ax.set_ylabel("Skor (0 – 1)")
    ax.set_xticks(x)
    ax.set_xticklabels(folds)
    ax.set_ylim(0.45, 1.07)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(loc="lower right", frameon=True, facecolor="white", edgecolor=GRID, fontsize=8.5)
    fig.tight_layout()
    fig.savefig(OUT / "chart_nested_cv.png", dpi=300)
    plt.close(fig)


def chart_batch_drift():
    rows = list(csv.DictReader((ROOT / "hasil" / "kinerja_jarak_batch.csv").open(encoding="utf-8")))
    labels = [f"{r['batch_uji']}\n({r['jarak_bulan']}, n={r['jumlah_sampel']})" for r in rows]
    f1 = [float(r["macro_f1"]) for r in rows]
    bal = [float(r["balanced_acc"]) for r in rows]

    x = np.arange(len(labels))
    w = 0.34
    fig, ax = plt.subplots(figsize=(5.8, 3.6), dpi=300)
    b1 = ax.bar(x - w/2, f1, w, color=TEAL, label="Macro-F1")
    b2 = ax.bar(x + w/2, bal, w, color=EMERALD, label="Balanced Accuracy")

    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax.annotate(f"{h:.3f}", (bar.get_x() + bar.get_width()/2, h),
                        textcoords="offset points", xytext=(0, 4),
                        ha="center", fontsize=8.5, fontweight="bold", color=NAVY)

    ax.set_title("Dampak Pergeseran Sensor (Blok Uji Terbeku B8–B10)", color=NAVY, pad=10)
    ax.set_ylabel("Skor (0 – 1)")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0.45, 0.96)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(loc="upper right", frameon=True, facecolor="white", edgecolor=GRID, fontsize=9)
    fig.tight_layout()
    fig.savefig(OUT / "chart_batch_drift.png", dpi=300)
    plt.close(fig)


def chart_confusion_matrix():
    cm = np.loadtxt(ROOT / "hasil" / "matriks_kerancuan.csv", delimiter=",", dtype=int)
    classes = ["Etanol", "Etilena", "Amonia", "Asetald.", "Aseton", "Toluena"]
    cm_norm = cm / np.maximum(cm.sum(axis=1, keepdims=True), 1)

    fig, ax = plt.subplots(figsize=(5.8, 4.4), dpi=300)
    im = ax.imshow(cm_norm, cmap="YlGnBu", vmin=0, vmax=1.0)
    ax.set_xticks(np.arange(len(classes)))
    ax.set_yticks(np.arange(len(classes)))
    ax.set_xticklabels(classes, rotation=28, ha="right", fontsize=9.5)
    ax.set_yticklabels(classes, fontsize=9.5)
    ax.set_xlabel("Prediksi Model", fontweight="bold")
    ax.set_ylabel("Label Sebenarnya", fontweight="bold")
    ax.set_title("Matriks Kerancuan 6 Gas (Blok Uji B8–B10, n=4.364)", color=NAVY, pad=10)

    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            val = cm[i, j]
            pct = cm_norm[i, j] * 100
            txt_color = "white" if cm_norm[i, j] > 0.55 else NAVY
            ax.text(j, i, f"{val}\n({pct:.0f}%)", ha="center", va="center",
                    color=txt_color, fontsize=8, fontweight="bold" if i == j else "normal")

    cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    cbar.set_label("Proporsi per Kelas", fontsize=9)
    fig.tight_layout()
    fig.savefig(OUT / "chart_confusion_matrix.png", dpi=300)
    plt.close(fig)


def chart_esp32_latency():
    vals = []
    with (ROOT / "hasil" / "waktu_inferensi.csv").open(encoding="utf-8") as f:
        r = csv.DictReader(f)
        for row in r:
            for k in ("latensi_us", "waktu_us", "latency_us", "durasi_us"):
                if k in row and row[k]:
                    vals.append(float(row[k]))
                    break
    arr = np.array(vals[:1000])
    s = np.sort(arr)
    cdf = np.arange(1, len(s) + 1) / len(s)
    med = float(np.median(arr))
    p95 = float(np.percentile(arr, 95))
    mx = float(np.max(arr))

    fig, ax = plt.subplots(figsize=(6.2, 3.8), dpi=300)
    ax.plot(s, cdf, lw=2.6, color=TEAL, label="CDF Empiris (n=1.000)")
    ax.axvline(med, color=EMERALD, linestyle="--", lw=1.8, label=f"Median = {med:.0f} µs")
    ax.axvline(p95, color=AMBER, linestyle="-.", lw=1.8, label=f"p95 = {p95:.0f} µs")
    ax.axvline(mx, color=CORAL, linestyle=":", lw=1.8, label=f"Maks = {mx:.0f} µs")

    ax.set_title("CDF Waktu Inferensi ESP32-S3 (240 MHz, Cache Panas)", color=NAVY, pad=10, fontsize=11.5)
    ax.set_xlabel("Waktu Inferensi (µs)", fontweight="bold")
    ax.set_ylabel("Proporsi Kumulatif", fontweight="bold")
    ax.set_ylim(0, 1.04)
    ax.grid(True, color=GRID, lw=0.8)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(loc="lower right", frameon=True, facecolor="white", edgecolor=GRID, fontsize=9)
    fig.tight_layout()
    fig.savefig(OUT / "chart_esp32_latency.png", dpi=300)
    plt.close(fig)


def chart_platform_5c_stats():
    stat = json.loads((ROOT / "laporan_otomatis" / "hasil" / "stat.json").read_text(encoding="utf-8"))
    k1 = stat["kelompok_1_kesehatan_penerimaan"]
    lat_dat = ROOT / "laporan_otomatis" / "dat" / "latensi_cdf.dat"
    lx, ly = [], []
    for line in lat_dat.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        p = line.split()
        if len(p) >= 2:
            lx.append(float(p[0]))
            ly.append(float(p[1]))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.4, 3.4), dpi=300)
    cats = ["Diterima", "Ditolak\n(Surat Mati)", "Duplikat\n(QoS 1)"]
    counts = [k1["pesan_diterima"], k1["pesan_ditolak"], k1["pesan_duplikat"]]
    colors = [EMERALD, CORAL, AMBER]
    bars = ax1.bar(cats, counts, color=colors, width=0.55)
    for b in bars:
        h = b.get_height()
        ax1.annotate(f"{int(h)}", (b.get_x() + b.get_width()/2, h),
                     textcoords="offset points", xytext=(0, 4),
                     ha="center", fontsize=9.5, fontweight="bold", color=NAVY)
    ax1.set_title("Kesehatan Penerimaan (D5)", color=NAVY, fontsize=11)
    ax1.set_ylabel("Jumlah Pesan")
    ax1.set_ylim(0, max(counts) * 1.22)
    ax1.grid(axis="y", color=GRID, lw=0.8)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    ax2.plot(lx, ly, lw=2.5, color=TEAL)
    ax2.axvline(stat["latensi_median_ms"], color=EMERALD, ls="--", lw=1.6, label=f"Med: {stat['latensi_median_ms']:.0f} ms")
    ax2.axvline(stat["latensi_p95_ms"], color=AMBER, ls="-.", lw=1.6, label=f"p95: {stat['latensi_p95_ms']:.1f} ms")
    ax2.set_title("CDF Latensi Ujung-ke-Ujung", color=NAVY, fontsize=11)
    ax2.set_xlabel("Latensi (ms)")
    ax2.set_ylabel("Proporsi Kumulatif")
    ax2.set_ylim(0, 1.05)
    ax2.grid(True, color=GRID, lw=0.8)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.legend(loc="lower right", fontsize=8.5, frameon=True, facecolor="white", edgecolor=GRID)

    fig.tight_layout()
    fig.savefig(OUT / "chart_platform_5c.png", dpi=300)
    plt.close(fig)


if __name__ == "__main__":
    chart_nested_cv()
    chart_batch_drift()
    chart_confusion_matrix()
    chart_esp32_latency()
    chart_platform_5c_stats()
    print("ALL_CHARTS_OK ->", OUT)
