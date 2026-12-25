from pathlib import Path
import json
import math
import csv

# Lokasi proyek
ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "Data" / "Raw"
OUTPUT_DIR = ROOT / "hasil"
OUTPUT_DIR.mkdir(exist_ok=True)

EXPECTED_FEATURES = set(range(1, 129))

total_rows = 0
valid_rows = 0
invalid_rows = 0

class_counts = {}
batch_counts = {}
feature_values = []

issues = []

files = sorted(
    RAW_DIR.glob("batch*.dat"),
    key=lambda p: int(p.stem.replace("batch", ""))
)

if not files:
    raise FileNotFoundError(f"Tidak ditemukan file .dat di {RAW_DIR}")

for file_path in files:
    batch_name = file_path.stem
    batch_counts[batch_name] = 0

    print(f"Memeriksa {file_path.name}...")

    with file_path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            if not line.strip():
                continue

            total_rows += 1
            batch_counts[batch_name] += 1
            parts = line.strip().split()

            try:
                # Format token pertama: kode_kelas;konsentrasi
                class_text, concentration_text = parts[0].split(";", 1)
                class_code = int(class_text)
                concentration = float(concentration_text)

                if not math.isfinite(concentration):
                    raise ValueError("Konsentrasi tidak valid")

                if class_code not in range(1, 7):
                    raise ValueError(f"Kode kelas tidak dikenal: {class_code}")

                features = {}
                duplicate_indices = []

                for item in parts[1:]:
                    index_text, value_text = item.split(":", 1)
                    index = int(index_text)
                    value = float(value_text)

                    if index in features:
                        duplicate_indices.append(index)

                    if not math.isfinite(value):
                        raise ValueError(
                            f"Nilai fitur tidak valid pada indeks {index}"
                        )

                    features[index] = value

                actual_indices = set(features.keys())
                missing_indices = sorted(
                    EXPECTED_FEATURES - actual_indices
                )
                unexpected_indices = sorted(
                    actual_indices - EXPECTED_FEATURES
                )

                if (
                    missing_indices
                    or unexpected_indices
                    or duplicate_indices
                    or len(features) != 128
                ):
                    raise ValueError(
                        f"Struktur fitur bermasalah: "
                        f"jumlah={len(features)}, "
                        f"hilang={missing_indices}, "
                        f"indeks asing={unexpected_indices}, "
                        f"duplikat={duplicate_indices}"
                    )

                valid_rows += 1
                class_counts[class_code] = (
                    class_counts.get(class_code, 0) + 1
                )

                feature_values.extend(features.values())

            except Exception as error:
                invalid_rows += 1
                issues.append({
                    "file": file_path.name,
                    "line": line_number,
                    "error": str(error)
                })

# Ringkasan kualitas fitur
feature_summary = {}

if feature_values:
    feature_summary = {
        "total_feature_values": len(feature_values),
        "minimum": min(feature_values),
        "maximum": max(feature_values),
        "finite_values": all(
            math.isfinite(value) for value in feature_values
        )
    }

result = {
    "total_rows": total_rows,
    "valid_rows": valid_rows,
    "invalid_rows": invalid_rows,
    "number_of_batches": len(files),
    "batch_counts": batch_counts,
    "class_counts": class_counts,
    "expected_features_per_row": 128,
    "feature_summary": feature_summary,
    "issues": issues
}

output_file = OUTPUT_DIR / "audit_kualitas_data.json"

with output_file.open("w", encoding="utf-8") as file:
    json.dump(result, file, indent=4, ensure_ascii=False)

print("\n===== HASIL AUDIT KUALITAS DATA =====")
print(f"Total baris       : {total_rows}")
print(f"Baris valid       : {valid_rows}")
print(f"Baris bermasalah  : {invalid_rows}")
print(f"Jumlah batch      : {len(files)}")
print(f"Jumlah kelas      : {len(class_counts)}")

if feature_summary:
    print(f"Total nilai fitur : {feature_summary['total_feature_values']}")
    print(f"Minimum fitur     : {feature_summary['minimum']}")
    print(f"Maksimum fitur    : {feature_summary['maximum']}")

print(f"\nHasil disimpan di: {output_file}")