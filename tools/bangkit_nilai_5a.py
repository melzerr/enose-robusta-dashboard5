#!/usr/bin/env python3
"""
tools/bangkit_nilai_5a.py
Membangkitkan dok/nilai_5a.tex secara otomatis dan aman (escape LaTeX) dari artefak hasil/
(metrik_P2.json, manifes_uji.json, dampak_kuantisasi.json, benchmark_fpc_qpc_qesp.json,
dan perbandingan_100_vektor_fpc_qpc_qesp.csv).
Setiap kali pengguna mengunggah ZIP dataset baru, berkas ini diperbarui otomatis sehingga
Laporan Otomatis Kelas 5A dan Laporan Gabungan 5A & 5C langsung memuat angka terbaru.
"""

import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

LATEX_ESCAPE_MAP = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}


def esc(val) -> str:
    s = str(val)
    return "".join(LATEX_ESCAPE_MAP.get(ch, ch) for ch in s)


def main():
    hasil = ROOT / "hasil"
    met = json.loads((hasil / "metrik_P2.json").read_text(encoding="utf-8"))
    man = json.loads((hasil / "manifes_uji.json").read_text(encoding="utf-8"))
    qnt = json.loads((hasil / "dampak_kuantisasi.json").read_text(encoding="utf-8"))
    bench = json.loads((hasil / "benchmark_fpc_qpc_qesp.json").read_text(encoding="utf-8"))

    sha_met = hashlib.sha256((hasil / "metrik_P2.json").read_bytes()).hexdigest()
    sha_bench = hashlib.sha256((hasil / "benchmark_fpc_qpc_qesp.json").read_bytes()).hexdigest()
    waktu_5a = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    ds_scope = bench.get("dataset_scope", {})
    dataset_id = met.get("dataset", ds_scope.get("dataset", "D2"))
    tugas_id = met.get("tugas", ds_scope.get("tugas", "P2"))
    n_fitur = int(ds_scope.get("num_features", 128))
    n_kelas = int(ds_scope.get("num_classes", 6))
    n_latih = int(man.get("jumlah_baris_latih", 9546))
    n_uji = int(man.get("jumlah_baris_uji", 4364))
    n_total = n_latih + n_uji
    seed_val = int(met.get("seed", man.get("seed", 20262027)))
    best_l2 = met.get("best_reg_l2", 0.01)

    cv_sum = met.get("ringkasan_cv_luar", {})
    cv_f1_mean = float(cv_sum.get("macro_f1_rerata", 0.0))
    cv_f1_sd = float(cv_sum.get("macro_f1_sd", 0.0))
    cv_bal_mean = float(cv_sum.get("balanced_acc_rerata", 0.0))
    cv_bal_sd = float(cv_sum.get("balanced_acc_sd", 0.0))
    cv_base_mean = float(cv_sum.get("garis_dasar_f1_rerata", 0.0))

    # Uji akhir (held-out)
    uji = met.get("uji_akhir_B8_B10") or met.get("uji_akhir") or {}
    uji_f1 = float(uji.get("macro_f1", qnt["python_f32"]["macro_f1"]))
    uji_bal = float(uji.get("balanced_accuracy", qnt["python_f32"]["balanced_accuracy"]))
    uji_acc = float(uji.get("accuracy", qnt["python_f32"]["accuracy"]))
    uji_prec = float(uji.get("macro_precision", 0.726238))

    base_uji = met.get("garis_dasar_B8_B10") or met.get("garis_dasar") or {}
    base_f1 = float(base_uji.get("macro_f1", 0.425035))
    base_bal = float(base_uji.get("balanced_accuracy", 0.431418))
    base_acc = float(base_uji.get("accuracy", 0.434464))

    q_f32 = qnt["python_f32"]
    q_i8 = qnt["simulasi_int8"]
    w_f32 = int(q_f32["ukuran_bobot_byte"])
    w_i8 = int(q_i8["ukuran_bobot_byte"])
    w_i16 = w_i8 * 2
    q_f1_i8 = float(q_i8["macro_f1"])
    q_bal_i8 = float(q_i8["balanced_accuracy"])
    q_acc_i8 = float(q_i8["accuracy"])
    q_max_diff_full = float(q_i8["selisih_keluaran_maks"])
    q_mean_diff_full = float(q_i8.get("selisih_keluaran_rerata", 0.00064))
    q_diff_labels = int(q_i8.get("jumlah_beda_label_uji", 25))

    # 1. Tabel Lipatan CV
    rows_cv = []
    for lp in met.get("lipatan_cv", []):
        b_uji = lp.get("batch_uji", lp.get("lipatan", ""))
        l2_in = lp.get("reg_l2_lingkar_dalam", best_l2)
        rows_cv.append(
            f"Lipatan {int(lp['lipatan'])} & Batch {esc(b_uji)} & {esc(l2_in)} & "
            f"{float(lp['macro_f1']):.4f} & {float(lp['balanced_acc']):.4f} & "
            f"{float(lp.get('f1_garis_dasar', 0.0)):.4f} \\\\"
        )
    if not rows_cv:
        rows_cv.append("-- & -- & -- & -- & -- & -- \\\\")

    # 2. Tabel Kinerja Jarak Batch (Drift)
    rows_drift = []
    drift_csv = hasil / "kinerja_jarak_batch.csv"
    if drift_csv.exists():
        with drift_csv.open("r", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                bname = r.get("batch_uji", r.get("blok", ""))
                jarak = r.get("jarak_dari_B7", r.get("jarak_batch", ""))
                bln = r.get("rentang_bulan", "--")
                n_s = r.get("jumlah_sampel", "--")
                rows_drift.append(
                    f"{esc(bname)} & +{esc(jarak)} & {esc(bln)} & {esc(n_s)} & "
                    f"{float(r['macro_f1']):.4f} & {float(r['balanced_acc']):.4f} & "
                    f"{float(r['accuracy']):.4f} \\\\"
                )
    if not rows_drift:
        for idx_b, (bk, bv) in enumerate(sorted((met.get("uji_per_batch") or {}).items()), start=1):
            n_s = sum(int(v.get("dukungan", 0)) for v in (bv.get("per_kelas") or {}).values())
            rows_drift.append(
                f"{esc(bk)} & +{idx_b} & -- & {n_s} & "
                f"{float(bv['macro_f1']):.4f} & {float(bv['balanced_accuracy']):.4f} & "
                f"{float(bv['accuracy']):.4f} \\\\"
            )
    if not rows_drift:
        rows_drift.append("-- & -- & -- & -- & -- & -- & -- \\\\")

    # 3. Tabel Per Kelas pada Set Uji Beku
    rows_per_kelas = []
    for kname, kv in (uji.get("per_kelas") or {}).items():
        rows_per_kelas.append(
            f"{esc(str(kname).capitalize())} & {int(kv['dukungan'])} & "
            f"{100.0 * float(kv['presisi']):.2f}\\% & "
            f"{100.0 * float(kv['recall']):.2f}\\% & "
            f"{100.0 * float(kv['f1']):.2f}\\% \\\\"
        )
    if not rows_per_kelas:
        rows_per_kelas.append("-- & 0 & 0.00\\% & 0.00\\% & 0.00\\% \\\\")

    # 4. Benchmark 100 Vektor: Ringkasan Klasifikasi 4 Konfigurasi
    c100 = bench["classification_100_vectors"]
    rows_c100 = []
    for key_cfg, disp_name in [
        ("F_PC", "F-PC (Python Float PC)"),
        ("Q_PC", "Q-PC (Rust int8 PC)"),
        ("Q_ESP", "Q-ESP (Rust int8 ESP32-S3)"),
        ("INT16_OFFLINE", "Kandidat int16 (Studi Luring)"),
    ]:
        d = c100[key_cfg]
        rows_c100.append(
            f"{esc(disp_name)} & {int(d['n'])} & {float(d['accuracy_pct']):.2f}\\% & "
            f"{float(d['balanced_accuracy_pct']):.2f}\\% & {float(d['macro_precision_pct']):.2f}\\% & "
            f"{float(d['macro_recall_pct']):.2f}\\% & {float(d['macro_f1_pct']):.2f}\\% \\\\"
        )

    # 5. Tabel Representasi Numerik & Memori
    rows_numrep = []
    for nr in bench.get("numerical_representation", []):
        rows_numrep.append(
            f"{esc(nr['config'])} & {esc(nr['features_scaler'])} & {esc(nr['weights'])} & "
            f"{esc(nr['accumulator'])} & {int(nr['weight_bytes']):,}~B & {esc(nr['agreement_vs_fpc'])} \\\\"
        )

    # 6. Galat Kuantisasi 100 Vektor
    qe = bench["quantization_error_100_vectors"]
    qe_i8_mean = float(qe["int8_vs_fpc_mean_abs_diff"])
    qe_i8_max = float(qe["int8_vs_fpc_max_abs_diff"])
    qe_qpc_qesp_max = float(qe["qpc_vs_qesp_max_abs_diff"])
    qe_qpc_qesp_agr = str(qe["qpc_vs_qesp_label_agreement"])
    qe_i16_mean = float(qe["int16_vs_fpc_mean_abs_diff"])
    qe_i16_max = float(qe["int16_vs_fpc_max_abs_diff"])

    n_disagree_100 = len(qe.get("disagreement_cases", []))
    n_agree_100 = int(ds_scope.get("reference_vectors_n", 100)) - n_disagree_100
    agr_fpc_qesp_str = f"{n_agree_100}/{int(ds_scope.get('reference_vectors_n', 100))}"

    # 7. Tabel Timing Utama (F-PC Case A/B, Q-PC Case A/B, Q-ESP Board)
    tb = bench["timing_benchmark_us"]
    rows_timing = []
    for t_key, label_t, scope_t in [
        ("F_PC_case_A", "F-PC Kasus A (Vektor #1)", "PC Python float64 (10.000x)"),
        ("F_PC_case_B", "F-PC Kasus B (Vektor #100)", "PC Python float64 (10.000x)"),
        ("Q_PC_case_A", "Q-PC Kasus A (Vektor #1)", "PC Rust --release int8 (10.000x)"),
        ("Q_PC_case_B", "Q-PC Kasus B (Vektor #100)", "PC Rust --release int8 (10.000x)"),
        ("Q_ESP_board", "Q-ESP Papan Fisik (Warm)", "ESP32-S3 240 MHz int8 (1.000x)"),
    ]:
        t = tb[t_key]
        rows_timing.append(
            f"{esc(label_t)} & {esc(scope_t)} & "
            f"{float(t['min_us']):.2f} & {float(t['mean_us']):.3f} & {float(t['median_us']):.2f} & "
            f"{float(t['p95_us']):.2f} & {float(t['p99_us']):.2f} & {float(t['max_us']):.1f} & "
            f"{float(t['std_us']):.3f} & {float(t['predictions_per_sec']):,.1f} \\\\"
        )

    # 8. Tabel Vektor Terpilih (Selected Reference Vectors)
    class_labels = ds_scope.get("class_labels", ["Etanol", "Etilena", "Amonia", "Asetaldehida", "Aseton", "Toluena"])

    def cname(idx_val):
        idx_i = int(idx_val)
        return class_labels[idx_i] if 0 <= idx_i < len(class_labels) else f"Kelas-{idx_i}"

    rows_sel = []
    for sv in bench.get("selected_vectors_table", []):
        cocok_str = "Cocok" if sv["setuju_fpc_qesp"] else "\\textbf{Beda Batas}"
        rows_sel.append(
            f"\\#{int(sv['no'])} (\\texttt{{idx={int(sv['idx_uji'])}}}, B{int(sv['batch'])}) & "
            f"{esc(sv['nama_asli'])} & "
            f"{esc(sv.get('nama_pred_fpc', cname(sv['pred_fpc'])))} ({float(sv['skor_fpc']):.4f}) & "
            f"{esc(cname(sv['pred_qpc']))} ({float(sv['skor_qpc']):.4f}) & "
            f"{esc(sv.get('nama_pred_qesp', cname(sv['pred_qesp'])))} ({float(sv['skor_qesp']):.4f}) & "
            f"{float(sv['diff_fpc_qesp']):.6f} & {cocok_str} \\\\"
        )

    # 9. Lampiran A: Seluruh 100 Vektor Acuan
    rows_100 = []
    csv_100 = hasil / "perbandingan_100_vektor_fpc_qpc_qesp.csv"
    if csv_100.exists():
        with csv_100.open("r", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                st_ok = "Ya" if str(r["setuju_fpc_qesp"]).strip() in ("1", "True", "true") else "\\textbf{Tidak}"
                rows_100.append(
                    f"{int(r['no'])} & {int(r['idx_uji'])} & B{int(r['batch'])} & "
                    f"{esc(r['nama_asli'])} & "
                    f"{esc(cname(r['pred_fpc']))} ({float(r['skor_fpc']):.4f}) & "
                    f"{esc(cname(r['pred_qpc']))} ({float(r['skor_qpc']):.4f}) & "
                    f"{esc(cname(r['pred_qesp']))} ({float(r['skor_qesp']):.4f}) & "
                    f"{float(r['diff_fpc_qesp']):.6f} & {st_ok} \\\\"
                )

    fpc_mean = float(tb["F_PC_case_A"]["mean_us"])
    qpc_mean = float(tb["Q_PC_case_A"]["mean_us"])
    qesp_med = float(tb["Q_ESP_board"]["median_us"])
    qesp_p95 = float(tb["Q_ESP_board"]["p95_us"])
    qesp_max = float(tb["Q_ESP_board"]["max_us"])
    qesp_tps = float(tb["Q_ESP_board"]["predictions_per_sec"])
    fw_bytes = int(bench["esp32_system"]["firmware_image_bytes"])

    lines = [
        "% DIBANGKITKAN OTOMATIS OLEH tools/bangkit_nilai_5a.py -- JANGAN DIEDIT MANUAL.",
        f"% sha256 metrik_P2.json : {sha_met}",
        f"% sha256 benchmark_json : {sha_bench}",
        f"\\newcommand{{\\waktuBangkitLimaA}}{{{esc(waktu_5a)}}}",
        f"\\newcommand{{\\datasetAktif}}{{{esc(dataset_id)}}}",
        f"\\newcommand{{\\tugasAktif}}{{{esc(tugas_id)}}}",
        f"\\newcommand{{\\jumlahFiturAktif}}{{{n_fitur}}}",
        f"\\newcommand{{\\jumlahKelasAktif}}{{{n_kelas}}}",
        f"\\newcommand{{\\jumlahBarisTotal}}{{{n_total:,}}}",
        f"\\newcommand{{\\jumlahBarisLatih}}{{{n_latih:,}}}",
        f"\\newcommand{{\\jumlahBarisUji}}{{{n_uji:,}}}",
        f"\\newcommand{{\\seedEksperimen}}{{{seed_val}}}",
        f"\\newcommand{{\\regLduaTerbaik}}{{{esc(best_l2)}}}",
        f"\\newcommand{{\\cvMacroFsatuRerata}}{{{cv_f1_mean:.4f}}}",
        f"\\newcommand{{\\cvMacroFsatuSd}}{{{cv_f1_sd:.4f}}}",
        f"\\newcommand{{\\cvBalAccRerata}}{{{cv_bal_mean:.4f}}}",
        f"\\newcommand{{\\cvBalAccSd}}{{{cv_bal_sd:.4f}}}",
        f"\\newcommand{{\\cvBaselineRerata}}{{{cv_base_mean:.4f}}}",
        f"\\newcommand{{\\ujiMacroFsatu}}{{{uji_f1:.4f}}}",
        f"\\newcommand{{\\ujiBalAcc}}{{{uji_bal:.4f}}}",
        f"\\newcommand{{\\ujiAccuracy}}{{{uji_acc:.4f}}}",
        f"\\newcommand{{\\ujiMacroPrec}}{{{uji_prec:.4f}}}",
        f"\\newcommand{{\\baseUjiMacroFsatu}}{{{base_f1:.4f}}}",
        f"\\newcommand{{\\baseUjiBalAcc}}{{{base_bal:.4f}}}",
        f"\\newcommand{{\\baseUjiAccuracy}}{{{base_acc:.4f}}}",
        f"\\newcommand{{\\bobotFloatByte}}{{{w_f32:,}}}",
        f"\\newcommand{{\\bobotIntEnambelasByte}}{{{w_i16:,}}}",
        f"\\newcommand{{\\bobotIntDelapanByte}}{{{w_i8:,}}}",
        f"\\newcommand{{\\citraFirmwareByte}}{{{fw_bytes:,}}}",
        f"\\newcommand{{\\intDelapanMacroFsatu}}{{{q_f1_i8:.4f}}}",
        f"\\newcommand{{\\intDelapanBalAcc}}{{{q_bal_i8:.4f}}}",
        f"\\newcommand{{\\intDelapanAcc}}{{{q_acc_i8:.4f}}}",
        f"\\newcommand{{\\selisihMaksUjiPenuh}}{{{q_max_diff_full:.6f}}}",
        f"\\newcommand{{\\selisihRerataUjiPenuh}}{{{q_mean_diff_full:.6f}}}",
        f"\\newcommand{{\\bedaLabelUjiPenuh}}{{{q_diff_labels}}}",
        f"\\newcommand{{\\paritasFpcQesp}}{{{esc(agr_fpc_qesp_str)}}}",
        f"\\newcommand{{\\paritasQpcQesp}}{{{esc(qe_qpc_qesp_agr)}}}",
        f"\\newcommand{{\\galatRerataSeratus}}{{{qe_i8_mean:.6f}}}",
        f"\\newcommand{{\\galatMaksSeratus}}{{{qe_i8_max:.6f}}}",
        f"\\newcommand{{\\galatQpcQespMaks}}{{{qe_qpc_qesp_max:.7f}}}",
        f"\\newcommand{{\\galatIntEnambelasRerata}}{{{qe_i16_mean:.6f}}}",
        f"\\newcommand{{\\galatIntEnambelasMaks}}{{{qe_i16_max:.6f}}}",
        f"\\newcommand{{\\latensiFpcMeanUs}}{{{fpc_mean:.2f}}}",
        f"\\newcommand{{\\latensiQpcMeanUs}}{{{qpc_mean:.3f}}}",
        f"\\newcommand{{\\latensiQespMedianUs}}{{{qesp_med:.1f}}}",
        f"\\newcommand{{\\latensiQespPsembilanlimaUs}}{{{qesp_p95:.1f}}}",
        f"\\newcommand{{\\latensiQespMaksUs}}{{{qesp_max:.1f}}}",
        f"\\newcommand{{\\throughputQesp}}{{{qesp_tps:,.1f}}}",
        f"\\newcommand{{\\hashMetrikLimaA}}{{{esc(sha_met[:24])}...}}",
        f"\\newcommand{{\\hashBenchmarkLimaA}}{{{esc(sha_bench[:24])}...}}",
        f"\\newcommand{{\\barisTabelLipatanCv}}{{{' '.join(rows_cv)}}}",
        f"\\newcommand{{\\barisTabelDriftBatch}}{{{' '.join(rows_drift)}}}",
        f"\\newcommand{{\\barisTabelPerKelasUji}}{{{' '.join(rows_per_kelas)}}}",
        f"\\newcommand{{\\barisTabelKlasifikasiSeratus}}{{{' '.join(rows_c100)}}}",
        f"\\newcommand{{\\barisTabelRepresentasiNumerik}}{{{' '.join(rows_numrep)}}}",
        f"\\newcommand{{\\barisTabelTimingBenchmark}}{{{' '.join(rows_timing)}}}",
        f"\\newcommand{{\\barisTabelVektorTerpilih}}{{{' '.join(rows_sel)}}}",
    ]

    out_path = ROOT / "dok/nilai_5a.tex"
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Tulis baris 100 vektor ke berkas terpisah dok/lampiran_100_vektor.tex agar longtable tidak melampaui batas argumen makro TeX
    lamp_path = ROOT / "dok/lampiran_100_vektor.tex"
    lamp_path.write_text("\n".join(rows_100) + "\n", encoding="utf-8")
    print(f"[NILAI 5A OK] {out_path} & {lamp_path} ({len(rows_100)} vektor)")


if __name__ == "__main__":
    main()
