import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

hasil = pd.read_csv(ROOT / "hasil" / "hasil_baseline_per_fold.csv")

kolom = [
    "fold",
    "test_batch",
    "batch_distance",
    "month_distance",
    "macro_f1",
    "balanced_accuracy",
    "accuracy"
]

hasil_drift = hasil[kolom].copy()

hasil_drift.to_csv(
    ROOT / "hasil" / "analisis_batch_drift.csv",
    index=False
)

print("\n=== ANALISIS BATCH DRIFT ===")
print(hasil_drift.to_string(index=False))

print("\nRata-rata performa:")
print(
    hasil_drift[
        ["macro_f1", "balanced_accuracy", "accuracy"]
    ].mean()
)

print("\nFile berhasil disimpan:")
print(ROOT / "hasil" / "analisis_batch_drift.csv")

import matplotlib.pyplot as plt

# Grafik Macro-F1
plt.figure(figsize=(10, 5))
plt.plot(
    hasil_drift["test_batch"],
    hasil_drift["macro_f1"],
    marker="o"
)
plt.xlabel("Test Batch")
plt.ylabel("Macro-F1")
plt.title("Baseline Macro-F1 per Test Batch")
plt.xticks(hasil_drift["test_batch"])
plt.grid(True)
plt.tight_layout()
plt.savefig(ROOT / "hasil" / "grafik_macro_f1.png", dpi=300)
plt.close()

# Grafik Balanced Accuracy
plt.figure(figsize=(10, 5))
plt.plot(
    hasil_drift["test_batch"],
    hasil_drift["balanced_accuracy"],
    marker="o"
)
plt.xlabel("Test Batch")
plt.ylabel("Balanced Accuracy")
plt.title("Baseline Balanced Accuracy per Test Batch")
plt.xticks(hasil_drift["test_batch"])
plt.grid(True)
plt.tight_layout()
plt.savefig(
    ROOT / "hasil" / "grafik_balanced_accuracy.png",
    dpi=300
)
plt.close()

print("Grafik berhasil disimpan di folder hasil.")