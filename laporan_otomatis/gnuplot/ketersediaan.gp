# Masukan: dat/ketersediaan_perangkat.dat
# Kolom: 1 indeks_perangkat 2 proporsi_daring_persen 3 episode_luring
load "gnuplot/umum.gp"
set output "gbr/ketersediaan_perangkat.pdf"

set xlabel "Indeks perangkat"
set ylabel "Proporsi waktu daring (%)"
set yrange [0:105]
set boxwidth 0.5
set style fill solid 0.8 border lc rgb "#6E6E6E"

plot "dat/ketersediaan_perangkat.dat" using 1:2 with boxes ls 1 title "Proporsi daring (%)"
