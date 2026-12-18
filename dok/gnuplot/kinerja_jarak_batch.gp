# Masukan: dok/dat/kinerja_jarak_batch.dat (Bagian 6.2.2)
# Kolom: 1 jarak_batch 2 macro_f1 3 balanced_acc 4 accuracy
load "dok/gnuplot/umum.gp"
set output "dok/gbr/kinerja_jarak_batch.pdf"

set xlabel "Jarak batch uji terhadap B7 (1=B8, 2=B9, 3=B10)"
set ylabel "Skor (0-1)"
set yrange [0:1]
set xtics ("B8 (+1-2 bln)" 1, "B9 (+3-9 bln)" 2, "B10 (+15 bln)" 3)
set style data linespoints

plot "dok/dat/kinerja_jarak_batch.dat" using 1:2 ls 1 title "Macro-F1", \
     "" using 1:3 ls 2 title "Balanced accuracy", \
     "" using 1:4 ls 3 title "Accuracy (pendamping)"
