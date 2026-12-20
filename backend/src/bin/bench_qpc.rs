//! Benchmark Q-PC (Quantized Rust Inference on PC)
//! Menjalankan kernel inferensi int8 yang PERSIS SAMA dengan firmware ESP32-S3 (`esp32/src/tinyml/quantized_iot5.rs`)
//! pada PC Windows (release build, `std::hint::black_box`, 500 warm-up + 10.000 iterasi terukur).

use std::hint::black_box;
use std::time::Instant;

mod model_iot5 {
    include!("../../../esp32/src/model_iot5.rs");
}

mod vektor_acuan_iot5 {
    include!("../../../esp32/src/vektor_acuan_iot5.rs");
}

#[derive(Debug, Clone, Copy)]
pub struct QuantizedInferenceOutput<const C: usize> {
    pub label_idx: usize,
    pub skor: [f32; C],
    pub skor_maks: f32,
}

#[inline(never)]
pub fn inferensi_int8<const F: usize, const C: usize>(
    masukan: &[f32; F],
    fitur_rerata: &[f32; F],
    fitur_skala: &[f32; F],
    bobot_q: &[[i8; F]; C],
    bobot_skala: f32,
    bias: &[f32; C],
) -> QuantizedInferenceOutput<C> {
    let mut logits = [0.0f32; C];
    let mut c = 0;
    while c < C {
        let mut sum = 0.0f32;
        let mut f = 0;
        while f < F {
            let x_norm = (masukan[f] - fitur_rerata[f]) / fitur_skala[f];
            sum += x_norm * (bobot_q[c][f] as f32);
            f += 1;
        }
        logits[c] = sum * bobot_skala + bias[c];
        c += 1;
    }

    let mut max_l = logits[0];
    let mut i = 1;
    while i < C {
        if logits[i] > max_l {
            max_l = logits[i];
        }
        i += 1;
    }

    let mut skor = [0.0f32; C];
    let mut total = 0.0f32;
    let mut j = 0;
    while j < C {
        let e = (logits[j] - max_l).exp();
        skor[j] = e;
        total += e;
        j += 1;
    }

    let mut best_idx = 0usize;
    let mut best_val = -1.0f32;
    let mut k = 0;
    while k < C {
        if total > 0.0 {
            skor[k] /= total;
        }
        if skor[k] > best_val {
            best_val = skor[k];
            best_idx = k;
        }
        k += 1;
    }

    QuantizedInferenceOutput {
        label_idx: best_idx,
        skor,
        skor_maks: best_val,
    }
}

fn percentile_sorted(sorted: &[f64], p: f64) -> f64 {
    if sorted.is_empty() {
        return 0.0;
    }
    let idx = (p / 100.0) * ((sorted.len() - 1) as f64);
    let lo = idx.floor() as usize;
    let hi = idx.ceil() as usize;
    if lo == hi {
        sorted[lo]
    } else {
        let frac = idx - (lo as f64);
        sorted[lo] * (1.0 - frac) + sorted[hi] * frac
    }
}

