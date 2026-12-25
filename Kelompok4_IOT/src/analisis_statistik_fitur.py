
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "Data" / "Raw"
OUTPUT_DIR = ROOT / "hasil"
OUTPUT_DIR.mkdir(exist_ok=True)

data = []

files = sorted(
    RAW_DIR.glob("batch*.dat"),
    key=lambda p: int(p.stem.replace("batch", ""))
)

for file_path in files:
    print(f"Menganalisis {file_path.name}...")

    with file_path.open("r", encoding="utf-8") as file:
        for line in file:
            if not line.strip():
                continue

            parts = line.strip().split()

            # Format: kode_kelas;konsentrasi indeks:nilai ...
            features = {}

            for item in parts[1:]:
                index_text, value_text = item.split(":", 1)
                features[f"F{int(index_text)}"] = float(value_text)

            data.append(features)

df = pd.DataFrame(data)

# Urutkan kolom F1 sampai F128
columns = [f"F{i}" for i in range(1, 129)]
df = df[columns]

# Statistik setiap fitur
summary = pd.DataFrame({
    "minimum": df.min(),
    "maximum": df.max(),
    "mean": df.mean(),
    "std_dev": df.std(),
    "zero_count": (df == 0).sum(),
    "negative_count": (df < 0).sum()
})

summary.index.name = "feature"
summary.to_csv(
    OUTPUT_DIR / "statistik_fitur_sensor.csv"
)

print("\n===== STATISTIK FITUR SENSOR =====")
print(summary.to_string())

print("\nJumlah baris:", len(df))
print("Jumlah fitur:", len(df.columns))
print("\nFile berhasil disimpan:")
print(OUTPUT_DIR / "statistik_fitur_sensor.csv")
