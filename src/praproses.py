#!/usr/bin/env python3
"""
src/praproses.py — Pra-pemrosesan Bebas Kebocoran Data (Bagian 5.3.2 & Tabel 6.1)
Parameter penskalaan (mean, std) WAJIB dihitung HANYA pada lipatan latih (fit_train),
lalu diterapkan ke lipatan uji (transform). Dilengkapi uji unit T-VAL-03.
"""

import argparse
import numpy as np


class FoldStandardScaler:
    """StandardScaler terisolasi per lipatan (mencegah kebocoran penskalaan T-VAL-03)."""

    def __init__(self, eps: float = 1e-8):
        self.eps = eps
        self.mean_: np.ndarray | None = None
        self.std_: np.ndarray | None = None

    def fit_train(self, X_train: np.ndarray) -> "FoldStandardScaler":
        X_train = np.asarray(X_train, dtype=np.float64)
        self.mean_ = X_train.mean(axis=0)
        std = X_train.std(axis=0, ddof=0)
        std[std < self.eps] = 1.0
        self.std_ = std
        return self

    def transform(self, X: np.ndarray) -> np.ndarray:
        if self.mean_ is None or self.std_ is None:
            raise RuntimeError("Scaler belum dipasang pada data latih (panggil fit_train dulu).")
        return (np.asarray(X, dtype=np.float64) - self.mean_) / self.std_

    def fit_transform_train(self, X_train: np.ndarray) -> np.ndarray:
        return self.fit_train(X_train).transform(X_train)


def run_unit_test_t_val_03() -> None:
    """Uji unit T-VAL-03: membuktikan parameter penskalaan tidak dipengaruhi data uji."""
    rng = np.random.default_rng(20262027)
    X_train = rng.normal(loc=10.0, scale=2.0, size=(80, 16))
    X_test_a = rng.normal(loc=10.0, scale=2.0, size=(20, 16))
    X_test_b = rng.normal(loc=9999.0, scale=500.0, size=(20, 16))  # ekstrem berbeda

    sc_a = FoldStandardScaler().fit_train(X_train)
    sc_b = FoldStandardScaler().fit_train(X_train)

    _ = sc_a.transform(X_test_a)
    _ = sc_b.transform(X_test_b)

    assert np.allclose(sc_a.mean_, sc_b.mean_, atol=0.0), "Kebocoran terdeteksi pada mean!"
    assert np.allclose(sc_a.std_, sc_b.std_, atol=0.0), "Kebocoran terdeteksi pada std!"
    assert np.allclose(sc_a.mean_, X_train.mean(axis=0), atol=1e-12)
    print("[LULUS] T-VAL-03: FoldStandardScaler hanya menghitung mean/std dari lipatan latih.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Uji unit pencegahan kebocoran penskalaan (T-VAL-03)")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        run_unit_test_t_val_03()
