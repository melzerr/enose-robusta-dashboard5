
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
INPUT_FILE = ROOT / "hasil" / "statistik_fitur_sensor.csv"
OUTPUT_DIR = ROOT / "hasil"

df = pd.read_csv(INPUT_FILE)

# Persentase nilai nol dan negatif
df["zero_percentage"] = (
    df["zero_count"] / 13910 * 100
)

df["negative_percentage"] = (
    df["negative_count"] / 13910 * 100
)

# Identifikasi fitur yang perlu diperiksa
df["constant"] = df["std_dev"] == 0
df["zero_dominant"] = df["zero_percentage"] >= 50

# Simpan seluruh hasil pemeriksaan
output_file = OUTPUT_DIR / "identifikasi_fitur.csv"
df.to_csv(output_file, index=False)

print("\n===== HASIL IDENTIFIKASI FITUR =====")

print("\nJumlah fitur konstan:")
print(int(df["constant"].sum()))

print("\nJumlah fitur dengan nilai nol >= 50%:")
print(int(df["zero_dominant"].sum()))

print("\nFitur konstan:")
print(
    df.loc[df["constant"], ["feature", "std_dev"]]
    .to_string(index=False)
)

print("\nFitur dengan nilai nol >= 50%:")
print(
    df.loc[
        df["zero_dominant"],
        ["feature", "zero_percentage"]
    ].to_string(index=False)
)

print("\nFile disimpan:", output_file)
