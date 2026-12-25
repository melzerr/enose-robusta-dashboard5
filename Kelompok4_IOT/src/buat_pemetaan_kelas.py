
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "hasil"

mapping = {
    1: "Ethanol",
    2: "Ethylene",
    3: "Ammonia",
    4: "Acetaldehyde",
    5: "Acetone",
    6: "Toluene"
}

rows = []

for code, gas_name in mapping.items():
    rows.append({
        "class_code": code,
        "gas_name": gas_name
    })

df = pd.DataFrame(rows)

output_file = OUTPUT_DIR / "pemetaan_kelas.csv"
df.to_csv(output_file, index=False)

print("===== PEMETAAN KELAS D2 =====")
print(df.to_string(index=False))
print("\nFile disimpan:", output_file)
