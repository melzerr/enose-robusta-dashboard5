
from pathlib import Path
import json
import hashlib

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "Data" / "Raw"
OUTPUT_DIR = ROOT / "hasil"
OUTPUT_DIR.mkdir(exist_ok=True)

# Bulan pengambilan data berdasarkan dokumentasi D2
batch_months = {
    1: [1, 2],
    2: [3, 4, 8, 9, 10],
    3: [11, 12, 13],
    4: [14, 15],
    5: [16],
    6: [17, 18, 19, 20],
    7: [21],
    8: [22, 23],
    9: [24, 30],
    10: [36]
}

# Menghitung jumlah sampel per batch
batch_counts = {}

for batch_number in range(1, 11):
    file_path = RAW_DIR / f"batch{batch_number}.dat"

    if not file_path.exists():
        raise FileNotFoundError(file_path)

    with file_path.open("r", encoding="utf-8") as file:
        batch_counts[batch_number] = sum(
            1 for line in file if line.strip()
        )

# Membuat sembilan fold
folds = []

for test_batch in range(2, 11):
    train_batches = list(range(1, test_batch))

    train_months = sorted({
        month
        for batch in train_batches
        for month in batch_months[batch]
    })

    test_months = batch_months[test_batch]

    folds.append({
        "fold": test_batch - 1,
        "train_batches": [
            f"batch{i}" for i in train_batches
        ],
        "test_batch": f"batch{test_batch}",
        "train_sample_count": sum(
            batch_counts[i] for i in train_batches
        ),
        "test_sample_count": batch_counts[test_batch],
        "train_months": train_months,
        "test_months": test_months,
        "batch_distance": 1,
        "month_distance": min(test_months) - max(train_months)
    })

manifest = {
    "dataset": "D2 - Gas Sensor Array Drift Dataset",
    "total_samples": sum(batch_counts.values()),
    "number_of_batches": 10,
    "split_strategy": "Forward Leave-One-Batch-Out",
    "number_of_folds": len(folds),
    "random_split": False,
    "batch_sample_counts": {
        f"batch{k}": v for k, v in batch_counts.items()
    },
    "folds": folds
}

output_file = OUTPUT_DIR / "manifes_uji.json"

with output_file.open("w", encoding="utf-8") as file:
    json.dump(manifest, file, indent=4)

# Membuat SHA-256 manifest
sha256 = hashlib.sha256(
    output_file.read_bytes()
).hexdigest()

checksum_file = OUTPUT_DIR / "manifes_uji.sha256"

checksum_file.write_text(
    f"{sha256}  manifes_uji.json\n",
    encoding="utf-8"
)

print("===== MANIFEST PENGUJIAN =====")
print("Total sampel:", manifest["total_samples"])
print("Jumlah fold:", manifest["number_of_folds"])

for fold in folds:
    print(
        f"Fold {fold['fold']}: "
        f"Train {fold['train_batches']} -> "
        f"Test {fold['test_batch']} | "
        f"Train: {fold['train_sample_count']} | "
        f"Test: {fold['test_sample_count']} | "
        f"Jarak bulan: {fold['month_distance']}"
    )

print("\nManifest:", output_file)
print("Checksum:", checksum_file)
