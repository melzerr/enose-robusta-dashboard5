# Masukan: dat/sebaran_label.dat (Tabel 12.1 Kelompok 3)
# Kolom: 1 kelas_idx 2 jumlah
load "gnuplot/umum.gp"
set output "gbr/sebaran_label.pdf"

set xlabel "Indeks kelas hasil inferensi"
set ylabel "Jumlah kemunculan (non-sintetis)"
set style fill solid 0.75 border -1
set boxwidth 0.55
set yrange [0:*]

plot "dat/sebaran_label.dat" using 1:2 with boxes ls 1 title "Jumlah inferensi sah"
