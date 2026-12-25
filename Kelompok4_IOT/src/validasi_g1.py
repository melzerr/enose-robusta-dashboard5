
import json
from pathlib import Path
from muat import muat_dataset

ROOT = Path(__file__).resolve().parent.parent
MANIFEST_PATH = ROOT / "hasil" / "manifes_uji.json"


def validasi():
    df = muat_dataset()

    with open(MANIFEST_PATH, "r", encoding="utf-8") as file:
        manifest = json.load(file)

    assert len(df) == manifest["total_samples"], \
        "Total sampel tidak sesuai!"

    jumlah_batch = df["batch"].value_counts().to_dict()

    for batch in range(1, 11):
        nama_batch = f"batch{batch}"
        jumlah_manifest = manifest["batch_sample_counts"][nama_batch]
        jumlah_data = jumlah_batch.get(batch, 0)

        assert jumlah_data == jumlah_manifest, \
            f"Jumlah data {nama_batch} tidak sesuai!"

    assert len(manifest["folds"]) == 9, \
        "Jumlah fold tidak sesuai!"

    for fold in manifest["folds"]:
        test_batch = int(fold["test_batch"].replace("batch", ""))
        train_batches = [
            int(b.replace("batch", ""))
            for b in fold["train_batches"]
        ]

        assert train_batches == list(range(1, test_batch)), \
            f"Urutan training salah pada fold {fold['fold']}!"

        assert fold["test_sample_count"] == jumlah_batch[test_batch], \
            f"Jumlah data pengujian salah pada fold {fold['fold']}!"

    print("\n=== VALIDASI G1 ===")
    print("Total sampel        : SESUAI")
    print("Jumlah batch        : SESUAI")
    print("Jumlah fold         : SESUAI")
    print("Jumlah data per batch: SESUAI")
    print("Urutan train-test   : SESUAI")
    print("\nG1 VALIDATION BERHASIL")


if __name__ == "__main__":
    validasi()
