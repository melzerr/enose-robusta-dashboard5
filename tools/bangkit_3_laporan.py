#!/usr/bin/env python3
"""
tools/bangkit_3_laporan.py
Pembangkit Otomatis 3 Laporan PDF LaTeX Asli:
  1. Kelas 5A       -> dok/Laporan_Otomatis_Kelas_5A.pdf       & platform/dasbor/reports/Laporan_Otomatis_Kelas_5A.pdf
  2. Kelas 5C       -> dok/Laporan_Otomatis_Kelas_5C.pdf       & platform/dasbor/reports/Laporan_Otomatis_Kelas_5C.pdf
  3. Gabungan 5A&5C -> dok/Laporan_Otomatis_Gabungan_5A_5C.pdf & platform/dasbor/reports/Laporan_Otomatis_Gabungan_5A_5C.pdf
Mendukung kompilasi menggunakan Tectonic (XeTeX + BibTeX tanpa shell-escape) maupun pdflatex + bibtex.
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def find_latex_compiler():
    # Utamakan tectonic karena sudah memiliki BibTeX terintegrasi dan menonaktifkan \write18 secara bawaan
    candidates = [
        shutil.which("tectonic"),
        str(Path.home() / ".local/bin/tectonic.exe"),
        str(Path.home() / ".local/bin/tectonic"),
        r"C:\Users\Asus\.gemini\antigravity\brain\19d405dc-934e-4d9e-8fa4-1e352fa2f9f0\scratch\tectonic\tectonic.exe",
    ]
    for c in candidates:
        if c and Path(c).exists():
            return ("tectonic", str(Path(c)))
    pdflatex = shutil.which("pdflatex")
    if pdflatex:
        return ("pdflatex", pdflatex)
    return (None, None)


def count_pdf_pages(pdf_path: Path) -> int:
    if not pdf_path.exists():
        return 0
    try:
        import pypdf
        reader = pypdf.PdfReader(str(pdf_path))
        return len(reader.pages)
    except Exception:
        pass
    try:
        import fitz
        doc = fitz.open(str(pdf_path))
        return len(doc)
    except Exception:
        pass
    raw = pdf_path.read_bytes()
    # Hitung objek /Type /Page baik langsung maupun di dalam compressed /ObjStm
    n = len(re.findall(rb"/Type\s*/Page\b(?!s)", raw))
    if n > 0:
        return n
    import zlib
    for m in re.finditer(rb"stream\r?\n", raw):
        end = raw.find(b"endstream", m.end())
        if end == -1:
            continue
        chunk = raw[m.end():end].rstrip(b"\r\n")
        try:
            dec = zlib.decompress(chunk)
            n += len(re.findall(rb"/Type\s*/Page\b(?!s)", dec))
        except Exception:
            pass
    return n


def compile_tex(compiler_kind: str, compiler_bin: str, tex_file: Path, work_cwd: Path, dest_pdf: Path):
    dest_pdf.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="iot5_tex_") as tmpd:
        tmpdir = Path(tmpd)
        rel_tex = tex_file.relative_to(work_cwd)
        if compiler_kind == "tectonic":
            cmd = [compiler_bin, "-X", "compile", "--untrusted", "--outdir", str(tmpdir), str(rel_tex)]
            res = None
            for attempt in range(1, 8):
                res = subprocess.run(cmd, cwd=work_cwd, capture_output=True, text=True, timeout=600)
                if res.returncode == 0:
                    break
                combined_err = (res.stdout or "") + "\n" + (res.stderr or "")
                if any(k in combined_err for k in ("10054", "connection reset", "failed to download", "SendRequest")):
                    print(f"[TECTONIC RETRY {attempt}/7] Melanjutkan unduhan cache paket TeX setelah reset koneksi...")
                    continue
                break
            if res is None or res.returncode != 0:
                raise RuntimeError(
                    f"Gagal kompilasi Tectonic untuk {tex_file.name}:\nSTDOUT:\n{res.stdout if res else ''}\nSTDERR:\n{res.stderr if res else ''}"
                )
            built_pdf = tmpdir / (tex_file.stem + ".pdf")
        elif compiler_kind == "pdflatex":
            for _ in range(2):
                cmd = [
                    compiler_bin,
                    "-interaction=nonstopmode",
                    "-no-shell-escape",
                    f"-output-directory={tmpdir}",
                    str(rel_tex),
                ]
                res = subprocess.run(cmd, cwd=work_cwd, capture_output=True, text=True, timeout=120)
                if res.returncode != 0:
                    raise RuntimeError(f"Gagal kompilasi pdflatex untuk {tex_file.name}:\n{res.stdout}\n{res.stderr}")
            built_pdf = tmpdir / (tex_file.stem + ".pdf")
        else:
            raise RuntimeError("Kompilator LaTeX (tectonic/pdflatex) tidak ditemukan.")

        if not built_pdf.exists():
            raise RuntimeError(f"PDF hasil kompilasi tidak ditemukan di {built_pdf}")
        shutil.copy2(built_pdf, dest_pdf)


def main():
    p = argparse.ArgumentParser(description="Bangkitkan & kompilasi 3 laporan PDF LaTeX otomatis (5A, 5C, Gabungan)")
    p.add_argument("--target", choices=["all", "5a", "5c", "gabungan"], default="all")
    args = p.parse_args()

    # 1. Segarkan makro nilai.tex (5C), nilai_5a.tex (5A), dan grafik vektor PDF
    subprocess.run([sys.executable, str(ROOT / "laporan_otomatis/tools/bangkit_nilai.py")], cwd=ROOT, check=True)
    if not (ROOT / "hasil/benchmark_fpc_qpc_qesp.json").exists():
        subprocess.run([sys.executable, str(ROOT / "tools/ukur_benchmark_pc_vs_esp32.py")], cwd=ROOT, check=True)
    subprocess.run([sys.executable, str(ROOT / "tools/bangkit_nilai_5a.py")], cwd=ROOT, check=True)
    subprocess.run([sys.executable, str(ROOT / "tools/render_grafik_vektor.py")], cwd=ROOT, check=True)

    # Sinkronkan salinan nilai.tex (agar kompilasi --untrusted tanpa akses ../ tetap aman)
    shutil.copy2(ROOT / "laporan_otomatis/nilai.tex", ROOT / "dok/nilai_5c.tex")
    shutil.copy2(ROOT / "laporan_otomatis/templat/laporan.tex", ROOT / "dok/laporan_5c.tex")
    shutil.copy2(ROOT / "laporan_otomatis/templat/laporan.tex", ROOT / "laporan_otomatis/laporan_5c_build.tex")

    compiler_kind, compiler_bin = find_latex_compiler()
    if not compiler_kind:
        raise RuntimeError("Tidak ditemukan tectonic maupun pdflatex untuk mengompilasi laporan PDF.")

    reports_web_dir = ROOT / "platform/dasbor/reports"
    reports_web_dir.mkdir(parents=True, exist_ok=True)

    specs = {
        "5a": {
            "id": "5a",
            "title": "Laporan Otomatis Kelas 5A (Edge TinyML & Benchmark F-PC/Q-PC/Q-ESP)",
            "tex_src": ROOT / "dok/laporan_5a.tex",
            "cwd": ROOT / "dok",
            "dok_pdf": ROOT / "dok/Laporan_Otomatis_Kelas_5A.pdf",
            "web_pdf_name": "Laporan_Otomatis_Kelas_5A.pdf",
            "web_tex_name": "laporan_5a.tex",
        },
        "5c": {
            "id": "5c",
            "title": "Laporan Otomatis Kelas 5C (Platform, Dasbor D1-D6, OTA & 6 Statistik)",
            "tex_src": ROOT / "laporan_otomatis/laporan_5c_build.tex",
            "cwd": ROOT / "laporan_otomatis",
            "dok_pdf": ROOT / "dok/Laporan_Otomatis_Kelas_5C.pdf",
            "web_pdf_name": "Laporan_Otomatis_Kelas_5C.pdf",
            "web_tex_name": "laporan_5c.tex",
        },
        "gabungan": {
            "id": "gabungan",
            "title": "Laporan Otomatis Gabungan Kelas 5A & 5C (Edge-to-Cloud Terintegrasi)",
            "tex_src": ROOT / "dok/laporan.tex",
            "cwd": ROOT / "dok",
            "dok_pdf": ROOT / "dok/Laporan_Otomatis_Gabungan_5A_5C.pdf",
            "web_pdf_name": "Laporan_Otomatis_Gabungan_5A_5C.pdf",
            "web_tex_name": "laporan_gabungan.tex",
        },
    }

    targets = ["5a", "5c", "gabungan"] if args.target == "all" else [args.target]
    manifest_path = reports_web_dir / "manifest_laporan.json"
    existing_manifest = {}
    if manifest_path.exists():
        try:
            existing_manifest = json.loads(manifest_path.read_text(encoding="utf-8")).get("reports", {})
        except Exception:
            existing_manifest = {}

    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    stamp_day = datetime.now(timezone.utc).strftime("%Y%m%d")

    for t in targets:
        sp = specs[t]
        compile_tex(compiler_kind, compiler_bin, sp["tex_src"], sp["cwd"], sp["dok_pdf"])
        web_pdf = reports_web_dir / sp["web_pdf_name"]
        web_tex = reports_web_dir / sp["web_tex_name"]
        shutil.copy2(sp["dok_pdf"], web_pdf)
        shutil.copy2(sp["tex_src"], web_tex)

        if t == "5c":
            out_5c_dated = ROOT / f"laporan_otomatis/hasil/laporan_{stamp_day}.pdf"
            out_5c_dated.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(sp["dok_pdf"], out_5c_dated)
            sha_5c = hashlib.sha256(out_5c_dated.read_bytes()).hexdigest()
            (ROOT / "laporan_otomatis/hasil/laporan.sha256").write_text(
                f"{sha_5c}  hasil/laporan_{stamp_day}.pdf\n", encoding="utf-8"
            )

        raw_pdf = web_pdf.read_bytes()
        sha_pdf = hashlib.sha256(raw_pdf).hexdigest()
        pages = count_pdf_pages(web_pdf)
        existing_manifest[t] = {
            "id": t,
            "title": sp["title"],
            "pdf_url": f"/reports/{sp['web_pdf_name']}",
            "tex_url": f"/reports/{sp['web_tex_name']}",
            "dok_path": str(sp["dok_pdf"].relative_to(ROOT).as_posix()),
            "size_bytes": len(raw_pdf),
            "size_kb": round(len(raw_pdf) / 1024.0, 1),
            "pages": pages,
            "sha256": sha_pdf,
            "compiler": compiler_kind,
            "generated_at_utc": now_utc,
        }
        print(f"[PDF OK] {t.upper():8s} -> {sp['dok_pdf'].name} ({pages} hlm, {len(raw_pdf)/1024:.1f} KB, SHA256={sha_pdf[:16]}...)")

    # Simpan checksum gabungan di dok/laporan_otomatis.sha256 dan manifest JSON untuk dashboard
    sha_lines = [
        f"{info['sha256']}  {info['dok_path']}"
        for _, info in sorted(existing_manifest.items())
    ]
    (ROOT / "dok/laporan_otomatis.sha256").write_text("\n".join(sha_lines) + "\n", encoding="utf-8")

    met_p2 = json.loads((ROOT / "hasil/metrik_P2.json").read_text(encoding="utf-8"))
    manifest_obj = {
        "updated_at_utc": now_utc,
        "active_dataset": met_p2.get("dataset", "D2"),
        "active_task": met_p2.get("tugas", "P2"),
        "compiler": compiler_kind,
        "reports": existing_manifest,
    }
    manifest_path.write_text(json.dumps(manifest_obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("JSON_RESULT:" + json.dumps({"ok": True, "target": args.target, "manifest": manifest_obj}))


if __name__ == "__main__":
    main()
