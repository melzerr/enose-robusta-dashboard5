# Masukan: dok/dat/benchmark_latensi_sistem.dat
# Kolom: 1 idx 2 konfigurasi 3 mean_us 4 p95_us 5 p99_us 6 max_us 7 throughput_pred_s
load "dok/gnuplot/umum.gp"
set output "dok/gbr/benchmark_latensi_sistem.pdf"

set xlabel "Konfigurasi eksekusi inferensi"
set ylabel "Waktu inferensi per panggilan (mikrodetik, skala log)"
set logscale y
set style fill solid 0.78 border -1
set boxwidth 0.35

plot "dok/dat/benchmark_latensi_sistem.dat" using ($1-0.18):3:xtic(2) with boxes ls 1 title "Mean (us)", \
     "" using ($1+0.18):4 with boxes ls 2 title "P95 (us)"
