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
    python ..\tools\render_grafik_vektor.py
  }

  python tools\bangkit_nilai.py --stat hasil\stat.json --keluar nilai.tex

  $stamp = (Get-Date).ToUniversalTime().ToString("yyyyMMdd")
  $outPdf = "hasil\laporan_$stamp.pdf"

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
      Copy-Item (Join-Path $kerja "laporan.pdf") $outPdf -Force
    } finally {
      Remove-Item -Recurse -Force $kerja -ErrorAction SilentlyContinue
    }
  } else {
    $tectonicCandidates = @(
      (Get-Command tectonic -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source -ErrorAction SilentlyContinue),
      (Join-Path $env:USERPROFILE ".local\bin\tectonic.exe"),
      "C:\Users\Asus\.gemini\antigravity\brain\19d405dc-934e-4d9e-8fa4-1e352fa2f9f0\scratch\tectonic\tectonic.exe"
    ) | Where-Object { $_ -and (Test-Path $_) }

    if ($tectonicCandidates.Count -gt 0) {
      $tec = $tectonicCandidates[0]
      # Tectonic secara bawaan menonaktifkan \write18 (setara -no-shell-escape, T-SEC-03)
      $kerja = Join-Path ([IO.Path]::GetTempPath()) ("iot5_tectonic_" + [guid]::NewGuid().ToString("N"))
      New-Item -ItemType Directory -Force -Path $kerja | Out-Null
      try {
        $proc = Start-Process -FilePath $tec -ArgumentList @("-X","compile","--outdir",$kerja,"templat\laporan.tex") -NoNewWindow -PassThru
        if (-not $proc.WaitForExit(120000)) {
          $proc.Kill()
          throw "Kompilasi LaTeX melewati batas waktu 120 detik (T-SEC-03)"
        }
        if ($proc.ExitCode -ne 0) {
          throw "Tectonic gagal mengompilasi templat\laporan.tex (kode $($proc.ExitCode))"
        }
        Copy-Item (Join-Path $kerja "laporan.pdf") $outPdf -Force
      } finally {
        Remove-Item -Recurse -Force $kerja -ErrorAction SilentlyContinue
      }
    } else {
      Write-Warning "pdflatex maupun tectonic belum terpasang di PATH."
    }
  }

  if (Test-Path $outPdf) {
    $hash = (Get-FileHash $outPdf -Algorithm SHA256).Hash.ToLower()
    Set-Content -Path "hasil\laporan.sha256" -Value "$hash  $outPdf"
    Write-Host "Selesai: $outPdf (SHA-256: $hash)"
  }
} finally {
  Pop-Location
}
