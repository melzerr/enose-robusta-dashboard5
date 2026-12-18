# skor_per_lipatan.gp -- Gambar 1: metrik per lipatan validasi silang (Lampiran D.2.2)
load "gnuplot/umum.gp"
set output "gbr/skor_per_lipatan.pdf"

set xlabel "Lipatan validasi silang"
set ylabel "Skor (0-1)"
set yrange [0:1]
set xtics 1
set style data linespoints

plot "dat/skor_per_lipatan.dat" using 1:2 ls 1 title "Macro-F1", \
     "" using 1:3 ls 2 title "Balanced accuracy", \
     "" using 1:4 ls 9 with lines title "Garis dasar"
