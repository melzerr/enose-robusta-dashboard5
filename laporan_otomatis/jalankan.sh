#!/usr/bin/env bash
# Pemakaian: ./laporan_otomatis/jalankan.sh <awal> <akhir>
# Contoh   : ./laporan_otomatis/jalankan.sh 2026-12-01 2026-12-31T23:59:59Z
set -euo pipefail

AWAL="${1:?periode awal wajib diisi}"
AKHIR="${2:?periode akhir wajib diisi}"
cd "$(dirname "$0")"

KERJA="$(mktemp -d)"
trap 'rm -rf "$KERJA"' EXIT

mkdir -p dat gbr hasil

python3 tools/agregasi.py --db ../platform/basisdata/iot5_platform.db --awal "$AWAL" --akhir "$AKHIR" --keluar dat/
python3 tools/statistik.py --masukan dat/ --keluar hasil/stat.json

if command -v gnuplot >/dev/null 2>&1; then
  for gp in gnuplot/*.gp; do
    [ "$(basename "$gp")" = "umum.gp" ] && continue
    gnuplot "$gp"
  done
else
  python3 ../tools/render_grafik_vektor.py
fi

python3 tools/bangkit_nilai.py --stat hasil/stat.json --keluar nilai.tex

OUT_PDF="hasil/laporan_$(date -u +%Y%m%d).pdf"
# TANPA shell escape, dengan batas waktu 120 detik (T-SEC-03)
if command -v pdflatex >/dev/null 2>&1; then
  for _ in 1 2; do
    timeout 120 pdflatex -interaction=nonstopmode -no-shell-escape -output-directory "$KERJA" templat/laporan.tex
  done
  cp "$KERJA/laporan.pdf" "$OUT_PDF"
  sha256sum "$OUT_PDF" > hasil/laporan.sha256
  echo "Selesai: $OUT_PDF (seluruh berkas perantara di dat/ dan hasil/ dipertahankan)."
elif command -v tectonic >/dev/null 2>&1; then
  timeout 120 tectonic -X compile --outdir "$KERJA" templat/laporan.tex
  cp "$KERJA/laporan.pdf" "$OUT_PDF"
  sha256sum "$OUT_PDF" > hasil/laporan.sha256
  echo "Selesai (Tectonic): $OUT_PDF"
else
  echo "[PERINGATAN] pdflatex maupun tectonic belum terpasang."
fi