fn bench_single_vector(vec_in: &[f32; model_iot5::JUMLAH_FITUR]) -> serde_json::Value {
    let warmups = 500usize;
    let n = 10_000usize;
    let mut checksum = 0.0f64;

    for _ in 0..warmups {
        let out = inferensi_int8(
            black_box(vec_in),
            black_box(&model_iot5::FITUR_RERATA),
            black_box(&model_iot5::FITUR_SKALA),
            black_box(&model_iot5::BOBOT_Q),
            black_box(model_iot5::BOBOT_SKALA),
            black_box(&model_iot5::BIAS),
        );
        checksum += black_box(out.skor_maks as f64);
    }

    let mut times_us = Vec::with_capacity(n);
    for _ in 0..n {
        let t0 = Instant::now();
        let out = inferensi_int8(
            black_box(vec_in),
            black_box(&model_iot5::FITUR_RERATA),
            black_box(&model_iot5::FITUR_SKALA),
            black_box(&model_iot5::BOBOT_Q),
            black_box(model_iot5::BOBOT_SKALA),
            black_box(&model_iot5::BIAS),
        );
        let dt_us = t0.elapsed().as_nanos() as f64 / 1000.0;
        checksum += black_box(out.skor_maks as f64);
        times_us.push(dt_us);
    }

    let mean = times_us.iter().sum::<f64>() / (n as f64);
    let var = times_us.iter().map(|t| (t - mean).powi(2)).sum::<f64>() / (n as f64);
    let std_dev = var.sqrt();
    let mut sorted = times_us.clone();
    sorted.sort_by(|a, b| a.partial_cmp(b).unwrap());
    let min_v = sorted[0];
    let med_v = percentile_sorted(&sorted, 50.0);
    let p95_v = percentile_sorted(&sorted, 95.0);
    let p99_v = percentile_sorted(&sorted, 99.0);
    let max_v = sorted[sorted.len() - 1];
    let throughput = if mean > 0.0 { 1_000_000.0 / mean } else { 0.0 };

    serde_json::json!({
        "warmups": warmups,
        "iterations": n,
        "min_us": (min_v * 1000.0).round() / 1000.0,
        "mean_us": (mean * 1000.0).round() / 1000.0,
        "median_us": (med_v * 1000.0).round() / 1000.0,
        "p95_us": (p95_v * 1000.0).round() / 1000.0,
        "p99_us": (p99_v * 1000.0).round() / 1000.0,
        "max_us": (max_v * 1000.0).round() / 1000.0,
        "std_us": (std_dev * 1000.0).round() / 1000.0,
        "predictions_per_sec": (throughput * 10.0).round() / 10.0,
        "accumulator_guard": checksum
    })
}

fn main() {
    let mut per_vec = Vec::with_capacity(vektor_acuan_iot5::JUMLAH_VEKTOR_ACUAN);
    for idx in 0..vektor_acuan_iot5::JUMLAH_VEKTOR_ACUAN {
        let (idx_uji, batch, label_asli, pred_py, skor_py) = vektor_acuan_iot5::META_VEKTOR_ACUAN[idx];
        let out = inferensi_int8(
            &vektor_acuan_iot5::VEKTOR_UJI_ACUAN[idx],
            &model_iot5::FITUR_RERATA,
            &model_iot5::FITUR_SKALA,
            &model_iot5::BOBOT_Q,
            model_iot5::BOBOT_SKALA,
            &model_iot5::BIAS,
        );
        per_vec.push(serde_json::json!({
            "no": idx + 1,
            "idx_uji": idx_uji,
            "batch": batch,
            "label_asli": label_asli,
            "pred_fpc": pred_py,
            "skor_fpc": skor_py,
            "pred_qpc": out.label_idx,
            "skor_qpc": out.skor_maks,
            "skor_all_qpc": out.skor,
        }));
    }

    // Ukur timing pada 2 vektor representatif (Vektor #1 Batch 8 Asetaldehida & Vektor #14 Batch 8 Etanol)
    let timing_case_a = bench_single_vector(&vektor_acuan_iot5::VEKTOR_UJI_ACUAN[0]);
    let timing_case_b = bench_single_vector(&vektor_acuan_iot5::VEKTOR_UJI_ACUAN[13]);

    let result = serde_json::json!({
        "engine": "Q-PC (Rust release x86_64-pc-windows-msvc, shared quantized_iot5 core)",
        "jumlah_fitur": model_iot5::JUMLAH_FITUR,
        "jumlah_kelas": model_iot5::JUMLAH_KELAS,
        "bobot_byte": model_iot5::JUMLAH_FITUR * model_iot5::JUMLAH_KELAS,
        "bobot_skala": model_iot5::BOBOT_SKALA,
        "timing_vec_0_idx0": timing_case_a,
        "timing_vec_13_idx250": timing_case_b,
        "vectors": per_vec
    });

    println!("{}", serde_json::to_string_pretty(&result).unwrap());
}
