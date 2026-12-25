
import json
from pathlib import Path

import joblib
import pandas as pd

from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression

from muat import muat_dataset


ROOT = Path(__file__).resolve().parent.parent

MODEL_DIR = ROOT / "hasil" / "model"
MODEL_DIR.mkdir(parents=True, exist_ok=True)

print("Membaca dataset D2...")
df = muat_dataset()

feature_columns = [
    col for col in df.columns if col.startswith("feature_")
]

X = df[feature_columns]
y = df["class_code"]

print("\nMelatih model final...")

model_final = Pipeline([
    ("scaler", StandardScaler()),
    ("classifier", LogisticRegression(
        solver="lbfgs",
        max_iter=2000,
        C=1.0,
        random_state=42
    ))
])

model_final.fit(X, y)

# Simpan model
joblib.dump(
    model_final,
    MODEL_DIR / "logistic_regression_final.joblib"
)

# Simpan metadata model
metadata = {
    "model": "Logistic Regression",
    "dataset": "D2 - Gas Sensor Array Drift Dataset",
    "task": "P2",
    "number_of_samples": len(df),
    "number_of_features": len(feature_columns),
    "number_of_classes": int(y.nunique()),
    "class_mapping": {
        "1": "Ethanol",
        "2": "Ethylene",
        "3": "Ammonia",
        "4": "Acetaldehyde",
        "5": "Acetone",
        "6": "Toluene"
    },
    "preprocessing": "StandardScaler",
    "training_data": "All 10 batches",
    "evaluation_protocol": "Forward Leave-One-Batch-Out"
}

with open(
    MODEL_DIR / "metadata_model.json",
    "w",
    encoding="utf-8"
) as file:
    json.dump(metadata, file, indent=4)

print("\nMODEL FINAL BERHASIL DISIMPAN")
print(f"Jumlah sampel  : {len(df)}")
print(f"Jumlah fitur   : {len(feature_columns)}")
print(f"Jumlah kelas   : {y.nunique()}")
print(f"Lokasi model   : {MODEL_DIR}")
