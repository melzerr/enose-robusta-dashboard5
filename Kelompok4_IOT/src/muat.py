
from pathlib import Path
import yaml
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "konfigurasi.yaml"


def baca_konfigurasi():
    with open(CONFIG_PATH, "r", encoding="utf-8") as file:
        return yaml.safe_load(file)


def baca_batch(file_path, batch, jumlah_fitur):
    data = []

    with open(file_path, "r", encoding="utf-8") as file:
        for nomor_baris, baris in enumerate(file, start=1):
            baris = baris.strip()

            if not baris:
                continue

            bagian = baris.split()
            kelas_konsentrasi = bagian[0].split(";")

            if len(kelas_konsentrasi) != 2:
                raise ValueError(
                    f"Format kelas/konsentrasi salah pada {file_path}, "
                    f"baris {nomor_baris}"
                )

            kelas = int(kelas_konsentrasi[0])
            konsentrasi = float(kelas_konsentrasi[1])

            fitur = np.zeros(jumlah_fitur, dtype=float)

            for item in bagian[1:]:
                indeks, nilai = item.split(":")
                indeks = int(indeks) - 1

                if not 0 <= indeks < jumlah_fitur:
                    raise ValueError(
                        f"Indeks fitur tidak valid pada baris {nomor_baris}"
                    )

                fitur[indeks] = float(nilai)

            if len(bagian) - 1 != jumlah_fitur:
                raise ValueError(
                    f"Jumlah fitur tidak sesuai pada {file_path}, "
                    f"baris {nomor_baris}"
                )

            data.append({
                "class_code": kelas,
                "concentration_ppmv": konsentrasi,
                "batch": batch,
                **{
                    f"feature_{i+1}": fitur[i]
                    for i in range(jumlah_fitur)
                }
            })

    return data


def muat_dataset():
    config = baca_konfigurasi()
    pengaturan = config["data"]

    folder_raw = ROOT / pengaturan["raw_directory"]
    jumlah_batch = pengaturan["number_of_batches"]
    jumlah_fitur = pengaturan["number_of_features"]
    pola_file = pengaturan["file_pattern"]

    seluruh_data = []
    ringkasan = []

    for batch in range(1, jumlah_batch + 1):
        nama_file = pola_file.format(batch=batch)
        lokasi_file = folder_raw / nama_file

        if not lokasi_file.exists():
            raise FileNotFoundError(f"File tidak ditemukan: {lokasi_file}")

        data_batch = baca_batch(
            lokasi_file,
            batch,
            jumlah_fitur
        )

        seluruh_data.extend(data_batch)

        ringkasan.append({
            "batch": batch,
            "jumlah_data": len(data_batch)
        })

        print(f"Batch {batch}: {len(data_batch)} baris berhasil dibaca")

    df = pd.DataFrame(seluruh_data)

    print("\n=== RINGKASAN DATASET ===")
    print(f"Total data       : {len(df)}")
    print(f"Jumlah batch     : {df['batch'].nunique()}")
    print(f"Jumlah kelas     : {df['class_code'].nunique()}")
    print(f"Jumlah fitur     : {jumlah_fitur}")

    print("\n=== DISTRIBUSI KELAS ===")
    print(df["class_code"].value_counts().sort_index())

    print("\n=== DISTRIBUSI BATCH ===")
    print(df["batch"].value_counts().sort_index())

    hasil_dir = ROOT / "hasil"
    hasil_dir.mkdir(exist_ok=True)

    pd.DataFrame(ringkasan).to_csv(
        hasil_dir / "ringkasan_pembacaan.csv",
        index=False
    )

    return df


if __name__ == "__main__":
    dataset = muat_dataset()
