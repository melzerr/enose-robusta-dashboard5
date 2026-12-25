
from pathlib import Path
import pandas as pd

# ==========================================
# KONFIGURASI FOLDER
# ==========================================

PROJECT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_DIR / "Data" / "Raw"
RESULT_DIR = PROJECT_DIR / "hasil"

records = []

# ==========================================
# MEMBACA DATASET D2
# ==========================================

batch_files = sorted(
    RAW_DIR.glob("batch*.dat"),
    key=lambda p: int(p.stem.replace("batch", ""))
)

if len(batch_files) != 10:
    raise ValueError(
        f"Seharusnya terdapat 10 batch, ditemukan {len(batch_files)}."
    )

for file_path in batch_files:

    print(f"Menganalisis {file_path.name}...")

    with file_path.open("r", encoding="utf-8") as file:

        for line_number, line in enumerate(file, start=1):

            parts = line.strip().split()

            if len(parts) < 2:
                raise ValueError(
                    f"Format salah pada {file_path.name}, baris {line_number}"
                )

            try:
                # Format D2: kode_kelas;konsentrasi
                class_text, concentration_text = parts[0].split(";", 1)

                class_code = int(class_text)
                concentration = float(concentration_text)

                if class_code not in range(1, 7):
                    raise ValueError("Kode kelas di luar rentang 1-6.")

                records.append({
                    "batch": file_path.stem,
                    "class_code": class_code,
                    "concentration_ppmv": concentration
                })

            except ValueError as error:
                raise ValueError(
                    f"Kesalahan pada {file_path.name}, "
                    f"baris {line_number}: {error}"
                )

# ==========================================
# MEMBUAT DATAFRAME
# ==========================================

df = pd.DataFrame(records)

if len(df) != 13910:
    raise ValueError(
        f"Jumlah data {len(df)}, bukan 13910. Periksa dataset."
    )

# ==========================================
# DISTRIBUSI KELAS PADA SETIAP BATCH
# ==========================================

distribution = pd.crosstab(
    df["batch"],
    df["class_code"]
)

distribution = distribution.reindex(
    index=[f"batch{i}" for i in range(1, 11)],
    columns=range(1, 7),
    fill_value=0
)

distribution["TOTAL"] = distribution.sum(axis=1)

# Tambahkan total keseluruhan
distribution.loc["TOTAL"] = distribution.sum(axis=0)

# ==========================================
# MENYIMPAN HASIL
# ==========================================

RESULT_DIR.mkdir(parents=True, exist_ok=True)

output_file = RESULT_DIR / "distribusi_kelas_per_batch.csv"

distribution.to_csv(output_file)

# ==========================================
# MENAMPILKAN HASIL
# ==========================================

print("\n" + "=" * 65)
print("DISTRIBUSI KELAS GAS PADA SETIAP BATCH")
print("=" * 65)

print(distribution.to_string())

print("\nRINGKASAN DATASET")
print("-" * 40)
print("Total sampel       :", len(df))
print("Jumlah batch       :", df["batch"].nunique())
print("Jumlah kelas gas   :", df["class_code"].nunique())

print("\nJumlah sampel setiap kelas:")

for class_code, count in df["class_code"].value_counts().sort_index().items():
    print(f"Kelas {class_code}: {count}")

print("\nFile output berhasil dibuat:")
print(output_file)
