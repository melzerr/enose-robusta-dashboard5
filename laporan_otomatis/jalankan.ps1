# Pemakaian: .\laporan_otomatis\jalankan.ps1 -Awal "2026-12-01" -Akhir "2026-12-31T23:59:59Z"
param(
  [Parameter(Mandatory=$true)][string]$Awal,
  [Parameter(Mandatory=$true)][string]$Akhir,
  [string]$DbPath = "..\platform\basisdata\iot5_platform.db"
)
$ErrorActionPreference = "Stop"
Push-Location $PSScriptRoot
try {
  New-Item -ItemType Directory -Force -Path "dat","gbr","hasil" | Out-Null

  python tools\agregasi.py --db $DbPath --awal $Awal --akhir $Akhir --keluar dat
  python tools\statistik.py --masukan dat --keluar hasil\stat.json

  if (Get-Command gnuplot -ErrorAction SilentlyContinue) {
    Get-ChildItem gnuplot\*.gp | Where-Object { $_.Name -ne "umum.gp" } | ForEach-Object {
      gnuplot $_.FullName
    }
  } else {
    Write-Warning "gnuplot belum terpasang di PATH. Pasang gnuplot untuk merender gbr\*.pdf."
  }

  python tools\bangkit_nilai.py --stat hasil\stat.json --keluar nilai.tex

  if (Get-Command pdflatex -ErrorAction SilentlyContinue) {
    $kerja = Join-Path ([IO.Path]::GetTempPath()) ("iot5_latex_" + [guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Force -Path $kerja | Out-Null
    try {
      for ($i = 1; $i -le 2; $i++) {
        $proc = Start-Process -FilePath "pdflatex" -ArgumentList @("-interaction=nonstopmode","-no-shell-escape","-output-directory=$kerja","templat\laporan.tex") -NoNewWindow -PassThru
        if (-not $proc.WaitForExit(120000)) {
          $proc.Kill()
          throw "pdflatex melewati batas waktu 120 detik (T-SEC-03)"
        }
      }
      $stamp = (Get-Date).ToUniversalTime().ToString("yyyyMMdd")
      $outPdf = "hasil\laporan_$stamp.pdf"
      Copy-Item (Join-Path $kerja "laporan.pdf") $outPdf -Force
      $hash = (Get-FileHash $outPdf -Algorithm SHA256).Hash.ToLower()
      Add-Content -Path "hasil\laporan.sha256" -Value "$hash  $outPdf"
      Write-Host "Selesai: $outPdf (SHA-256: $hash)"
    } finally {
      Remove-Item -Recurse -Force $kerja -ErrorAction SilentlyContinue
    }
  } else {
    Write-Warning "pdflatex belum terpasang di PATH. Pasang MiKTeX atau TeX Live untuk mengompilasi PDF."
  }
} finally {
  Pop-Location
}
