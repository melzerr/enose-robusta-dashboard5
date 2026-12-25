from pathlib import Path
import json
import csv
import math
from collections import Counter, defaultdict

# ==================================================
# KONFIGURASI FOLDER
# ==================================================

PROJECT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_DIR / "Data" / "Raw"
RESULT_DIR = PROJECT_DIR / "hasil"

EXPECTED_FEATURES = 128

# ==================================================
# FUNGSI AUDIT SATU BATCH
# ==================================================

def audit_batch(file_path):
    total_lines = 0
    valid_rows = 0
    invalid_rows = 0

    class_counts = Counter()
    concentrations = defaultdict(list)

    feature_counts = Counter()
    error_examples = []

    with file_path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            total_lines += 1
            parts = line.strip().split()

            try:
                if len(parts) < 3:
                    raise ValueError("Jumlah kolom terlalu sedikit")

                # Dua informasi pertama:
                # kode kelas dan konsentrasi
                class_code = int(parts[0].rstrip(";"))
                concentration = float(parts[1])

                if not math.isfinite(concentration):
                    raise ValueError("Konsentrasi bukan angka finite")

                features = {}

                # Membaca 128 fitur sensor
                for item in parts[2:]:
                    index_text, value_text = item.split(":", 1)

                    index = int(index_text)
                    value = float(value_text)

                    if index in features:
                        raise ValueError(f"Indeks fitur duplikat: {index}")

                    if not math.isfinite(value):
                        raise ValueError(f"Nilai fitur tidak finite: {index}")

                    features[index] = value

                expected_indices = set(range(1, EXPECTED_FEATURES + 1))

                if set(features.keys()) != expected_indices:
                    raise ValueError("Indeks fitur tidak lengkap atau tidak sesuai")

                # Jika lolos semua pemeriksaan
                valid_rows += 1
                class_counts[str(class_code)] += 1
                concentrations[class_code].append(concentration)
                feature_counts[len(features)] += 1

            except Exception as error:
                invalid_rows += 1

                if len(error_examples) < 10:
                    error_examples.append({
                        "line": line_number,
                        "reason": str(error)
                    })

    concentration_summary = {}

    for class_code, values in concentrations.items():
        concentration_summary[str(class_code)] = {
            "minimum": min(values),
            "maximum": max(values),
            "average": sum(values) / len(values),
            "count": len(values)
        }

    return {
        "batch": file_path.stem,
        "total_lines": total_lines,
        "valid_rows": valid_rows,
        "invalid_rows": invalid_rows,
        "class_distribution": dict(class_counts),
        "feature_distribution": dict(feature_counts),
        "concentration_summary": concentration_summary,
        "error_examples": error_examples
    }


# ==================================================
# PROGRAM UTAMA
# ==================================================

def main():
    RESULT_DIR.mkdir(parents=True, exist_ok=True)

    batch_files = sorted(
        RAW_DIR.glob("batch*.dat"),
        key=lambda path: int(path.stem.replace("batch", ""))
    )

    if not batch_files:
        print("ERROR: File batch tidak ditemukan.")
        print(f"Periksa folder: {RAW_DIR}")
        return

    print("=" * 55)
    print("AUDIT DATASET D2 - GAS SENSOR ARRAY DRIFT")
    print("=" * 55)

    results = []

    for file_path in batch_files:
        print(f"Memeriksa {file_path.name} ...")
        result = audit_batch(file_path)
        results.append(result)

    # ==================================================
    # REKAP TOTAL
    # ==================================================

    total_lines = sum(r["total_lines"] for r in results)
    total_valid = sum(r["valid_rows"] for r in results)
    total_invalid = sum(r["invalid_rows"] for r in results)

    total_classes = Counter()

    for result in results:
        total_classes.update(result["class_distribution"])

    summary = {
        "dataset": "Gas Sensor Array Drift Dataset at Different Concentrations",
        "number_of_batches": len(results),
        "expected_features": EXPECTED_FEATURES,
        "total_lines": total_lines,
        "total_valid_rows": total_valid,
        "total_invalid_rows": total_invalid,
        "class_distribution": dict(total_classes),
        "batch_results": results
    }

    # Simpan laporan JSON
    json_path = RESULT_DIR / "audit_dataset.json"

    with json_path.open("w", encoding="utf-8") as file:
        json.dump(summary, file, indent=4, ensure_ascii=False)

    # Simpan rekap batch CSV
    csv_path = RESULT_DIR / "distribusi_batch.csv"

    with csv_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow([
            "batch",
            "total_lines",
            "valid_rows",
            "invalid_rows"
        ])

        for result in results:
            writer.writerow([
                result["batch"],
                result["total_lines"],
                result["valid_rows"],
                result["invalid_rows"]
            ])

    # Simpan distribusi kelas CSV
    class_csv_path = RESULT_DIR / "distribusi_kelas.csv"

    with class_csv_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["class_code", "sample_count"])

        for class_code, count in sorted(total_classes.items()):
            writer.writerow([class_code, count])

    # ==================================================
    # TAMPILKAN HASIL
    # ==================================================

    print("\n" + "=" * 55)
    print("HASIL AUDIT DATASET")
    print("=" * 55)

    print(f"Jumlah batch       : {len(results)}")
    print(f"Total baris        : {total_lines}")
    print(f"Baris valid        : {total_valid}")
    print(f"Baris tidak valid  : {total_invalid}")

    print("\nJumlah sampel per batch:")

    for result in results:
        print(
            f"{result['batch']:10} | "
            f"Total: {result['total_lines']:5} | "
            f"Valid: {result['valid_rows']:5} | "
            f"Invalid: {result['invalid_rows']:5}"
        )

    print("\nDistribusi kelas:")

    for class_code, count in sorted(total_classes.items()):
        print(f"Kelas {class_code}: {count} sampel")

    print("\nFile hasil berhasil disimpan:")
    print(json_path)
    print(csv_path)
    print(class_csv_path)


if __name__ == "__main__":
    main()