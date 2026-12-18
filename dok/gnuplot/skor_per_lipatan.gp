# Masukan: dok/dat/skor_per_lipatan.dat (Listing D.4)
# Kolom: 1 lipatan 2 macro_f1 3 balanced_acc 4 f1_garis_dasar
load "dok/gnuplot/umum.gp"
set output "dok/gbr/skor_per_lipatan.pdf"

set xlabel "Lipatan validasi maju (B1..t -> uji B_{t+1})"
set ylabel "Skor (0-1)"
set yrange [0:1]
set xtics 1
set style data linespoints

plot "dok/dat/skor_per_lipatan.dat" using 1:2 ls 1 title "Macro-F1", \
     "" using 1:3 ls 2 title "Balanced accuracy", \
     "" using 1:4 ls 9 with lines title "Garis dasar (reg L2=1.0)"
