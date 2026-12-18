# Masukan: dat/waktu_inferensi_cdf.dat (1000 pengulangan di papan ESP32-S3, 240 MHz, cache panas)
# Kolom: 1 latensi_us 2 proporsi_kumulatif
load "gnuplot/umum.gp"
set output "gbr/waktu_inferensi_cdf.pdf"

set xlabel "Waktu inferensi di papan ESP32-S3 (us)"
set ylabel "Proporsi kumulatif"
set yrange [0:1]
set xrange [250:350]
set key bottom right

set arrow 1 from 274,0 to 274,1 nohead ls 9
set label 1 "p95 = 274 us" at 278,0.25

plot "dat/waktu_inferensi_cdf.dat" using 1:2 ls 1 with lines title "CDF empiris (n=1000)"
