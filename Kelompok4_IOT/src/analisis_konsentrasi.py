
from pathlib import Path
import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_DIR / "Data" / "Raw"
RESULT_DIR = PROJECT_DIR / "hasil"

records = []

print("Memeriksa folder:", RAW_DIR)

batch_files = sorted(
    RAW_DIR.glob("batch*.dat"),
    key=lambda p: int(p.stem.replace("batch", ""))
)

for file_path in batch_files:
    print("Membaca:", file_path.name)

    with file_path.open("r", encoding="utf-8") as f:
        for line_number, line in enumerate(f, start=1):
            parts = line.strip().split()

            if len(parts) < 2:
                continue

            try:
                # Format awal: kode_kelas;konsentrasi
                class_text, concentration_text = parts[0].split(";", 1)

                class_code = int(class_text)
                concentration = float(concentration_text)

                records.append({
                    "batch": file_path.stem,
                    "class_code": class_code,
                    "concentration_ppmv": concentration
                })

            except (ValueError, IndexError):
                print(
                    f"Baris tidak terbaca: "
                    f"{file_path.name}, baris {line_number}"
                )

df = pd.DataFrame(
    records,
    columns=["batch", "class_code", "concentration_ppmv"]
)

print("\nJumlah data berhasil dibaca:", len(df))
print("Kolom:", df.columns.tolist())
print("\nContoh data:")
print(df.head())

if len(df) == 0:
    print("\nERROR: Data masih belum berhasil dibaca.")

else:
    summary = (
        df.groupby("class_code")["concentration_ppmv"]
        .agg(
            sample_count="count",
            minimum="min",
            maximum="max",
            average="mean",
            median="median"
        )
        .reset_index()
    )

    RESULT_DIR.mkdir(parents=True, exist_ok=True)

    output_file = RESULT_DIR / "distribusi_konsentrasi.csv"
    summary.to_csv(output_file, index=False)

    print("\nHASIL ANALISIS KONSENTRASI")
    print(summary.to_string(index=False))
    print("\nFile tersimpan:", output_file)
