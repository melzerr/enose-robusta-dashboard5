
import json
from pathlib import Path

import pandas as pd
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    f1_score,
    balanced_accuracy_score,
    accuracy_score,
    confusion_matrix,
    precision_recall_fscore_support
)

from muat import muat_dataset


ROOT = Path(__file__).resolve().parent.parent
MANIFEST_PATH = ROOT / "hasil" / "manifes_uji.json"
OUTPUT_DIR = ROOT / "hasil"

OUTPUT_DIR.mkdir(exist_ok=True)

LABELS = [1, 2, 3, 4, 5, 6]

CLASS_NAMES = {
    1: "Ethanol",
    2: "Ethylene",
    3: "Ammonia",
    4: "Acetaldehyde",
    5: "Acetone",
    6: "Toluene"
}


def latih_baseline():

    print("Membaca dataset D2...")
    df = muat_dataset()

    with open(MANIFEST_PATH, "r", encoding="utf-8") as file:
        manifest = json.load(file)

    feature_columns = [
        col for col in df.columns if col.startswith("feature_")
    ]

    X = df[feature_columns]
    y = df["class_code"]
    batch = df["batch"]

    hasil_fold = []
    hasil_per_kelas = []
    confusion_total = None

    seluruh_y_true = []
    seluruh_y_pred = []

    for fold in manifest["folds"]:

        nomor_fold = fold["fold"]

        train_batches = [
            int(b.replace("batch", ""))
            for b in fold["train_batches"]
        ]

        test_batch = int(
            fold["test_batch"].replace("batch", "")
        )

        indeks_train = batch.isin(train_batches)
        indeks_test = batch == test_batch

        X_train = X.loc[indeks_train]
        y_train = y.loc[indeks_train]

        X_test = X.loc[indeks_test]
        y_test = y.loc[indeks_test]

        model = Pipeline([
            ("scaler", StandardScaler()),
            ("classifier", LogisticRegression(
                solver="lbfgs",
                max_iter=2000,
                C=1.0,
                random_state=42
            ))
        ])

        model.fit(X_train, y_train)

        prediksi = model.predict(X_test)

        seluruh_y_true.extend(y_test.tolist())
        seluruh_y_pred.extend(prediksi.tolist())

        macro_f1 = f1_score(
            y_test,
            prediksi,
            labels=LABELS,
            average="macro",
            zero_division=0
        )

        balanced_acc = balanced_accuracy_score(
            y_test, prediksi
        )

        accuracy = accuracy_score(
            y_test, prediksi
        )

        cm = confusion_matrix(
            y_test,
            prediksi,
            labels=LABELS
        )

        if confusion_total is None:
            confusion_total = cm
        else:
            confusion_total += cm

        hasil_fold.append({
            "fold": nomor_fold,
            "train_batches": ",".join(map(str, train_batches)),
            "test_batch": test_batch,
            "batch_distance": fold["batch_distance"],
            "month_distance": fold["month_distance"],
            "train_samples": len(X_train),
            "test_samples": len(X_test),
            "macro_f1": macro_f1,
            "balanced_accuracy": balanced_acc,
            "accuracy": accuracy
        })

        precision, recall, f1, support = (
            precision_recall_fscore_support(
                y_test,
                prediksi,
                labels=LABELS,
                zero_division=0
            )
        )

        for i, label in enumerate(LABELS):
            hasil_per_kelas.append({
                "fold": nomor_fold,
                "test_batch": test_batch,
                "class_code": label,
                "class_name": CLASS_NAMES[label],
                "precision": precision[i],
                "recall": recall[i],
                "f1_score": f1[i],
                "support": support[i]
            })

        print(f"\nFold {nomor_fold}")
        print(f"Testing batch      : B{test_batch}")
        print(f"Training samples   : {len(X_train)}")
        print(f"Testing samples    : {len(X_test)}")
        print(f"Macro-F1           : {macro_f1:.4f}")
        print(f"Balanced Accuracy  : {balanced_acc:.4f}")
        print(f"Accuracy           : {accuracy:.4f}")

    # Simpan hasil evaluasi setiap fold
    hasil_df = pd.DataFrame(hasil_fold)

    hasil_df.to_csv(
        OUTPUT_DIR / "hasil_baseline_per_fold.csv",
        index=False
    )

    # Simpan precision dan recall setiap kelas pada setiap fold
    per_kelas_df = pd.DataFrame(hasil_per_kelas)

    per_kelas_df.to_csv(
        OUTPUT_DIR / "hasil_precision_recall_per_fold.csv",
        index=False
    )

    # Simpan confusion matrix gabungan
    pd.DataFrame(
        confusion_total,
        index=[f"Actual_{i}" for i in LABELS],
        columns=[f"Predicted_{i}" for i in LABELS]
    ).to_csv(
        OUTPUT_DIR / "confusion_matrix_baseline.csv"
    )

    # Evaluasi gabungan seluruh data pengujian
    precision, recall, f1, support = (
        precision_recall_fscore_support(
            seluruh_y_true,
            seluruh_y_pred,
            labels=LABELS,
            zero_division=0
        )
    )

    hasil_gabungan = []

    for i, label in enumerate(LABELS):
        hasil_gabungan.append({
            "class_code": label,
            "class_name": CLASS_NAMES[label],
            "precision": precision[i],
            "recall": recall[i],
            "f1_score": f1[i],
            "support": support[i]
        })

    pd.DataFrame(hasil_gabungan).to_csv(
        OUTPUT_DIR / "hasil_precision_recall_gabungan.csv",
        index=False
    )

    print("\n=== RATA-RATA BASELINE PER FOLD ===")
    print(
        hasil_df[
            ["macro_f1", "balanced_accuracy", "accuracy"]
        ].mean().round(4)
    )

    print("\n=== PRECISION DAN RECALL GABUNGAN ===")
    print(
        pd.DataFrame(hasil_gabungan).round(4).to_string(index=False)
    )

    print("\nSemua hasil berhasil disimpan di folder hasil/")


if __name__ == "__main__":
    latih_baseline()
