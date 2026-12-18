//! Modul Inferensi Kuantisasi Int8 Terpisah (no_std, Bebas Jaringan)
//! Memenuhi Gambar 7.1, Bagian 7.3, 7.4, & 7.5:
//! - Tidak memanggil modul Wi-Fi/MQTT sehingga kesetaraan terhadap Python dapat diuji offline lewat serial.
//! - Menerima bobot int8 simetris hasil bangkitan otomatis `tools/ekspor_bobot.py`.

/// Hasil inferensi int8 terkuantisasi di papan ESP32-S3
#[derive(Debug, Clone, Copy)]
pub struct QuantizedInferenceOutput<const C: usize> {
    pub label_idx: usize,
    pub skor: [f32; C],
    pub skor_maks: f32,
}

/// Inferensi linier terkuantisasi int8 simetris (zero heap allocation, deterministik)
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

    // Softmax numerik stabil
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
        let e = libm::expf(logits[j] - max_l);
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

/// Pemeriksaan kesetaraan satu vektor acuan (dipakai pada SELF_TEST OTA Bagian B.4 & uji 100 vektor Bagian 7.4)
pub fn verifikasi_vektor_acuan<const F: usize, const C: usize>(
    masukan: &[f32; F],
    label_acuan: usize,
    skor_acuan: f32,
    ambang_selisih: f32,
    fitur_rerata: &[f32; F],
    fitur_skala: &[f32; F],
    bobot_q: &[[i8; F]; C],
    bobot_skala: f32,
    bias: &[f32; C],
) -> (bool, f32, usize) {
    let out = inferensi_int8(masukan, fitur_rerata, fitur_skala, bobot_q, bobot_skala, bias);
    let selisih = libm::fabsf(out.skor_maks - skor_acuan);
    let lulus = (out.label_idx == label_acuan) && (selisih <= ambang_selisih);
    (lulus, selisih, out.label_idx)
}
